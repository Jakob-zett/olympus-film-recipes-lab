# E120 native SD-updater client: bounded static evidence

Status: **native startup request and model-pattern binding qualified; physical update path open**. This note does not establish that a
camera will accept, power, or safely apply an update.

## Pinned input and mapping

- Original decoded main: `generated/decoded/e120-main.bin`
- SHA-256: `309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39`
- Length: `21,364,672` bytes; flat analysis base `0x60021020`; end `0x61480fe0`.
- The existing pinned GNU MN103 objdump is `2.47.50.20260923`; its verified
  window metadata is in `e120_lab/evidence/package-address-map.json`.

## Model-specific native route

The original bytes contain the following updater literals:

| flat address | main offset | bytes / role |
|---|---:|---|
| `0x603a9cd1` | `0x388cb1` | `DCOLYMP    `, in the firmware-update API string group |
| `0x60f6e868` | `0xf4d848` | `DCOLYMP    `, immediately followed by `[firmup]File Init Err.` |
| `0x60f6e88c` | `0xf4d86c` | start of contiguous model pattern pool: `S120????BIN`, `E120????BIN`, `G120????BIN`, `H120????BIN`, `W120????BIN` |
| `0x60f6e898` | `0xf4d878` | exact `E120????BIN` wildcard |

The `E120????BIN` pointer is present in the original data word at
`0x601ecf5c` (`98 e8 f6 60` little-endian = `0x60f6e898`). Do not call that
word a loader relocation without replaying the loader. The surrounding pattern
pool is model-specific data in the main image, not a label invented by this
analysis.

The bounded native consumer is the existing `e120-sd-client` window
`0x60eb8522…0x60eb8774`:

1. At `0x60eb85e3`, it loads the native table pointer `0x60f6e958`. The
   original bytes decode this as eleven 28-byte records. Their stable fields
   are the record option at +4, an external/runtime pattern-array pointer at
   +16, a pattern count at +20, and a record ID at +24:

   ```text
   record address  option   pattern-array word  count  id
   0x60f6e958      0x60000  0x615f9498          1      2
   0x60f6e974      0x100000 0x615f94ac          1      0
   0x60f6e990      0x20000  0x615f94b0          1      5
   0x60f6e9ac      0x620000 0x615f94b4          1      10
   0x60f6e9c8      0x1300000 0x615f94bc         1      15
   0x60f6e9e4      0x4000000 0x615f94c8          1      11
   0x60f6ea00      0x4000000 0x615f94c0          1      18
   0x60f6ea1c      0x4000000 0x615f94d4          1      9
   0x60f6ea38      0x4000000 0x615f94c4          1      17
   0x60f6ea54      0x2c40   0x615f94d8          1      7
   0x60f6ea70      0x5000000 0x615f949c          4      1
   ```

   The +16 words lie outside the flat Main extent but inside its initialized
   DATA destination. The original startup request copies Main source
   `0x601d0000..0x601ef4cc` to `0x615dc540..0x615fba0c` through flash request
   `0x404af000 -> 0xa15dc540`, length `0x1f4cc`. The final record's four-pointer
   array at `0x615f949c` therefore comes from `0x601ecf5c`: its first entry
   points to `E120????BIN`, followed by G120/H120/W120. The earlier
   component101 assumption was unnecessary; the array belongs to copied Main
   DATA. [Native request and array proof](evidence/sd-pattern-owner.json).
   Storage transfer uses exact pinned bytes in this proof; no physical flash
   read or boot is claimed.
2. It reads each 28-byte record, advances the record pointer at
   `0x60eb8723`, and stops after 11 records at `0x60eb872a`.
3. Each candidate is passed to `0x60eb87e8` at `0x60eb861c`; its returned
   status is checked against `0x0e00` and `0x0e0c` at `0x60eb8624…0x60eb8634`.
4. A selected/constructed descriptor is sent onward through the native calls
   at `0x60eb86dc` and `0x60eb86fd`; the client then reports completion or
   failure through the logging/status calls in the same window.

The adjacent pinned windows map the rest of the software route:

- shared updater: `0x60eb8e8b…0x60eb9a24`
- update/backend boundary: `0x60eb9a7d…0x60eb9adc`

The first `DCOLYMP` literal has four direct native pointer-load sites in the
same firmware-update service cluster (`0x602ca8f0`, `0x602ca9e8`,
`0x602caac1`, `0x602cab5e`). Nearby wrappers at `0x602ca7c9` and
`0x602ca7e5` load the paired `api_firmup_Check_FirmwareUpdate` and
`api_firmup_Execute_Firmware` strings, then call the firmware-update service
(`0x60e533d0` / `0x602be184` family). This corroborates an update
client/service cluster, not an image-processing table.

The entry registration is now identified as [CPU0 task95](E120-SD-ENTRY-CONTRACT.md),
task ID `0x5f`, record `0x6003a128`; its code pointer is field+12. The former
service-ID60 interpretation was a misaligned descriptor read: `0x6003a144`
starts the next task record. Registration is not a boot-trigger proof.

## What this proves, and what it does not

This maps the updater client/record table and closes its initialized-DATA
pointer-array link to `E120????BIN`. The original code at `0x60eb85f8` loads
the array field; `0x60eb8617` reads the selected pattern pointer and
`0x60eb8618` stores it in the candidate descriptor before calling
`0x60eb87e8`. [Owner/provenance detail](SD-PATTERN-OWNER.md).

It does **not** prove SD-card activation, task reachability on a camera, USB
transport, battery/power behavior, flash erase/program success, recovery, or
that any historical package is safe to load. No device, SD card, USB path,
third-party download, flashing, or heavy emulator was used here.

The [offline inventory tool](sd_model_inventory.py) independently checks the
exact Main hash, three literals, the E120 string pointer word, all eleven
descriptor records and their out-of-image pattern-array targets. Its
[machine-readable inventory](evidence/e120-sd-model-inventory.json) is the
older static-only scope. The subsequent [owner verifier](sd_pattern_owner.py)
reruns the original startup-request instructions and decodes the array from
their exact DATA bytes; [its report](evidence/sd-pattern-owner.json) closes
that additional software contract. Neither labels the physical route safe.

```sh
PYTHONPATH=. python -m e120_lab.sd_model_inventory \
  --image generated/decoded/e120-main.bin \
  --out generated/e120-sd-model-inventory/report.json
```

## Next bounded action

The pattern-array initializer contract is now closed within the native
request/represented-storage scope. Physical entry selection, startup
reachability, stock restoration and separately approved testing remain open.
