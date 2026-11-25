# Look „Leiter“: Saul Leiters Farbfotografie

Keine Fuji-Simulation trifft Saul Leiters Farbfotos der 1950er (Kodachrome/Ektachrome, oft
überlagert): eine stille, gedämpfte, leicht warme Welt mit tiefen Schatten und weichen Lichtern, in der
Rot und Orange (Schirme, Schilder, Mäntel) leuchten. Grün wird oliv und blass, Blau ein stumpfes Petrol.

## Ziel und Anpassung

[fit_recipes.py](fit_recipes.py) `GRADED['leiter']`: Ziel = Classic-Chrome-LUT (GFX ETERNA 55, F-Log2)
auf den beiden Referenz-RAWs, darauf `leiter_grade` in CIELAB LCh:

| Bereich | Chroma | Farbton | Helligkeit |
|---|---|---|---|
| alle | × 0,80 | | Kurve x^1,12, Lichter −5 % weich |
| Rot (~35°) | bis × 1,35 | | bis −4 bei satten Rottönen |
| Orange (~62°) | bis × 1,15 | | |
| Grün (~140°) | bis × 0,55 | −8° (Richtung Oliv) | |
| Blau (~245–260°) | bis × 0,65 | −12° (Richtung Petrol) | |
| Wärme | a* +1, b* +3 × Helligkeit | | |

Dann wie die Fuji-Looks: Tonkurve/WB und 12 × H/S/L mit den Olympus-Antworten.
ΔE2000 (Median/p90) zum Ziel: Basis 6,7/9,4 → nur Ton/WB 3,7/8,6 → Rezept **2,4/4,9**.
Vorschau: `generated/recipes/leiter.jpg`, Farbkreis `generated/recipes/leiter-wheel.jpg`.

Die Abstimmung ist eine Interpretation, keine Messung an Leiters Abzügen. Satte Farben außerhalb
S ≈ 680 bleiben wie bei allen Looks unverändert.

## Im Plugin

Look „Leiter“ (letzter Eintrag von „Muted look“) und Film-Rezept **„Saul Leiter“**:
Leiter + Grain Weak + Grain size ×1,5 + Tint Look + Vignette Soft.

Tönung ([tone_tint_model.py](tone_tint_model.py), auch für gradierte Looks): ΔE2000 2,39/4,85 → **1,91/3,87**.

Header neu erzeugen:

```sh
python -m e120_lab.fit_recipes --looks leiter
python -m e120_lab.export_look_header --out <fenykl>/sdk/projects/main/look_recipes.h
```
