# Schwarzweiß-Looks (Acros) und Vignette auf der E-M10 II

Stand: 25.11.2026. Lab, Desktopbibliothek, statische Firmwareanalyse und MN103-Emulator.
**Kein Kamerazugriff, nichts auf der Kamera geprüft.**

## A. Mono-Rezepte über „Muted look“

### Erreicht minimale Sättigung echtes Grau? Ja, bis S ≈ 520

Native Probe mit `CYC16Bit::ColorCorrect` (OM Workspace 2.5.0.2, PEN-F-Tabelle, alle 12 Records):

- Die S-Änderung ist **Koeffizient × Gewicht(S, H)**. Das Gewicht ist ≈ 0,0024 × S bis S = 384,
  fällt dann ab (448: 0,78 × …, 640: 0,14) und ist **ab S = 680 null** (harte Grenze; weder die
  Record-Felder noch die vier/sechs LUTs der Tabelle verschieben sie, nur die Form darunter).
- Der Aufrufer `CYC16Bit::YCC16` klemmt danach S + dS auf 0…1023 (`bic w9,w9,w9,asr #31`
  nach den zwei ColorCorrect-Aufrufen). Ein übersteuerter negativer Wert gibt also **Grau,
  nicht die Gegenfarbe**. Das Lab-Modell `hsl12.apply` klemmte bisher nicht; korrigiert.
  Die bisherigen Farbrezepte sind davon nicht betroffen (alle S > −420).
- Mit **S = −1000** in allen Records ist jedes Pixel bis S ≈ 520 exakt grau (Olympus-Skala;
  BT.601-Chroma ≈ 0,3). Darüber bleibt Restfarbe, ab S 680 volle Farbe. Auf den beiden
  Testfotos: Rest-Chroma p99 = 0. Auf der Farbscheibe der Vorschau bleibt der äußere Ring farbig.
- L wirkt ebenfalls proportional zu S (dY ≈ L × 0,0007 × S bis 384, mit dem Eingangs-S
  vor der Entsättigung): genau das Verhalten eines Farbfilters. Grau bleibt unberührt.

Risiko: S = −1000 und |L| ≤ 1000 liegen außerhalb des Editorbereichs (±7 = ±300). Ob die
ISP-Register 11 Bit vorzeichenbehaftet fassen, ist unbekannt (Kameratest unten).

### Rezepte

[fit_recipes.py](fit_recipes.py) `MONO`: `acros`, `acros-ye`, `acros-r`, `acros-g`, `monochrome`.
Ziel = L* der offiziellen ACROS-LUT (GFX ETERNA 55, F-Log2) auf denselben RAWs plus
synthetische Farbfelder (24 Farbtöne × S 100…500 × Y 0,3/0,5/0,7). Filter: idealisierte
Transmission (Ye 1/0,85/0,35, R 1/0,30/0,15, G 0,45/1/0,40) als Kanalmischer mit den
LUT-eigenen Gewichten (ACROS ≈ R 0,20 / G 0,56 / B 0,24) und als L*-Differenz auf ACROS
addiert. Direkt durch die LUT geschickt ging der Filtereffekt an den Kanal-Schultern verloren.
Fujis eigene Filterkurven sind nicht veröffentlicht; „monochrome“ = L* der PROVIA-LUT.
Tonkurve nur an fast grauen Pixeln angepasst (sonst wandert der Filter in die Kurve),
dann 12 × L mit Olympus-Antworten. WB bleibt Kamera-WB (4096).

| Look | ΔL* Median vorher → nachher | Kontrast / Schatten / Lichter |
|---|---|---|
| Acros | 3,5 → 1,7 | 0,48 / 0,18 / −0,41 |
| Acros+Ye | 2,7 → 1,7 | 0,57 / 0,26 / −0,48 |
| Acros+R | 2,3 → 1,8 | 0,59 / 0,28 / −0,50 |
| Acros+G | 3,5 → 1,7 | 0,56 / 0,24 / −0,47 |
| Monochrome | 2,0 → 1,7 | 0,37 / 0,21 / −0,35 |

Vorschau: `generated/recipes/overview-mono.jpg` (Grau-Pfad, Farbpfad mit Rest-Chroma,
Fuji-Ziel, Farbscheibe) und je Look `generated/recipes/<look>.jpg`.
[export_look_header.py](export_look_header.py) hängt die fünf Rezepte als
„Acros“, „AcrosYe“, „AcrosR“, „AcrosG“, „Monochrome“ an (Farbteil byte-gleich wie bisher):

```sh
python -m e120_lab.fit_recipes --looks acros acros-ye acros-r acros-g monochrome
python -m e120_lab.export_look_header --out <fenykl>/sdk/projects/main/look_recipes.h
```

`main_look.c` braucht keine Änderung (Liste kommt aus dem Header).

### Mit Korn

- „Muted look“ = Acros + „Grain“ Weak/Strong (Farbweg): Grainy Film bekommt Rezepttabelle
  und Kurve; das Bild ist bis S ≈ 520 grau, sehr bunte Stellen behalten Farbe.
