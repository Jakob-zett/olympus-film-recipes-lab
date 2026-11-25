# Stand aller Looks (Prüfung 25.11.2026)

Header `look_recipes.h` + `look_tint.h` (fenykl `9791b97`, FENYKL.BIN `51fcac40…`), Rezepte `generated/recipes/`.

| Look | 12×H/S/L | Tonkurve | WB R/B (Q12) | Tönung | Genauigkeit (Median) | Film-Rezept |
|---|---|---|---|---|---|---|
| ClassicChrome | ✓ | ✓ | 4218/4041 | ✓ | ΔE 1,89 | Kodachrome64, Portra 400 |
| ClassicNeg | ✓ | ✓ | 3939/3667 | ✓ | ΔE 2,83 | Superia 400 |
| Provia | ✓ | ✓ | 4096/4096 | ✓ | ΔE 1,94 | – |
| Astia | ✓ | ✓ | 4070/4159 | ✓ | ΔE 1,91 | – |
| Velvia | ✓ | ✓ | 4066/4230 | ✓ | ΔE 1,92 | Velvia 50 |
| ProNegStd | ✓ | ✓ | 3966/4125 | ✓ | ΔE 1,60 | Portra 160 |
| Eterna | ✓ | ✓ | 4048/4046 | ✓ | ΔE 1,94 | CineStill800 |
| RealaAce | ✓ | ✓ | 4083/4054 | ✓ | ΔE 2,22 | Reala 100 |
| EternaBB | ✓ | ✓ | 3948/3861 | ✓ | ΔE 1,62 | BleachBypass |
| Acros | ✓ (S −1000, L) | ✓ | Kamera | neutral (Absicht) | ΔL* 1,70 | Acros 100 |
| AcrosYe | ✓ | ✓ | Kamera | neutral | ΔL* 1,70 | Tri-X 400 |
| AcrosR | ✓ | ✓ | Kamera | neutral | ΔL* 1,75 | Delta 3200 |
| AcrosG | ✓ | ✓ | Kamera | neutral | ΔL* 1,69 | – |
| Monochrome | ✓ | ✓ | Kamera | neutral | ΔL* 1,74 | – |
| Leiter | ✓ | ✓ | 4553/3659 | ✓ (neu) | ΔE 2,39 → 1,91 mit Tönung | Saul Leiter |

Korn, Korngröße und Vignette sind unabhängig vom Look und wirken bei allen im Bildmodus Grainy Film.
Gefunden und behoben: Die Builds vor `7298c08` hatten keine `look_tint.h` (Tint = Look wirkungslos);
Leiter hatte keine Tönung. Alle Genauigkeiten aus dem Desktop-Modell, auf der Kamera noch nicht gemessen.
