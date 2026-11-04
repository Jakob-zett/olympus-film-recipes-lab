# E120 original SD-client entry contract: bounded static result

Status: **CPU0 task-record ownership narrowed; boot reachability and physical
activation remain unknown**.

## Input guard

- Original decoded Main: `generated/decoded/e120-main.bin`
- Length: `0x01462000` (21,364,672 bytes)
- Flat base: `0x60021020`; end exclusive: `0x61480fe0`
- SHA-256: `309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39`
- Objdump: GNU MN103 `2.47.50.20260923`

The prior `SD-PATTERN-OWNER` result is treated as an input fact: the final
record's array is copied Main DATA and begins with `E120????BIN`, followed by
`G120????BIN`, `H120????BIN`, and `W120????BIN`.

## Entry ownership

CPU0 configuration points at the task-record list `0x600396C4`. The bounded
client pointer is the code-pointer field (+12) of task record index 95 at
`0x6003A128`; it is not a descriptor base. The exact seven-word little-endian
record is:

| field | address | value |
|---|---:|---:|
| task ID | `0x6003A128` | `0x0000005F` |
| record +4 | `0x6003A12C` | `0x00000000` |
| record +8 | `0x6003A130` | `0x00000000` |
| entry pointer (+12) | `0x6003A134` | `0x60EB8522` |
| record +16 | `0x6003A138` | `0x0000002D` |
| record +20 | `0x6003A13C` | `0x00000800` |
| record +24 | `0x6003A140` | `0x00000000` |

The neighboring task-record headers are task IDs `0x5E` at `0x6003A10C` and
`0x60` at `0x6003A144`; the latter is the next record's header, not a field of
record 95. The entry pointer occurs exactly once in the guarded Main bytes at
`0x6003A134`; no direct call encoding to `0x60EB8522` was found.

The native CPU0 task initializer is the bounded path
`0x60032DCE..0x60032E27`. Its ROM task-pointer lookup is:

```text
0x6003DF74 + (0x5F * 4) - 4 = 0x6003E0EC -> 0x61804ED0
```

The initializer copies record `+4` to TCB `+68`, so this record's entry
pointer at `+12` maps to TCB `+76`. Record `+4 == 0` is not sufficient to
classify the task as auto-started or dormant: constructor scheduling/creation
and the startup task-start loop have not been proven here.

Inside the client, the verified entry contract is:

1. CPU0 task creation/dispatch would enter `0x60EB8522` for task ID `0x5F`.
2. The client initializes local state, calls the SD/backend helper at
   `0x60EB8774`, walks the 11 records from `0x60F6E958`, and tests candidates
   through `0x60EB87E8`.
3. Candidate handling reaches `0x60069429` and `0x6006932D`. Values `0x0E00`
   and `0x0E0C` branch at `0x60eb862b/0x60eb8634` to advance the pattern
   pointer and continue searching. They are not claimed as accepted-update
   statuses. A zero result takes a separate path that increments a counter.

The wrapper literals at `0x602CA7C9` and `0x602CA7E5`
(`api_firmup_Check_FirmwareUpdate` and `api_firmup_Execute_Firmware`) remain
ordinary firmware-update API evidence. They do not identify a boot-only caller
or prove that task 95 is reached during startup.

## Trigger and independence qualification

The static evidence identifies the CPU0 task-record input (task ID `0x5F`)
and the client's candidate-selection inputs. It does not identify the external
boot event, key/strap state, menu action, task message, or caller that causes
task 95 to run. In particular, no physical `OK` key claim is made.

No guarded path establishes independence from modified stage-3/image-pipeline
initialization. Task-record registration does not establish task creation,
scheduler reachability, startup ordering, or image-pipeline independence.

## Explicit unknowns

The current [reproducible task-record audit](sd_entry_contract.py) guards the
CPU0 list, its 139-record terminator, the task-pointer lookup, the record-to-TCB
copy offsets and the activation-gate bytes. [Result](evidence/sd-entry-contract.json).
The inspected startup loop at `0x60032bd8..0x60032c25` tests mask `0x02` in
TCB+68 before calling `0x60032654`. Task95's ROM attributes are zero; the
inspected constructor's possible OR-mask `0x80` still leaves `0x02` clear.
Thus that gate skips those attribute forms. This is conditional byte/control-
flow evidence; later attribute changes, callbacks and activation callers are
not qualified, and no physical boot/recovery result follows.

- whether task 95 is auto-started or dormant;
- physical SD-entry trigger and boot reachability;
- SD/card mount and file-transfer behavior;
- camera acceptance, erase/program success, recovery, or restoration;
- whether any historical package can be recovered or safely loaded.

No camera, SD card, USB, download, native emulator, or modified firmware was
used for this result.
