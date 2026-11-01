# Bundle layout audit

This report answers one narrow question: can the current section hold the
existing code, the private three-recipe bank (1,984 bytes), and the runtime
state? It is a size calculation, not a free-space or camera-safety claim.

The checked current linked code is 7,644 bytes. Together with the 480-byte
registry and 32-byte runtime state it uses 8,156 of the 8,192 bytes between
`0x60662000` and `0x60664000`; only 36 bytes remain before the registry.

The measured import object contributes 319 bytes of `.text`. Removing it is
therefore a small saving, not a solution to embedding the bank:

| Variant | Used bytes | Difference from current 8,192-byte section |
| --- | ---: | ---: |
| Current code + external bank | 8,156 | +36 free |
| Current code + embedded bank | 10,140 | 1,948 too large |
| No import code + external bank | 7,837 | +355 free (estimate until relinked) |
| No import code + embedded bank | 9,821 | 1,629 too large (estimate until relinked) |

Embedding the bank requires a larger section and a new exact link; deleting
the importer alone cannot fit it. The expanded variant below avoids making
physical SD import a prerequisite, but its placement remains unqualified. Any aligned loader
extent shown by the generated evidence is only a candidate. The unresolved
address references, section ownership, cache/MPU/DMA behavior and reload
lifetime still have to be qualified before a camera package can be considered.

An expanded-section contender was also measured without changing the bundle:
`0x60664800` gives 10,240 bytes and `0x60665000` gives 12,288 bytes from the
extension start. The latter leaves about 2,148 bytes after the current code,
registry, runtime state and an embedded 1,984-byte bank, so it is the first
candidate with room for a small Myset/startup hook. Both ranges still produce
five raw main-image literal candidates in the bounded scan; none is approved.
The original loader endpoint operand is at `0x60042041` and contains
`0x60662000`; the current baseline candidate changes it to `0x60664000`.
Either expansion would require rewriting that operand, rebuilding
the exact link, and rerunning the native loader/constructor and whole-range
reference checks. The evidence is in `evidence/bundle-layout-audit-final.json`.

Reproduce with:

```sh
PYTHONPATH=. python3 -m e120_lab.bundle_layout_audit \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/bundle-layout-audit.json
PYTHONPATH=. python3 -m unittest e120_lab.test_bundle_layout_audit
```

The actual expanded relink is implemented in [expanded_bundle.py](expanded_bundle.py).
Its [native report](evidence/expanded-bundle.json) verifies all twelve constructors,
publication of the original ready flag, relocated runtime lookup, and unchanged
embedded bank/code after initialization. It leaves 2,148 bytes before the bank.
This is an in-memory decoded candidate, without an exported update container.
It does not yet install the bank automatically or qualify physical placement.
