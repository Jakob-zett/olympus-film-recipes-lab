# E120 offline lab

Current development priority: [complete the relevant profile controls](PROFILE-REQUIREMENTS.md),
especially grain, before designing the three additional looks. The older
single-parameter bundle is not a recipe implementation.

Earlier technical deliverable: [revised candidate and package qualification](DELIVERY.md).
The original record-0 demo is historical; only the record-2 specification in
`release_candidate.py` is accepted by the review-package builder.

New code: MIT. Upstream dependency: see [rights](../RIGHTS-AND-PROVENANCE.md).
The `lab` CLI has no network, USB, camera, update, or installation commands. Its only
modification command accepts the exact generated synthetic fixture. Actual
firmware can only be inspected, using the upstream stock catalogue allowlist.
The subsequent [native PoC](NATIVE-POC.md) adds bounded execution of actual E120
instructions with an in-memory one-byte parameter change. It saves reports only.
The [pipeline extension](PIPELINE.md) additionally executes E120's 1,116-byte
request packer, owner-record linking, higher color configuration and native
coefficient-bank selection. Complete capture/preview execution remains open.

## Reproduce

Run from the repository root with Python 3.12. The new lab uses the standard
library and the existing `oly_container` module; no package installation is
needed. Upstream's full import check also needs Pillow.

```sh
python3 -m unittest e120_lab.test_lab -v
python3 tools/run_checks.py
python3 -m e120_lab.lab demo --out generated/e120-lightness
python3 -m e120_lab.lab demo --sector 2 --axis h --slider 7 --out generated/e120-hue
python3 -m e120_lab.lab catalog --out generated/e120-catalog
# Run both suites and save their complete logs plus source hashes:
python3 -m e120_lab.check --out generated/e120-checks.json
```

Every output directory must be new. Running an existing destination fails
without replacing its contents. `generated/` is ignored by upstream Git rules.
The checked-in `e120_lab/evidence/` contains this investigation's small reports
and synthetic data only. It contains no vendor firmware.

The verified local Python is:

```text
~/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3
Python 3.12.14; bundled Pillow available
```

Use that full executable in place of `python3` on this machine. The default
Homebrew Python 3.14.3 lacked Pillow: the first upstream import check stopped
there. No dependencies were downloaded to resolve this; the existing Python
3.12 environment passed the full default check. Exact run output and input/source
hashes are recorded in [checks.json](evidence/checks.json).

## What the demo establishes

The 4,096-byte payload begins with a conspicuous synthetic-data marker and uses
invented values, including fake LUT bytes. It borrows the documented PEN-F
layout as an **experimental hypothesis**, never an established E120 layout:

- Twelve records of 28 bytes; signed little-endian H/S/L at +12/+14/+16.
- Wheel sectors 0…11 map to records 0,6,1,7,2,8,3,9,4,10,5,11.
- H coefficient = −1000 × slider. L uses the documented nonlinear lookup.
- Saturation edits are refused: the native sector gains and fixed-point
  conversion cannot be replaced with a raw slider number.

Default demo: sector 0, L +6 → coefficient 250 (`fa 00`) at **synthetic** offset
144, changing one byte. Hue example: sector 2, H +7 → −7000 (`a8 e4`) at
**synthetic** offset 168. Neither offset is an E120 patch address.

The demo validates the exact fixture hash and neutral original field, preserves
all bytes outside that halfword, and exercises upstream decode/re-encode,
checksum repair, metadata preservation and byte-exact rollback. The synthetic
OE wrapper uses an invented `ffff` model tag and remains in memory only.
Saved `.synthetic` files are marked decoded test data, not update containers.
Nothing executes MN103 firmware or simulates image pixels.

## Later: inspect a separately verified local stock input

The E120 inspection has now been run against officially downloaded, exact-hash
1.4 stock. A broader [comparison](evidence/stock-comparison/report.json) against
official PEN-F 3101 found eleven exact generic table matches; the dedicated
PEN-F COLOR table had no exact match. Accepted hashes are in [FINDINGS.md](FINDINGS.md).

```sh
python3 -m e120_lab.lab inspect /path/to/OLY_E_120_1400_0000_0000.BIN \
  --out generated/e120-stock-inspection

# Optional exact byte comparison to a separately supplied, pinned PEN-F 3101:
python3 -m e120_lab.lab inspect /path/to/OLY_E_120_1400_0000_0000.BIN \
  --penf-stock /path/to/OLY_E_122_3101_0000_0000.BIN \
  --out generated/e120-table-comparison
```

The inspector accepts only catalogue stock entries for E-M10 II. It checks the
whole-file SHA-256, size, component count/order, component hashes, model bytes,
builds, addresses, offsets, checksums and round trip. Historical modified files,
new builds and arbitrary files are refused. There is no CLI hash-bypass option.
A catalogue hash identifies a file; independent vendor provenance still needs
checking before treating it as authoritative stock.

Output is JSON only: component evidence, bounded diagnostic strings and optional
exact matches to the pinned 3,028-byte PEN-F table. Strings and matches are leads,
not proof of active code. No match does not exclude a different E120 HSL table.
The tool never assigns an E120 CPU address from a container address, and never
emits decoded stock dumps or a patched stock image.

## Tests

Tests cover the 360 combinations of twelve sectors, two axes and fifteen
positions, sign/byte order, unchanged neighbors, zero edits, bounds, wrong hashes,
altered fixtures, metadata mismatches, corrupt checksums, unknown stock, wrong
models, non-stock roles, optional reference matching, read-only inputs,
reproducible outputs and overwrite refusal. Fake catalogue entries used in tests
are injected only through mocks; production CLI identities stay pinned upstream.

Passing these tests proves the analysis mechanics and synthetic contracts.
It does not qualify the E120 image pipeline, bootability, firmware acceptance,
camera recovery, color quality or any physical update procedure.
