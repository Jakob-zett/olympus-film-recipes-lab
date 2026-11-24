# Schwarzweiß-Looks (Acros) und Vignette auf der E-M10 II

Stand: 24.11.2026. Nur Lab, Desktopbibliothek und statische Firmwareanalyse.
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

### Datenweg für die Stärke

Die Kurven sind Daten in demselben RAM-Bereich wie die Muted-Kurve `0x605DF74E`, die
`main_look.c` auf der Kamera erfolgreich umschreibt. Ein Plugin könnte `0x605D6764` (ART-Radialmaske)
oder `0x605D66E4` mit FNV-Prüfung und Rückstellung genauso überschreiben (z. B. Mischung
`1024 − k·(1024 − v)` für schwächer/stärker oder flach = aus). Grenzen: global für alle ART-Filter
mit dieser Kurve, nicht pro Look; welche ART-Filter (und ob Grainy Film) die Maske tatsächlich
anwenden, ist **nicht belegt**, ebenso keine Emulator-Ausführung der Generatoren.

**Kein fenykl-Prototyp:** Der Datenweg ist plausibel, aber nicht solide genug (keine
Emulator-Evidenz, unbekannter Verbraucher, Cache). Nächste Schritte: (1) `0x6046E599` und
`0x6046E622` im MN103-Emulator mit Stock- und geänderter Kurve ausführen (Maskenpuffer
vergleichen), (2) Verbraucher der Slots `0x6049BC86/BD59/BE45` bis zu den ART-Jobs verfolgen,
(3) erst dann `main_vignette.c` (Kurve per CAS schreiben, FNV, Rückstellung).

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
