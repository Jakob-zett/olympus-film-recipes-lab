# E120 camera-test and recovery gate

Stand: 2 November 2026. This is a review plan for a later, separately
approved physical test. No camera operation, firmware write, USB session or SD
write has been performed.

The current laboratory candidate is based on official E120 1.4 and proposes a
section-3 extension at `0x60662000..0x60665000`. Its two fixed A/B definitions
carry color/HSL, tone, WB and grain values. They are deliberately test values,
not calibrated Classic Chrome, Classic Negative or Acros equivalents.

The body is currently reported by Jakob-zett as firmware 1.2. That is a hard
precondition mismatch: the candidate review is tied to main hash
`fb6b2320ee2efe2c85ae71d5b6d6a410a5247602b7e737abdbca3475dceebede` and full
container hash `96ecf0fd58daa4f67cce9188542401c07f9ac33a60bf360be31eaa4b9a7cec0d`.
The untouched official stock hashes are main
`309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39` and full
file `ff9d302318ecf6e06c0b31c181fc6a185e93623e819749db31cec7977fa92052`.
The normal 1.2-to-1.4 update would be a separate official operation and has
not been approved or performed here.

## What is established before a camera test

- OM Digital Solutions lists E-M10 Mark II firmware 1.4, released 7 March
  2019, and identifies OM Workspace as the update application. The official
  update FAQ requires a fully charged battery and warns not to disconnect the
  cable during an update.
- The local lab has no E120-specific recovery proof. The existing recovery
  evidence starts inside an updater routine with synthetic input and explicitly
  does not demonstrate an OK-button boot path, failed-boot recovery or NAND
  restoration (`e120_lab/evidence/recovery-scope.json`).
- `docs/boot/pen-f/STARTUP.md` is explicitly a PEN-F build-3101 analysis, not
  an E120 startup trace. The E120-specific reports in this repository are
  bounded emulator evidence and do not show the physical SD-client trigger or
  a complete physical boot.
- The documented SD/USB/recovery traces in this repository are PEN-F traces.
  They are useful architecture references only and must not be treated as an
  E-M10 II rescue procedure (`docs/boot/pen-f/RECOVERY.md`).

## Hard preconditions before requesting approval

The transport for a **modified local candidate** is not established yet.
OM Workspace's official stock-update route is not evidence that it accepts a
locally rebuilt image. No E120-specific SD trigger, local-file injection or
same-version reinstall procedure is approved by this project. A concrete
candidate-delivery procedure and its model/version checks are a separate
pre-test gate; the sequence below does not supply such a procedure.

1. Read and record the camera's actual firmware version. It must be official
   E120 1.4 for the current candidate; otherwise stop and rebuild for the
   exact installed image.
2. Produce an independently verified, untouched E120 1.4 stock restore file
   and preserve its full hash beside the candidate. Do not rely on the lab's
   emulator recovery reports as a physical rescue guarantee.
3. Resolve candidate placement and loader contracts for the exact current
   build. Nineteen local literal matches remain open in the current OEM layout
   review;
   the expanded section is a numerical candidate, not a physical free-space
   proof. Cache/MPU/DMA, reload lifetime and full boot remain unqualified.
4. Establish a compatible updater computer. The local report is macOS
   `27.0.1` with OM Workspace `2.5.0.2`. The official page titled **OM
   Workspace Software Download**, checked 3 November 2026, lists macOS
   `13–15, 26` and supports Intel Core or later as well as Apple M1 or later.
   It does not list macOS 27, so compatibility with the local reported version
   remains unresolved. The page displays no separate publication/version date;
   the check date is recorded here.
5. Keep the test separately approved and reversible. No physical operation is
   implied by this document.

## Proposed controlled comparison

Use one fixed scene, tripod, lens, aperture, shutter, ISO and exposure. Record
the exact settings and retain JPEG+RAW for every frame. Make the sequence
repeatable and keep the original Olympus mode available as the control.

| Set | Current laboratory values | Purpose |
|---|---|---|
| Stock | Untouched Olympus mode | Baseline and restore comparison |
| A | HSL edits `(sector 2 saturation +17, sector 4 lightness −17)`, WB shift `(-2,+3)`, grain witness `256`, private tone witness A | First fixed marker definition |
| B | HSL edits `(sector 2 saturation −17, sector 4 lightness +17)`, WB shift `(+1,−1)`, grain witness `768`, private tone witness B | Second fixed marker definition |

These values come from the native lab fixtures and are not a claim that the
camera will produce a finished Fuji look.

The later test should use this order:

1. Capture three untouched Stock frames.
2. Select A using the candidate's explicitly documented trigger, then capture
   three frames.
3. Select B, capture three frames.
4. Return to A and capture two frames to test image isolation and repeatability.
5. Return to Stock/Olympus state and capture three frames.
6. If and only if the camera remains stable, power-cycle and repeat one Stock,
   one A and one B frame to observe persistence. Persistence is an observation,
   not a pre-assumed success condition.

At each step record: boot success, selected mode/marker, shutter completion,
JPEG/RAW creation, error messages, settings changes, restart behavior and
whether the output visibly differs from Stock. Do not infer a color effect from
menu state alone.

## Immediate stop conditions

Stop the test without improvising if the camera reports an incompatible
firmware, refuses the package, restarts unexpectedly, loses the display, fails
to complete a shutter cycle, produces no file, changes unrelated settings or
shows an unknown error. Do not attempt an undocumented button combination or
an unverified SD/USB recovery path. If a device becomes non-booting, the only
acceptable next action is a separately approved, documented official recovery
or service route; this project currently has no proven E120 rescue procedure.

## What the test can answer, and what remains later

The physical run can answer whether the candidate boots, whether the chosen
trigger reaches A/B, whether files are produced, whether A/B differ from Stock,
whether old images retain their own values, and whether a return to Stock is
observable.

It cannot by itself establish every available profile control, Fuji parity,
long-term flash reliability, recovery from arbitrary corruption, RAW-developer
equivalence or complete preview/recording parity. After a stable run, use the
captured files to tune HSL, tone, WB and grain against the Fuji references and
repeat the same controlled sequence. If the first run fails, keep the failed
boundary as evidence and do not broaden the patch.

## Sources and date

Official sources were checked on 2 November 2026:

- [OM Digital Solutions firmware table](https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/firm/e1/) — E-M10 Mark II 1.4, 7 March 2019; OM Workspace update route.
- [OM Digital Solutions firmware FAQ](https://explore.omsystem.com/us/en/faq/updating-your-firmware) — charged battery, do not disconnect during update.
- [OM Workspace Software Download and requirements](https://download.omsystem.com/pages/owdownload/en/) — checked 3 November 2026; lists macOS 13–15, 26 and Intel Core or later / Apple M1 or later.
- [E-M10 Mark II manual](https://download.omsystem.com/pages/inst/em10m2/manual_em10m2_ENU.pdf) — camera firmware menu reference.

The local recovery boundary is recorded in
`e120_lab/evidence/recovery-scope.json`; the local startup and PEN-F recovery
documents are cited above only to state their limits.
