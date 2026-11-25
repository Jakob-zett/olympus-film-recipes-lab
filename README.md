# Olympus E-M10 II film recipes: research lab

Research and tools behind **in-camera Fuji-style film recipes for the Olympus OM-D E-M10 Mark II
(E120, firmware 1.4)**: firmware analysis of the colour, tone, grain and toning paths, the fitting of
the recipes against the official Fujifilm LUTs, and the logs of the camera test runs.

The camera side is a plugin for the [fenykl](https://github.com/atx/fenykl) loader:
**[Jakob-zett/fenykl-film-recipes](https://github.com/Jakob-zett/fenykl-film-recipes)**, user guide in
its `docs/film-recipes.md`. This repository is a fork of
[fishcu/oly_fw_analysis](https://github.com/fishcu/oly_fw_analysis) and keeps its history.

Most notes in `e120_lab/` are written in **German**; file names, code and this README are English.

## Status (26 November 2026)

Running on one camera through the fenykl loader, tested over a series of camera runs:

- 12 film recipes plus Stock, switched with one Fn button, all in picture mode ART Grainy Film
  (colour turned back on), name in the viewfinder and in EXIF, start in film mode at power-on.
- Grain strength and grain size, split toning and the black-and-white filter looks confirmed on
  photos; a recipe change right after the shutter no longer reaches the photo just taken.
- Not possible without a code patch: a vignette in Grainy Film
  ([VIGNETTE-GRAINY](e120_lab/VIGNETTE-GRAINY.md)).
- Colour accuracy is a desktop model (median ΔE2000 1.6–2.8 against the Fujifilm F-Log2 LUTs), not a
  measurement against a Fuji camera.

## Start here

- [The recipes and how they are set](e120_lab/FILM-RECIPES.md)
- [State of all looks](e120_lab/LOOKS-STATUS.md)
- [Saul Leiter look](e120_lab/LEITER.md)
- Camera runs: [run 5](e120_lab/CAMERA-RUN-5.md), [runs 6–10](e120_lab/CAMERA-RUN-6.md)
- Mechanisms: [grain](e120_lab/GRAIN-PLUGIN.md), [grain size](e120_lab/GRAIN-SIZE.md),
  [split toning](e120_lab/TONE-TINT.md), [auto update](e120_lab/AUTO-UPDATE.md),
  [start mode](e120_lab/START-MODE.md), [recipe name in EXIF](e120_lab/EXIF-RECIPE.md),
  [black and white and vignette](e120_lab/MONO-VIGNETTE.md)
- [Lab tools and reproduction](e120_lab/README.md), [upstream research overview](UPSTREAM-README.md)

## Making the plugin headers

The fenykl plugin needs `look_recipes.h` and `look_tint.h`. They contain data from firmware files
and are never committed or published; generate them locally:

1. Your own firmware files with the exact hashes the scripts check: E-M10 II 1.4
   (`firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN`) and PEN-F build 3101
   (`firmware_files/penf-catalog/OLY_E_122_3101_0000_0000.BIN`).
2. Fujifilm's GFX ETERNA 55 3D LUT package (v1.10, download it from Fujifilm yourself) at
   `generated/fuji-references/gfx-eterna-55-3d-lut-v110.zip`, plus reference RAWs of your own
   (see [RECIPES](e120_lab/RECIPES.md)).
3. Fit the recipes, then write the headers into your fenykl checkout:

```sh
python -m e120_lab.fit_recipes
python -m e120_lab.export_look_header --out <fenykl>/sdk/projects/main/look_recipes.h
python -m e120_lab.tone_tint_model
python -m e120_lab.tone_tint_model --header <fenykl>/sdk/projects/main/look_tint.h
```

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

This lab publishes no firmware patch. What runs on the camera is the fenykl plugin
([fenykl-film-recipes](https://github.com/Jakob-zett/fenykl-film-recipes)); the lab
generates its two data headers from your own inputs and holds the analysis and the
camera-run logs. [The gated test plan](e120_lab/E120-CAMERA-TEST-PLAN.md) is older
research documentation, not installation instructions.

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
