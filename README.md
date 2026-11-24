# Olympus E120 firmware lab

Experimental firmware research for the **Olympus OM-D E-M10 Mark II (E120)**.
The aim is selectable, configurable in-camera looks using colour/HSL, tone,
white balance and grain, building on [fishcu/oly_fw_analysis](https://github.com/fishcu/oly_fw_analysis).

**Research prototype: not ready to install. No experimental firmware has been
flashed and no on-camera preset test has run.**
The firmware work targets exact stock **1.4**; the owner's camera was last
reported as **1.2**. Passing CPU-emulator tests does not establish image quality,
bootability, physical update delivery or recovery.

## Start here

- [Current status and open requirements](e120_lab/READINESS.md)
- [Current execution plan](e120_lab/EXECUTION-PLAN.md)
- [Offline blockers and prerequisites](e120_lab/OFFLINE-BLOCKER-AUDIT.md)
- [Profile-control requirements](e120_lab/PROFILE-REQUIREMENTS.md)
- [Tone-only test in the E120 emulator](e120_lab/TONE-ONLY-PROBE.md)
- [Lab tools, synthetic demo and reproduction](e120_lab/README.md)
- [Read-only USB baseline, 22 November 2026](e120_lab/USB-BASELINE.md)
- [Upstream research overview](UPSTREAM-README.md)

The lab contains bounded native CPU probes, assembly sources, parameter mappings,
source-bound evidence and regression tests. Two fixed A/B definitions exercise
HSL, tone, white balance and grain parameters. They are technical test values;
Classic Chrome, Classic Negative and Acros have not been photographically tuned
or validated on this camera. A complete on-camera preset editor is still open.

The committed evidence records each probe's scope and assumptions. Old reports
are historical; use `READINESS.md` and `EXECUTION-PLAN.md` for current conclusions.
Generated review packages and native build outputs remain local and must be
recreated from separately obtained, exact-hash inputs.

## Run without firmware or camera access

From the repository root, with Python 3.12:

```sh
python3 -m unittest e120_lab.test_lab e120_lab.test_oem_review -v
python3 -m e120_lab.lab demo --out generated/e120-synthetic-demo
```

The demo destination must be new. It writes clearly marked synthetic test data,
not a camera update. These checks do not need a USB connection, firmware download
or native emulator. Additional upstream checks and their dependencies are
described in [REPRODUCING.md](REPRODUCING.md).

## Inputs and repository boundaries

Original or decoded firmware, camera-update packages, personal photographs,
settings backups and compiled toolchains are not part of this repository.
Firmware identities and source hashes are recorded for reproducibility; obtain
required vendor inputs separately and verify their exact hashes. `.gitignore`
keeps common inputs and generated outputs local.

There is no camera-test release. Hardware testing, update delivery and recovery
need a separate, model-specific qualification and explicit authorization.
[The gated test plan](e120_lab/E120-CAMERA-TEST-PLAN.md) is research documentation,
not installation instructions.

## Related work

[Caduceus for E-P7](https://github.com/cakelesscoder/caduceus-ep7) is a useful
reference for SD-loaded looks and an on-camera editor. Our comparison used
commit `524eabd17db143d8a934674b2acc5c529c3bae3e` (6 November 2026).
At that snapshot it reported camera-tested E-P7 features, listed E-M10 II as
research only and left visible extra grain in colour images on the roadmap.
Those claims do not qualify an E120 port or its recovery path. No Caduceus port
has been integrated into this lab.

The [22 November source update](e120_lab/CADUCEUS-UPDATE-2026-11-22.md) records
new E-P7 CPU grain and E-M10 Mark I references. The former grain-roadmap status
is historical; these references still require a separate E120 port.

## Credits and licences

This project preserves the upstream research history and attribution. New code
under `e120_lab/` is covered by its [MIT licence](e120_lab/LICENSE). There is no
new blanket licence for the entire tree. Upstream and component-specific rights
are explained in [RIGHTS-AND-PROVENANCE.md](RIGHTS-AND-PROVENANCE.md) and
[LICENSES/](LICENSES/). Vendor firmware is not redistributed.
