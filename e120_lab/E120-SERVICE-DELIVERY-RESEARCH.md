# E120 service/delivery research (bounded)

Stand: 3 November 2026. This is documentation-only research. No camera,
USB connection, SD card, firmware writer, firmware download, or external
message was used. The unchanged local baseline remains E120 1.4 main
`309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39`; the
review candidate remains `fb6b2320ee2efe2c85ae71d5b6d6a410a5247602b7e737abdbca3475dceebede`.

## Result

No model-specific proof was found that the E-M10 Mark II / E120 accepts a
modified image through an SD-card boot/update path, a local USB file path, or
another camera-side custom-image transport. The findings below are limited to
the two named source paths searched; they are not a global impossibility claim.

## Path 1 — original manufacturer E-M10 Mark II documentation

- Model: Olympus OM-D E-M10 Mark II (E120); manual is the manufacturer-hosted
  English instruction manual, current firmware context up to the manual's
  publication (the official firmware index separately lists E-M10 Mark II
  version 1.4, released 7 March 2019).
- Exact URLs:
  - https://download.omsystem.com/pages/inst/em10m2/manual_em10m2_ENU.pdf
  - https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/firm/e1/
  - https://learnandsupport.getolympus.com/support/e-m10-mark-ii?keyword=&page=1
- Evidence: the manual exposes only a `Firmware` item that displays the
  product firmware version (p. 98; PDF text lines 3760–3775), and describes
  USB computer connectivity. The manufacturer support instructions direct the
  user to a fully charged battery plus Digital Camera Updater/OM Workspace
  and warn not to disconnect USB until `OK`; the update index lists E-M10 Mark
  II 1.4. No SD filename convention, service-key sequence, modified-file
  acceptance rule, or E120 recovery procedure is documented in this path.
- Delivery implication: official normal updater route is identified; custom
  E120 image delivery is **not proven**.
- Physical test status: none; camera/USB/SD untouched.

## Path 2 — maintainer-origin firmware-analysis repository

- Maintainer/source: fishcu, `oly_fw_analysis`, repository main as reviewed
  3 November 2026.
- Exact URLs:
  - https://github.com/fishcu/oly_fw_analysis
  - https://raw.githubusercontent.com/fishcu/oly_fw_analysis/main/README.md
  - https://github.com/fishcu/oly_fw_analysis/releases
- Model/version scope: README says comparisons cover E-M10 models, but the
  ready-to-install releases are explicitly PEN-F HSL packages. The README
  warns that matching labels/similar code do not imply interchangeable patches
  and links model-specific update/recovery limits. No E120/E-M10 Mark II
  newly released HSL installer or physical delivery result is supplied by
  the README/release path. A later inspection of the existing provenance
  inventory did find historical E120 `e1209999.bin` packages, including an
  E-M10 II1.4 comparison against this lab's exact stock hash. See the
  [updated evidence](E120-DELIVERY-EVIDENCE.md); the earlier wording that no
  E120 custom file/filename was recorded anywhere in the repository was too broad.
- Delivery implication: this is useful maintainer-origin scope evidence, not
  E120 custom-file support. PEN-F (E122) material is deliberately not
  generalized to E120.
- Physical test status: repository reports distinctions between code/modelled
  checks and physical tests, but no E120 physical delivery test is reported;
  no local physical test was performed.

## Current handoff

The concrete transport entry remains open. Keep the firmware baseline and
candidate identities above unchanged. Any future camera test requires a
separately approved, exact-version-compatible transport and an independently
documented stock restoration route.

