# Joint adapter bundle (in-RAM candidate)

`joint_adapter_bundle.py` links the reviewed `complete_bundle.SOURCES`,
`preset_embedded_start.s`, `myset_early_adapter.s`,
`myset_late_adapter.s`, and `myset_return_adapter.s` into one section-3
candidate. The adapter definitions resolve the actual native targets
(`0x602991F1`, `0x6077CD34`, `0x6029C1EF`, `0x61874628`) and the linked runtime
symbols; no `0x1D9x` laboratory address is used in the linker definitions.

## Verified layout

| Region | Address / size |
|---|---:|
| selector seed | `0x60664BA4` / 1116 bytes |
| recipe bank | `0x60665000` / 1984 bytes |
| early handoff | `0x606657C0` / 16 bytes, 16-byte aligned |
| return history | `0x606657D0` / 16 bytes, 16-byte aligned |
| return busy | `0x606657E0` / 4 bytes |
| registry | `0x60665E00` / 480 bytes |
| runtime | `0x60665FE0` / 32 bytes |
| linked section end | `0x60666000` |

The link produced 10,152 bytes of combined code and 1,020 bytes of seed
slack. The readiness gates were rebuilt with the relocated runtime address;
all original function entries remain fixed, while only the reviewed extension,
gate sites, loader endpoint, and constructor append are changed in the
candidate. Source, code, gate, bank, seed, and candidate SHA-256 values are
written to the generated `report.json` by the builder. The bank reuses the
startup witness with nonzero WB/HSL in recipe A and distinct grain gains;
these are technical witnesses, not calibrated looks.

The builder now runs the original loader up to its storage request, then
models a complete transfer of the requested section and executes all 11 stock
constructors plus the appended registry constructor. It verifies that the
ready flag is published afterwards, all adapter records/runtime are zero,
and every loaded byte except the registry magic is preserved. A separate
native gate probe verifies the relocated runtime address and hook target.

The complete transfer supplies zeroed handoff/history/lock/runtime bytes.
The registry constructor only initializes the 480-byte registry; it does not
reset live owners or adapter history. Constructor-only, partial-transfer and
live reload are unsupported. Clearing those records during a live reload
would lose ownership information and is not a recovery procedure.

Reproduce (writes a report only; the candidate remains in memory):

```sh
PYTHONPATH=. python3 -m e120_lab.joint_adapter_bundle \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-joint-adapter-bundle
```

Evidence: [complete generated report](evidence/joint-adapter-bundle.json).

The [joint Myset flow](evidence/joint-myset-flow.json) additionally executes
the real patched early CALL: lazy startup, native prior-state save, recipe
preparation, actual stock inhibit rejection, native cancellation and cleanup.
It compares the complete staged color/tone/WB/grain payload with the bank.
This successful rejection test is not a successful normal Myset application.

```sh
PYTHONPATH=. python3 -m e120_lab.joint_myset_flow \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json \
  --out generated/new-joint-myset-flow
```

The [restore integration](MYSET-RESTORE-FLOW.md) adds native bank-save confirmation,
bank identity/readback, an original-receiver type guard and shortcut-return control.

## Limits

This is a candidate assembled and checked in RAM against the exact E120 1.4
main payload. It does not prove physical free space, boot, UI hook
installation, camera readiness, flash/update writing, recovery, or image
effect. The original camera/UI call sites are intentionally not patched.
