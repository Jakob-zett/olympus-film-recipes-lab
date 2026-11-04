# E120 custom-image delivery evidence

Stand: 4 November 2026. This is a bounded source review, not a delivery or
recovery procedure. No camera, USB, SD card or firmware writer was used.

The local E120 work does not currently contain a model-specific proof that a
modified E120 image can be delivered through an SD/OK-button path, a local USB
file path, or another camera-side custom-image mechanism. Current installable
HSL releases are for PEN-F. The repository also records historical E120
modified packages; that precedent must not be omitted or treated as a proof
of this candidate's physical delivery.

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

## Model-specific local leads

The existing [historical-patch inventory](../provenance/historical-patches.json)
contains E-M10 II 1.4 archive member `e1209999.bin`, 69,599,232 bytes, SHA-256
`cef7a8c1b47a894c7e4538d76f47ccd8d76ad8e637404f7022a2f601c1e2f577`.
Its recorded stock hash is the exact official 1.4 file used in this lab.
The recorded comparison has valid checksums, exact round-trip, 16 encoded
changed bytes, and a single 12-byte decoded Main span at offset `0x50d52b`;
components101/106 are unchanged. This is existing provenance data, not a new
third-party firmware download or an independently repeated physical test.
It establishes historical E120 modification/packaging precedent. Filename
alone does not prove the camera entry sequence, this candidate's acceptance,
or recovery after failed startup.

The exact official decoded Main also contains `DCOLYMP` at file offset
`0xf4d848` and model pattern `E120????BIN` at `0xf4d878`. These are E120 bytes,
not a PEN-F extrapolation. The [native startup request and SD-array binding](SD-PATTERN-OWNER.md)
are now checked: the four-pointer array at `0x615f949c` comes from copied
Main DATA at `0x601ecf5c`, with E120 as its first pattern. The candidate
consumer reads that array before its file-selection call. Physical entry
selection, startup reachability and this candidate's delivery still need
qualification; this software contract is not an update or recovery test.

The entry is a [CPU0 task record](E120-SD-ENTRY-CONTRACT.md), ID `0x5f`,
at `0x6003a128` with entry pointer `0x60eb8522` at +12. It is not a generic
service-ID60 descriptor. The inspected activation gate skips ROM attributes
zero (also after the constructor's possible OR80); later activation callers
and the physical trigger remain unknown. The [byte-guarded audit](evidence/sd-entry-contract.json)
therefore narrows registration, without proving recovery or stage3 independence.

The [native post-read packet comparison](evidence/loader-region-packet.json)
is byte-equal for Stock and the exact candidate. Its address words are
`0x61104000` and the following section boundary `0x60673000`. The added code
ends before that numeric interval. Hardware cache/MPU/DMA meaning and physical
ownership remain unqualified; no flush or permission patch was invented.

The next native contract now maps packet+12 to `0x99700058` and packet+8 to
`0x9970005c` with no prior-register input. Strict entry instead stops at its
first read `0x99700000`. The original diagnostic label calls the routine
`per_dbg_sup_setting` ([source binding](evidence/range-controller-source.json));
this debug-support name is not cache/MPU qualification. The actual cache
visibility and region-ownership mechanism therefore remain open elsewhere.
Two bounded caller searches also did not establish how Task95 is activated
or reached independently of the changed image-processing section.

The old author URL
`https://lightsnowdev.com/Olympus/OMD/OMD-E-M10II-firmware-flash.html`
is another model-specific lead. A previously retrieved 2025 archive capture
contains domain-parking content, not the original instructions. No procedure
is inferred from that capture's HTTP200 status. Archive/source research is
recorded separately in [the bounded check](LIGHTSNOW-E120-EVIDENCE.md).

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

No forum, reseller, secondary tutorial or unverified recovery claim is used
to authorize a device operation. The historical inventory and official-image
strings are leads of different strength, retained separately from physical
delivery and recovery claims.
