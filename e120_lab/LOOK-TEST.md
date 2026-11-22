# Desktop-Look-Test: Welche Regler braucht ein Fuji-Look wirklich?

Stand: 22.11.2026. Keine Kamera, kein Firmwareexport, keine Fotos im Repository.
[Werkzeug](look_test.py), [Tests](test_look_test.py). Ausgaben liegen lokal unter
`generated/look-test/` (Git-ignoriert).

## Frage

Die Firmwarearbeit lohnt sich laut Zielvorgabe nur bei überzeugender Nähe zu
den Fuji-Vorbildern. Bevor die Offline-Blocker weiter verfolgt werden, prüft
dieser Test an der hellen E120-Referenz `P9290438.orf`, **welche Art von
Regler** für Classic Chrome und Classic Negative tatsächlich nötig ist.

## Aufbau

- **Ziel:** dieselbe RAW, szenenlinear über LibRaw entwickelt (Kameramatrix,
  As-shot-WB), nach F-Gamut (= BT.2020), F-Log2 nach Datenblatt, dann die
  offizielle 65³-LUT aus dem GFX-ETERNA-55-Paket (Hash geprüft).
  Belichtung: Provia-Median an die OM-Workspace-Baseline angeglichen.
  Die leichte OM-Objektivkorrektur wird radial ausgeglichen.
- **Ausgang:** die unveränderte 16-Bit-OM-Workspace-Entwicklung.
- **Vier idealisierte Bearbeitungsmodelle**, per Ausgleichsrechnung angepasst:
  - `stock`: WB-Gains, Kontrast/Schatten/Lichter-Kurve, globale Sättigung:
    ungefähr das, was die Kamera ohne Firmwareeingriff bietet.
  - `hsl`: zusätzlich 12 Farbtonsektoren mit Ton-/Chroma-/Helligkeitsänderung:
    ungefähr das, was die H/S/L-Records im besten Fall leisten.
  - `split`: zusätzlich tonwertabhängige Tönung (Rot/Blau in Schatten bzw. Lichtern).
  - `hsl+split`: beides.
- **Zwei Vergleiche:** Olympus → Fuji-Look (enthält auch Grundunterschiede der
  Entwicklung) und Fuji Provia → Fuji-Look (gleiche Geometrie und Grundlage,
  isoliert den Charakter des Looks).

## Ergebnis (CIEDE2000, Median / 90. Perzentil)

| Look | Vergleich | Ausgang | stock | split | hsl | hsl+split |
|---|---|---|---|---|---|---|
| Classic Chrome | Olympus → CC | 6,2 / 7,2 | 1,7 / 4,8 | 1,5 / 4,7 | 1,4 / 4,1 | 1,2 / 4,0 |
| Classic Chrome | Provia → CC | 2,8 / 4,0 | 0,8 / 2,0 | 0,8 / 1,9 | 0,6 / 1,0 | 0,6 / 1,0 |
| Classic Neg. | Olympus → CN | 7,7 / 10,1 | 3,7 / 6,2 | 2,0 / 5,2 | 3,0 / 6,4 | 1,5 / 4,6 |
| Classic Neg. | Provia → CN | 5,6 / 8,3 | 3,4 / 4,6 | 1,3 / 3,4 | 3,0 / 4,2 | 1,0 / 2,4 |

Zur Einordnung: Olympus-Baseline gegen Fuji Provia liegt bei 4,0 / 5,0.

## Bedeutung

1. **Classic Chrome ist überwiegend mit vorhandenen Reglern erreichbar.**
   Weniger Sättigung (Chroma-Faktor ≈ 0,63), etwas mehr Kontrast, abgesenkte
   Schatten und Lichter decken den Großteil ab. Farbtonsektoren verbessern vor
   allem die Ausreißer (90. Perzentil 2,0 → 1,0 im Charaktervergleich); sie sind
   eine Verfeinerung, keine Voraussetzung.
2. **Classic Negative braucht tonwertabhängige Tönung, nicht in erster Linie HSL.**
   Mit HSL allein bleibt der Abstand groß (3,0 / 4,2). Die Tönung (weniger Rot
   in den Schatten, mehr Rot in den Lichtern) halbiert ihn (1,3 / 3,4).
   Erst beides zusammen erreicht 1,0 / 2,4.
3. **Folge für die Firmwarearbeit:** Für Classic Negative wären getrennte
   Kanal-Tonkurven oder eine Schatten/Lichter-Tönung der wichtigere Hebel als
   weitere H/S/L-Records. Ob die E120-Tonkurvenstufen kanalgetrennt arbeiten,
   ist im Labor noch nicht belegt.

## Grenzen

- Ein einziges Foto mit wenig Grün und Haut. Ein zweites, farbreicheres Motiv
  sollte die Aussage bestätigen.
- Die Modelle sind idealisiert. Sie sind weder OM-Workspace-Renderings noch
  Kamerawerte oder Rezepte. Die echten E120-Records haben unbekannte
  Wirkungsbereiche; Records 0/1 sind laut [Farbachsen](COLOR-AXES.md) nicht
  isoliert nutzbar, Record 11 ist leer.
- Das Ziel beruht auf der LibRaw-Farbmatrix und einer Video-LUT, deren
  BT.709-Ausgabe als sRGB-Codewerte angezeigt wird. Es ist nicht Fujis
  Foto-JPEG-Verarbeitung. Körnung, Schärfe und Rauschfilter sind nicht enthalten.
- ΔE misst Farbabstand, nicht Geschmack. Maßgeblich bleibt der Bildvergleich.

## Reproduktion

Benötigt numpy, pillow, rawpy, scipy sowie die lokal vorhandene Referenz und das
LUT-Archiv.

```sh
python3 -m e120_lab.look_test --raw photos/e120-daylight-reference/P9290438.orf \
  --baseline photos/e120-daylight-reference/P9290438-om-baseline.tif \
  --luts generated/fuji-references/gfx-eterna-55-3d-lut-v110.zip \
  --look classic-chrome --out generated/look-test/classic-chrome
python3 -m unittest e120_lab.test_look_test -v
```
