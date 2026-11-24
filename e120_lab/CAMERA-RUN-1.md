# Erster Kameralauf mit fenykl und „Muted look“

Stand: 22.11.2026. Body E-M10 II, offiziell auf 1.4 aktualisiert. Loader
[atx/fenykl](https://github.com/atx/fenykl) `em10ii/fenykl-loader` (Container-SHA-256
`0c42be0e…`) per SD-Karte (64 GB SDXC, exFAT) mit OK beim Einschalten geflasht.
Plugin: fenykl `main` plus Option „Muted look“ (lokaler Branch `look-muted`).
Logs und Fotos liegen lokal unter `generated/camera-runs/` (Git-ignoriert).

## Belegt auf der Kamera

- Flash über exFAT-SDXC funktioniert; der Loader lädt `FENYKL.BIN` von exFAT.
- Unveränderter fenykl-`main` läuft vollständig (Menüreiter, cfg, HUD, Log).
- Erster eigener Build blieb nach der Log-Kopfzeile stehen: ENUM-Namensliste mit
  `NULL`-Abschluss (fenykl zählt das Array). Behoben, Simulatortest prüft jetzt die
  Deklaration.
- Korrigierter Build: Descriptorwort `0x60600CF8 = 0x605EEFF0` und
  `0x60600D2C = 0x605EFBC4` wie im Emulator; FNV-1a beider 3088-Byte-Tabellen
  stimmt mit dem exakten 1.4-Image überein. Umbiegen auf die Kopie und Rückgabe
  des Stockwerts laufen fehlerfrei (Log `stores`, `stock pointer back`).
- Alle Fotos tragen PictureMode `(3, 2)` = Muted. Damit ist Verarbeitungsschlüssel 3
  als Muted bestätigt (Schlüssel = ORF/JPEG-PictureMode-Wert).

## Nicht belegt / Befund

- Die JPEGs zeigen kaum Farbänderung. Zwei Ursachen sind bereits im Lab dokumentiert:
  1. **Cache:** Der 4184-Byte-Parameterblock trägt bei Descriptor +20 eine
     HSL-Generationskennung (`0x6047b7de`); die Farbkonfiguration wird nur bei neuer
     Kennung neu gebaut ([PRESET-CACHE](PRESET-CACHE.md), [JOB-OWNED-PRESET](JOB-OWNED-PRESET.md)).
     Das bloße Umbiegen des Tabellenzeigers erzeugt keine neue Kennung. Erwartung:
     erst ein Neuaufbau des Blocks (z. B. Bildmoduswechsel) übernimmt die Kopie.
  2. **Aktive Records:** Nur Records 0, 1, 2, 6, 7, 8, 9 wirken (Maske `0x03C7`,
     [WORKSPACE-PIXELS](WORKSPACE-PIXELS.md), genau diese Muted-Tabelle). Der erste
     Test benutzte Record 5 (inaktiv).
- JPEGs enthalten kein CMIO-P; für den Tabellennachweis RAW+JPEG verwenden.

## Farbbereiche der aktiven Records

Geometrie aus der Muted-Tabelle (Wort 0 = Mittelpunkt, Wort 1 = Breite, interne Winkel
in 1/65536 Umdrehung). Anker: In der OM-Workspace-Entwicklung der hellen Referenz
ändert Record 1 (intern 169,7°) den blauen Himmel (Lab-Farbton ≈ 295°, BT.601-
CbCr-Winkel ≈ 5°). Die Laufrichtung der internen Winkel ist mit einem Anker noch offen;
ein zweiter Kamera-Anker (CalR6 oder CalR2) entscheidet sie.

| Record | Mittelpunkt intern | Breite |
|---|---|---|
| 0 | 69,5° | 23,5° |
| 1 | 169,7° (blauer Himmel) | 32,0° |
| 2 | 134,8° | 20,0° |
| 6 | 49,0° | 24,0° |
| 7 | 140,4° | 13,0° |
| 8 | 75,7° | 22,0° |
| 9 | 73,7° | 34,5° |