- Vollständig neutral ginge mit einer **Mono-Variante von Grain** (nicht umgesetzt, `main_grain.c`
  gehört der Grain/Auto-Update-Session): wie Weak/Strong, aber Änderung 1 (Fixed-Chroma-Wörter
  `0x60602554/5C`) **stock lassen** und im Mischer-Stub die Quelle-0-Cb/Cr-Gains auf 0 (stock)
  statt 1024; Deskriptorzeilen (Rezept-L als Filter) und Schlusskurven (Acros-Kurve) bleiben.
  Da der HSL-Schritt vor der festen Chroma läuft, wirkt der L-Filter weiter auf Y.
- Alternative ohne Korn: Bildmodus Monotone hat native Filter (`ucMonoFilter`, Matrizen ab
  `0x605ececa`, [MONO-TONE](MONO-TONE.md)); dessen Tonkurve `0x605d8144` teilen sich aber mehrere Modi.

## B. Vignette (Shading)

### Fundstellen (E120 1.4, statisch)

- **Acht 64-Punkt-Kurven** (u16, 1024 = keine Abdunklung) `0x605D6464 … 0x605D67E4`, Abstand 128 B.
  `0x605D6764` ist byte-gleich mit der PEN-F-Creative-Shading-Kurve `0x605fc340`.
  `0x605D6464` ist flach (keine Vignette), `64E4/6564/65E4` drei Stärken, `6664` startet bei 717.
- Maskengenerator `0x6046E42C(buf, w, h, Kurve, sx, sy)`; Wrapper `0x6046E599` (Kreis über die
  Diagonale), Kurven-Callbacks `0x6046E5D0`/`0x6046E6C4` (→ `66E4`), `0x6046E5E2` (→ `6664`),
  Selektor `0x6046E5F4` (d0 1/2/3 → `64E4/6564/65E4`, sonst flach).
- **ART-Radialmaske** `0x6046E622` (128 × 128, elliptisch nach Bildformat, Konstante 198450):
  Kurve `0x605D6764`, oder `0x605D67E4` wenn Bit (ID−1) in `0x605D6864` (`0x600C`: IDs 3, 4, 14, 15).
  Die ID kommt aus der ART-Funktion `0x6049D227`: Schlüssel `b0<<24|b1<<16|u16` im Bereich
  `0x01010064…0x0103007A`, Hashtabelle **`0x605F925C`** (64 × `{Schlüssel−0x01010063, Ziel}`,
  wie die Grain-Schlüsseltabelle), Ziele sind `mov n,d0`-Stubs. Grainy Film I → ID 6, II → ID 19.
- Masken liegen in einem 4-Slot-Cache (`0xA1C21A2C`, 100 B je Slot, Zähler +96, Zustand +98,
  Suche `0x6049BD8F…`, Freigabe `0x6049C395`: bei Zähler ≤ 1 Slot frei). Eine Kurvenänderung
  wirkt damit vermutlich beim nächsten neu gebauten Slot, nicht auf eine gerade benutzte Maske.
- Die 96×96-Bank `0x6046E0AB` (4 Stärken) baut `0x6049D1A4` über einen gleichartigen Cache.

### Wer fordert die Masken an?

Die Masken holt die Job-Ressourcenanforderung `0x6048A2AD` (über `0x60488171`) je nach Bit im
Bedarfswort des Jobs (Kontext +16): `0x2000` → ART-Radialmaske (Slot `0x6049BD82`, Kontext +13712),
`0x400` → `0x6049BBA7`, Grainy-Schlüssel → Kornquelle `0x6049BAB7` und 96×96-Bank `0x6049BCB1`.
Woher das Bedarfswort pro ART-Filter/ART-Effekt kommt, ist noch nicht verfolgt.

Kamerabefund aus Lauf 4 (gleiches Motiv): Ecken/Mitte der Helligkeit bei Grainy Film I
(PB240020) 1,08, im P-Modus (PB240019) 1,11. **Stock-Grainy-Film hat praktisch keine Vignette**;
die Radialmaske wird dort also vermutlich nicht angefordert. Erwartete Verbraucher: ART Pin Hole
und der ART-Effekt „Pin-Hole“ (kameraseitig zu prüfen).

### Emulator-Nachweis

[vignette_probe.py](vignette_probe.py) führt die Original-Generatoren des exakten 1.4-Main im
MN103-Emulator aus. Modelliert ist nur der Pool-Allokator (`0x600233DF` liefert 8320 B Scratch,
`0x6002341E` kehrt zurück); die Maskenarithmetik bleibt Originalcode. Jede Kurve wird im
Host-Speicher durch `1024 − k·(1024 − v)` ersetzt (nur diese 128 Bytes ändern sich).
Mittelwert jeweils 1031 (Mitte), Werte = Ecke / Kantenmitte:

