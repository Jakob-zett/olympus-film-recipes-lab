# E120 range-register descriptor contract

Status: static byte-exact audit plus two native write-only output cases on
the unchanged E1201.4 Main. This qualifies descriptor encoding and the register writes performed by
`0x60080b75`; it does not identify the underlying peripheral, and does not
claim cache, MPU, DMA, executable-permission, or physical-memory semantics.
No camera, storage or real MMIO was accessed; a full controller call did not return.

The native diagnostic branch at `0x60080eaa` references the ROM label
`[DbgSup-function::per_dbg_sup_setting]` at `0x601144c4`. The
[byte-guarded source audit](evidence/range-controller-source.json) establishes
that SDK name and the first controller address `0x99700000`. This is a
debug-support source label, not evidence that the routine performs a cache
flush or grants executable MPU permissions.

## Descriptor layout (the callee receives `a0`)

The descriptor is a 20-byte frame.  The following names describe only the
observed data flow:

| offset | encoding | proven use |
|---:|---|---|
| `+0` | bank selector, observed `0` or `4` | selects one of the two register banks; other values return an error path |
| `+1` | mode byte | read at `0x60080cc5..`; form0 clears low five bits, form1 clears them then sets bit0, in the inspected control-word path |
| `+2` | pair selector, one of `1,2,4,8` | selects one register pair within the selected bank |
| `+3` | boolean control byte | validated at most1; shifted16 in the inspected bank0 path after clearing mask`0x30000` |
| `+4` | boolean control byte | validated at most1; shifted17 in the inspected bank0 path |
| `+8` | raw pair word | written to the selected pair's second register |
| `+12` | raw pair word | written to the selected pair's first register |
| `+16` | bitmap-control flag | forms1/0 set/clear mask `pair_selector << bank_selector` in `0x99700004` |
| `+5..+7,+17..+19` | padding/not read in the audited paths | no semantic claim |

Before dispatch, the callee clears the low two bits of `0x99700000`; on its
normal return it sets those two bits.  It also updates `0x99700010` as above
and returns a status in `d0`.  These are register-level facts, not a named
hardware operation.

## Pair destination map

For bank `+0 == 0`, selector `+2` maps to pairs:

```
1 -> 0x99700040 / 0x99700044
2 -> 0x99700048 / 0x9970004c
4 -> 0x99700050 / 0x99700054
8 -> 0x99700058 / 0x9970005c
```

For bank `+0 == 4`, the same selectors map `0x20` bytes later:

```
1 -> 0x99700060 / 0x99700064
2 -> 0x99700068 / 0x9970006c
4 -> 0x99700070 / 0x99700074
8 -> 0x99700078 / 0x9970007c
```

The map is obtained directly from the four compare-and-store branches in each
bank.  A selector outside `1,2,4,8` returns status bit `1` and does not write a
pair.  The bank values are likewise constrained by the two dispatch paths.

## Two targeted caller paths

1. **Post-read loader (`0x600420b7..0x60042101`).**  The caller writes header
   bytes `00 00 08 01 01` at `SP+12`, stores the selector-8 result at `+8`,
   the converted table value at `+12`, and writes `1` at `+16`.  Thus the
   callee receives bank `0`, pair selector `8`, control bytes `1,1`, and an
   active flag of `1`.  The exact packet observed in the existing evidence
   supplies ordered output values `0x60673000` and `0x61104000` to destinations
   `0x99700058` and `0x9970005c`. Its bitmap mask is `8 << 0 = 8`, not
   `1 << 0`. This is the loader's
   post-read register programming step, not proof that the pair is a cache or
   executable-memory range.

2. **Shared range builder (`0x600817ef..0x600818a2`).**  The caller builds a
   descriptor at `SP+32`: `+0` is the previously selected bank value (`d2`),
   `+2` is a normalized selector in `{1,2,4,8}`, `+3` is the selected control
   byte (`d3`), `+4` is the derived enable/control byte, `+8/+12` are two
   converted words, and `+16` is explicitly `1`.  It then calls the same
   callee.  This independently confirms that the 20-byte frame is a reusable
   bank/selector/pair/control record rather than a loader-only ad hoc packet.
   Since the preceding matcher chooses `d2`, `d3`, and the pair values, this
   path is reported symbolically and no runtime bank or peripheral identity is
   guessed.

## Lifetime and limits

The only lifetime-like behavior proven is the `+16` flag's update of the
control word at `0x99700004`, plus the callee's transient low-bit sequencing at
`0x99700000`.  Neither indicates whether a programmed pair is memory mapping,
cache visibility, MPU permission, DMA coherency, or ownership.  No readiness,
register-zero, quiescence, unload/reload, or physical-attachment assumption is
introduced.  Consequently this contract does not justify adding a flush,
barrier, permission patch, or guessed descriptor to the E120 candidate.

The [native probe](loader_register_writer_probe.py) strictly stops at the first
controller read `0x99700000`, then separately qualifies only the pair-writer
excerpt `0x60080b87..0x60080c53` against two fills and byte guards. No initial
controller value is supplied. This narrows encoding without establishing
physical controller admission or a complete function return.

## Evidence and reproducibility

- Main image: `generated/decoded/e120-main.bin`, base `0x60021020`, SHA-256
  `309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39`.
- Prior packet evidence: `evidence/loader-region-packet.json`; its stock and
  exact-candidate packets are byte-equal and remain outside the extension
  boundary as documented in `LOADER-CACHE-CONTRACT.md`.
- Relevant entry/call sites: `0x60080b75`, `0x600420b7`, `0x60042217`, and
  `0x600818a2`.
