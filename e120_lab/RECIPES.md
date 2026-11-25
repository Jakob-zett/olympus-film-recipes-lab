# 12-Farben-Fuji-Rezepte für die E-M10 II

Stand: 24.11.2026. Werkzeuge: [hsl12.py](hsl12.py), [fit_recipes.py](fit_recipes.py),
[export_look_header.py](export_look_header.py). Plugin: fenykl `main`, Option „Muted look“
(lokaler Branch `look-muted`). Ausgaben unter `generated/recipes/` (Git-ignoriert).

## Grundlagen, neu belegt

- **Aktiv-Maske = Tabellen-Trailer** (u16 bei +3024). Muted: `0x03C7` (Records 0, 1, 2, 6–9),
  gemeinsame Tabelle: `0x03CF`. Die E-M10-II-Konfiguration übernimmt den Wert bei +0x5D0
  (Emulator); `0x0FFF` schaltet alle 12 Records frei.
- **PEN-F-COLOR-Tabelle als Vorlage:** gleiche 3028-Byte-Struktur und gleicher Builder, Maske
  `0x0FFF`, 12 benannte Sektoren ([HSL_TABLES](../docs/color/pen-f/HSL_TABLES.md)). Im Emulator
  erreichen alle 36 Rezeptwerte die E-M10-II-Konfiguration unverändert.
- **Olympus-Farbkorrektur ist linear und additiv** in den H/S/L-Koeffizienten
  (`CYC16Bit::ColorCorrect`, OM Workspace 2.5.0.2, ±1 Rundungseinheit).
  `CYC16Bit::CbCr2HS` = Winkel/Betrag in der CbCr-Ebene (0…32768 = 0…360°, Betrag ≤ 1023).
- **Eichung Bild → Olympus-CbCr:** BT.601 der sRGB-Werte, gedreht um −4°, skaliert ×1700.
  Gegen die OM-Workspace-Entwicklung mit Record 1 +256 (Himmel): R² 0,73.

## Anpassung

Für jeden Look: offizielle GFX-ETERNA-55-F-Log2-LUT auf denselben zwei E120-RAWs als Ziel.
Modell: Weißabgleich und Tonkurve, Entfernen der Stock-Natural-Tabelle (Basisrender),
dann 12×H/S/L auf PEN-F-Geometrie mit vorberechneten Olympus-Antworten. Regularisiert
über benachbarte Sektoren und nach Pixelbelegung.

| Look | ΔE2000 Median vorher → nachher |
|---|---|
| Classic Chrome | 4,0 → 1,9 |
| Classic Neg. | 6,5 → 2,8 |
| Provia | 2,9 → 1,9 |
| Astia | 3,7 → 1,9 |
| Velvia | 5,3 → 1,9 |
| Pro Neg. Std | 3,1 → 1,6 |
| Eterna | 3,6 → 1,9 |
| Reala Ace | 3,3 → 2,2 |
| Eterna Bleach Bypass | 7,0 → 1,6 |

## Grenzen

- Desktopmodell: Natural-Basisrender statt Muted, Eichung an einem Record, zwei Motive.
  Das Kamera-JPEG kann abweichen; erst ein Kameralauf bestätigt die Wirkung.
- Weißabgleich (Q12-Faktoren relativ zu Provia, über die fenykl-Farbmatrix-Basen) und Tonkurve
  (Muted-Y-Kurve `0x605DF74E`, im Speicher überschrieben) sind seit fenykl `137992c` im Plugin;
  auf der Kamera noch nicht geprüft. Die Tonkurve gilt für Muted bei Kontrast 0. Classic Neg.s
  tonwertabhängige Tönung ist im P-Modus nur angenähert; auf dem
  Grainy-Film-Farbträger liefert die Option „Tint“ eigene R/G/B-Gamma-Kurven ([TONE-TINT](TONE-TINT.md)).
- Die Kamera baut die Farbkonfiguration nur bei neuer HSL-Generation neu
  ([CAMERA-RUN-1](CAMERA-RUN-1.md)); nach Rezeptwechsel Bildmodus wechseln. Spur für ein
  automatisches Update: Neuaufbau `0x60483005` (freien Block `0x604831b5`, vorbereiten `0x6048327a`,
  erzeugen `0x6047fd3d`, veröffentlichen `0x60483209`), erreicht aus den Dienstfunktionen
  `0x6053639a`/`0x604f801c` ohne direkten Zeigerverweis. Noch kein sicherer Auslöser gefunden.
- Körnung ist noch nicht im Plugin.