| Generator | Kurve | k = 0 | k = 0,5 | k = 1 (stock) | k = 2 |
|---|---|---|---|---|---|
| Wrapper `0x6046E599`, 96×96 | `0x605D66E4` | 1031 / 1031 | 539 / 846 | 49 / 663 | 7 / 295 |
| Wrapper, 96×96 | `0x605D64E4` | 1031 / 1031 | 609 / 946 | 188 / 861 | 7 / 692 |
| ART-Radial `0x6046E622`, ID 6 und 19 (Grainy I/II), 128×128 | `0x605D6764` | 1031 / 1031 | – | 8 / 575 | 7 / 122 |
| ART-Radial, ID 3 | `0x605D67E4` | 1031 / 1031 | – | 37 / 575 | 7 / 122 |

Selektor `0x6046E5F4`: d0 0 → flach, 1/2/3 → Ecke 188 / 54 / 7. Die ID-Kurvenwahl bestätigt die
Bittabelle. **Alle Generatoren folgen exakt den Kurvendaten; k = 0 gibt eine flache Maske.**
Die Kurven liegen im selben geladenen Abschnitt `0x603F0000…0x60673000` wie die Muted-Kurve
`0x605DF74E`, die `main_look.c` auf der Kamera nachweislich umschreibt.

```sh
python -m e120_lab.vignette_probe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN --out generated/vignette-probe/report.json
```

### fenykl-Prototyp „Vignette“

fenykl-Branch `vignette` (auf `look-muted` d71b4cf), Modul `sdk/projects/main/main_vignette.c`,
fünf Zeilen in `main.c`. Option „Vignette“ im Reiter Look: **Stock / Off / Soft / Strong / Heavy**
(k = stock / 0 / 0,5 / 1,5 / 2). Geschrieben werden die sieben Kurven `0x605D64E4…0x605D6863`
(896 B) über den ungecachten Alias unter Interruptmaske, nur von geprüftem Stock (FNV-1a
`0x67133D87`) oder vom eigenen letzten Stand; die flache Kurve davor und die Bittabelle danach
bleiben unberührt. Ändert die Firmware eine Kurve, lässt das Modul sie für immer in Ruhe.
Stock stellt die Werte exakt wieder her. Simulator: `tests/sim/main/test_main_vignette.c`
(Stock, alle Stufen, exakte Rückstellung, Nachbarn, fremde Änderung, Prüfsummenfehler,
Optionsdeklaration); `test_sim.py` + `test_plugin_build.py`: 46 bestanden, 2 übersprungen.

Grenzen: global für alle Masken, nicht pro Look (pro Look bräuchte eine Logikänderung in
`main_look.c`; später z. B. ein Vignette-Feld im Rezept). Eine gerade benutzte (gecachte) Maske
ändert sich nicht; die Stufe wirkt ab der nächsten neu gebauten Maske. Welche Bilder die Kurven
benutzen, zeigt erst die Kamera.

### Kameratest Vignette

1. fenykl-Branch `vignette` bauen (vorher `look_recipes.h` erzeugen), `FENYKL.BIN` auf die Karte.
   Im Log muss `vignette: curves 605d64e4: fnv 67133d87, ready 1` stehen.
2. Gleichmäßig helle Fläche (weiße Wand, Laptop mit weißem Bild), Stativ/Tisch, gleiche Belichtung.
3. ART **Pin Hole I**: je ein Foto mit Vignette **Stock**, **Off**, **Heavy**. Zwischen den Stufen
   den ART-Filter einmal wechseln und zurück.
   Erwartet: Off ohne dunkle Ecken, Heavy dunkler als Stock.
4. Dasselbe mit ART **Grainy Film I** und dem ART-Effekt **Pin-Hole** (falls angeboten), sowie mit
   Grainy Film I ohne Effekt (erwartet: kein Unterschied, siehe Lauf 4).
5. P-Modus, Muted, Vignette Heavy: erwartet kein Unterschied (Gegenprobe).
6. Vignette Stock, Kamera aus; `FENYKL.LOG` und `DCIM` sichern. Friert die Kamera ein: Akku raus,
   Option auf Stock oder `FENYKL.BIN` löschen.

Wirkt Off bei Pin Hole nicht, ist entweder eine andere (nicht in diesen acht Kurven liegende)
Maske im Spiel oder die Maske war noch gecacht (dann nach Kamera-Neustart mit voreingestellter
Stufe wiederholen).

## Kameratest (Mono-Rezepte)

1. Header neu erzeugen (oben), fenykl bauen, `FENYKL.BIN` auf die Karte; alte `FENYKL.LOG` sichern.
2. P-Modus, Bildmodus **Muted**, Reiter Look: „Grain“ Off, „Muted look“ = **Acros**;
   danach Bildmodus einmal wechseln und zurück (Konfiguration wird pro HSL-Generation gecacht).
3. Farbkreis/bunte Motive fotografieren: erwartet Grau, nur sehr satte Farben mit Restfarbe.
   **Werden Farben kräftiger statt grau, läuft S = −1000 im ISP über** → sofort melden, Rezepte
   mit S = −420 (reicht bis S ≈ 384) neu erzeugen (`S_MONO`).
4. AcrosR / AcrosYe / AcrosG: roter Gegenstand vor blauem Himmel; Rot heller, Blau dunkler bei R.
5. ART Grainy Film I, „Grain“ Weak + Acros: Korn auf (fast) grauem Bild.
6. Look Stock, Grain Off: alles wieder stock.
