# E120 platform / user-extension: targeted primary-source check

Stand: 2026-11-04. This is a bounded source check for the requested register
pairs (`0x99700040..0x7c`, `0x99700070`, `0x99700004`) and the E-M10 II
platform identity. It does not replace the exact-build evidence for E120 1.4
(SHA-256 `309682...`).

## Directly applicable sources

1. **Olympus official product page (E-M10 Mark II).** The page identifies the
   camera and describes its design and 5-axis stabilization, but contains no
   processor/SoC name and no memory-map or user-extension documentation. It
   therefore does not establish a TruePic variant or map any `0x997...`
   register: <https://www.olympus-global.com/technology/design/product/omd_em10_mk2.html>
2. **Original open-source firmware-research repository.** The repository is
   source code and documentation, not a manufacturer publication. Its README
   explicitly says that comparisons include E-M10 models, that findings are
   build/model-specific, and that similar code does not imply identical
   hardware or interchangeable patches. It also states that the image
   processing hardware is not emulated. This is useful as a provenance and
   scope boundary only; it supplies no E120 `0x997...` register-pair map:
   <https://github.com/fishcu/oly_fw_analysis>

## Result

No new primary manufacturer or original-source evidence was found that maps
`0x99700040..0x7c`, `0x99700070`, or `0x99700004` to an E120 user-extension
cache/controller, nor that identifies the exact TruePic/SoC variant. The
existing native UDF14 integer-data-register observation remains an E120 code
observation with unknown register semantics; it must not be upgraded to a
platform-register identification. The AM33-2FADD analogy likewise remains
unproven for E120.

Negative scope: no firmware download was performed, no hardware was accessed,
no blog/forum claim was used, and the already-checked generic Panasonic
MN1030/MN103S manual was not repeated.
