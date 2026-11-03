# E120 custom-image delivery evidence

Stand: 3 November 2026. This is a bounded source review, not a delivery or
recovery procedure. No camera, USB, SD card or firmware writer was used.

The local E120 work does not currently contain a model-specific proof that a
modified E120 image can be delivered through an SD/OK-button path, a local USB
file path, or another camera-side custom-image mechanism. The only complete
custom-package delivery material in the upstream project is explicitly for
PEN-F.

The primary upstream repository says that PEN-F has the deepest coverage and
that the other camera families, including E-M10, are comparison/research
targets; it warns that similar code does not imply interchangeable patches.
Its published installable releases are named PEN-F HSL packages. [Upstream
README](https://github.com/fishcu/oly_fw_analysis) identifies that scope and
the [PEN-F recovery reference](https://github.com/fishcu/oly_fw_analysis/blob/main/docs/boot/pen-f/RECOVERY.md)
is model-labelled throughout.

That recovery reference documents a PEN-F SD client searching `DCOLYMP` and
`E122????BIN`, but explicitly says the physical OK+power selection is not
connected end to end. Its update/recovery observations therefore cannot be
promoted to E120 evidence. The local E120 startup analysis likewise does not
show a physical SD-client trigger or a complete physical boot.

The official OM Digital Solutions E-M10 page provides the normal firmware
index and lists E-M10 Mark II 1.4. It does not document a custom-image
delivery path for E120. The official OM Workspace page describes downloading
and updating camera software through OM Workspace, but that is the normal
vendor update route, not proof that a modified E120 container will be accepted
or that an interrupted update is recoverable.

For the current review candidate, the exact identities are separate from the
stock identities:

- Stock E120 1.4 main: `309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39`
- Stock E120 1.4 full file: `ff9d302318ecf6e06c0b31c181fc6a185e93623e819749db31cec7977fa92052`
- Review candidate main: `fb6b2320ee2efe2c85ae71d5b6d6a410a5247602b7e737abdbca3475dceebede`
- Review candidate full container: `96ecf0fd58daa4f67cce9188542401c07f9ac33a60bf360be31eaa4b9a7cec0d`

The candidate manifest records the body as user-reported firmware 1.2, the
development image as 1.4, and no completed update or camera action. The E120
candidate therefore has no proven physical delivery route yet. A future test
would need a separately approved, exact-version-compatible normal updater path
and an independently documented stock restoration route; neither is supplied
by the PEN-F material.

## Sources checked

- [fishcu/oly_fw_analysis README](https://github.com/fishcu/oly_fw_analysis), checked 3 November 2026: model scope and PEN-F release scope.
- [fishcu/oly_fw_analysis PEN-F recovery reference](https://github.com/fishcu/oly_fw_analysis/blob/main/docs/boot/pen-f/RECOVERY.md), checked 3 November 2026: PEN-F-only SD/OK+power and recovery limits.
- [OM Digital Solutions E-M10 firmware index](https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/firm/e1/), checked 3 November 2026: official E-M10 Mark II 1.4 listing.
- [OM Workspace Software Download](https://download.omsystem.com/pages/owdownload/en/), checked 3 November 2026: normal OM Workspace update application; no E120 custom-image route documented.

No forum, reseller, secondary tutorial or unverified recovery claim was used.
