# E120: tonwertabhängige Tönung (Split Toning) für die Fuji-Looks

Stand: 25.11.2026. Exaktes E-M10-II-1.4-Main (sha 309682c0…). Firmware-Probe
[tone_tint.py](tone_tint.py) mit [Bericht](evidence/tone-tint.json), Offline-Modell
[tone_tint_model.py](tone_tint_model.py), Ergebnisse unter `generated/tone-tint/` (Git-ignoriert).
fenykl-Prototyp: Branch `tint` (`look-muted` d71b4cf eingemergt), Modul `main_tint.c` + `main_tint_stub.S`.
**Im Emulator und Simulator geprüft, noch nicht auf der Kamera.**

## Kurzfassung

- Die E120 hat eine **echte Kanal-Tonkurvenstufe**: die RGB-Gamma-Stufe. Der Selektor
  `0x604B8098` liefert drei 256×u16-Kurven, der Builder packt sie als `R | G << 10 | B << 20` in
  eine LUT. Cross Process I/II und Vintage I/II/III nutzen drei verschiedene Kurven. Bildmodi
  (also auch Muted) und Grainy Film bekommen eine gemeinsame Kurve.
- **Per Daten erreichbar ist sie nur für ART-Schlüssel**, über die Schlüsseltabelle
  `0x60601C44`. Grainy Film I/II haben dort keinen Eintrag; zwei freie Zeilen genügen. Damit
  bekommt der Grainy-Film-Farbträger der Option „Grain“ eigene R/G/B-Kurven. Muted im P/A/S/M-Modus
  erreicht die Tabelle nie (Bereichsprüfung davor). Dafür bräuchte es einen Code-Patch.
- **Modell Classic Neg.:** Die RGB-Kurven senken ΔE2000 von 2,83 / 4,99 (Median / p90) auf
  1,90 / 3,96 (nur aufgesetzt, Rezept unverändert) bzw. 1,46 / 3,38 (alles neu angepasst). Die
  Grauachse folgt dann Classic Negs eigener Tönung (grünlich-kühle Schatten, rötlich-warme Lichter):
  Fehler 3,33 → 2,15 / 2,05. Ein konstanter Cb/Cr-Versatz bringt auf der Grauachse nichts (3,41).
- **Prototyp:** fenykl-Option „Tint“ (Off / Look / Test, Reiter Look). Sie wirkt nur, wenn Grain nicht Off ist (Weak, Strong, Heavy),
  auf Grainy-Film-Fotos. Keine Code-Bytes, zwei Tabellenzeilen, ein Stub.

## Rangliste der Kandidaten

| Rang | Stufe | Hängt von Y ab? | Plugin-Zugang | Befund |
|---|---|---|---|---|
| 1 | **RGB-Gamma** `0x604B8098` → LUT +1060/+2084 | ja, pro Kanal beliebig | ART-Schlüsseltabelle `0x60601C44` (Daten + Stub); Muted nur per Code | gewählt, siehe unten |
| 2 | Konstanter Cb/Cr-Versatz: Mischer-Ausgangsoffsets +140 (0/128/128, nur Grainy-Kette) | nein | Mischer-Stub von `main_grain.c` (andere Session) | Bild-ΔE CN 2,83 → 2,04, Grauachse unverändert: korrigiert einen Farbstich, keine Tönung |
| 3 | Monotone-Tonung (`ucMonoColor`, Bytes 601/602 = Cb/Cr des Fixed-Chroma-Worts `0x20C+76`) | nein | Fixed-Chroma-Wort, ersetzt Cb/Cr | macht das Bild einfarbig, für Farb-Looks unbrauchbar |
| 4 | Y-Tonkurve (Picker `0x604B9D29`, Muted `0x605DF74E`) | nur Helligkeit | schon genutzt (`main_look.c`) | ein Kanal, keine Farbe |
| 5 | 12-Sektor-HSL, Six-Axis | nach Farbton, kaum nach Y | schon genutzt | Graue haben keinen Farbton: keine Tönung neutraler Flächen |
| – | Gentle Sepia, Dramatic Tone, Pale & Light, Pop Art | – | – | in der RGB-Tabelle nur eine gemeinsame Kurve (Daydream, Light Tone, Pop Art II) oder gar kein Eintrag (Gentle Sepia, Dramatic Tone): ihre Farbe kommt aus anderen Stufen |

Kandidaten aus dem Auftrag, die hier aufgehen: Die „Kurven nahe `0x605D…–0x605E…`“ sind genau
die RGB-Gamma-Kurven (`0x605D8344…0x605DD944`, je 512 Byte) und die Y-Tonkurven (`0x605DF74E`,
`0x605E1F4E` …). Die PEN-F-Stufe „RGB gamma“ (`604f6083`,
[CREATIVE_PROCESSING_JOBS](../docs/color/pen-f/CREATIVE_PROCESSING_JOBS.md)) ist das Gegenstück.

## Die RGB-Gamma-Stufe

### Selektor `0x604B8098`

Aufgerufen vom Farb-Builder bei `0x604B85C9` (`call …,[d2,d3,a2,a3],28`, a0 = Request, a1/d0/d1
= Zeiger auf die drei Ausgaben) und vom Preset-Erzeuger `0x604AA237` (der nimmt nur die
mittlere). Reihenfolge der Prüfungen:

1. Request +1078 = 257 → eine Kurve `0x60600BA0`-Gruppe, Rückgabe 0.
2. Eigener Parameterblock (Request +960, [PRESET-TRANSPORT](PRESET-TRANSPORT.md)) → Block +0 für
   alle drei.
3. Schlüssel aus Request +8…+11 im Bereich `0x01010066…0x02000096` (nur ART) → Tabelle
   `0x60601C44`: 16 Zeilen `{Schlüssel − 0x01010065, Ziel}`, offene Adressierung ab
   `(Schlüssel − 0x01010065) & 15`, Ende bei Schlüssel 0, Sprung per `jmp (a1)`.
4. Sonst Standard `0x604B8320`: Request +1071 = 2 → `0x605DEF4E`; sonst Gruppe `0x60600940`
   (wenn `0x604BDD81`: Request +1060 = 2) bzw. `0x60600920`.

Eine Gruppe hat 8 Kurvenzeiger. `0x604B8049` wählt nach Modus (Request +14) und Farbraumflag
(`0x604BDD42`). Die Standardgruppen zeigen auf sechs Kurven: `0x605D8344/8544/DD744` und
`0x605D8744/8944/DD944`.

### Packen in die Hardware-LUT

`0x604B843D` schreibt 256 Wörter `c0 & 1023 | (c1 & 1023) << 10 | (c2 & 1023) << 20` nach
Konfiguration +1060 bzw. +2084 (Farbblock ab `0x20C`). Bei drei gleichen Zeigern schreibt
dieselbe Routine die eine Kurve in alle drei Felder. Die Zeiger stehen danach bei +4644. Der
Builder vergleicht sie mit dem letzten Stand und lädt nur bei Änderung neu. Ein neues Plugin-Paar
braucht also neue Zeiger (siehe Doppelpuffer).

Die Eingangsachse ist linear (die Standardkurve steigt in den Schatten steil: 0 → 281 bei
Index 16), die Ausgabe 10 Bit. Es ist also die Gamma-Kodierung vor der YCbCr-Wandlung, Y-Kurve und
HSL folgen danach.

### Die Schlüsseltabelle, dekodiert

ART-Namen aus der Firmware-Diagnose `0x60517CA0` (ART-Nummer = Schlüssel & 0xFF):

| Zeile | Schlüssel | ART | Kurven |
|---|---|---|---|
| 1 | `0x01010066` | Daydream (Pale & Light) I | eine |
| 2, 14 | `0x02000096`, `0x02000093` | (kein ART-Name) | eine |
| 3 | `0x01010067` | Light Tone | eine |
| 4, 5, 8 | `0x010x0079` | Vintage I, II, III | **drei** |
| 6, 7 | `0x010x006B` | Cross Process I, II | **drei** |
| 15 | `0x01020064` | Pop Art II | eine |
| 0, 9–13 | – | leer → Standard | – |

Grainy Film (`0x68`) fehlt und bekommt den Standard. Beispiele (R/G/B bei Index 16 / 64 / 255):
Cross Process II 169/49/82, 813/580/650, 1023 (rot-magenta); Vintage I hebt B in den Schatten
(438) und senkt es im Weiß (954). Die Zuordnung c0 = R ist aus diesen Kurven geschlossen und
noch nicht gemessen. Die Test-Stufe des Prototyps zeigt sie auf der Kamera.

Andere Verweise auf `0x60601C44`: nur `0x604B8145` (Tabellenbasis) und `0x604B7B7D`. Letzteres
ist die Endmarke der 128-zeiligen Tabelle `0x60601844` im Six-Axis-Builder, die diese Tabelle
nicht liest.

### Was die Grainy-Film-Kette davon nutzt (Emulator)

Native Konfigurationsläufe (Mischer-Builder + Dispatcher, wie [GRAIN-PLUGIN](GRAIN-PLUGIN.md)):
Nur die Kind-0-Entwicklungsstufen (`0x100`/`0x200`, Stufe `0x100` und 0) rufen den Selektor auf,
einmal pro Lauf. Kind-3-Stufen (`0x302`, `0x304`, `0x3A4`, `0x400`) haben keine RGB-Stufe. Die
Kurve wirkt also genau einmal pro Foto. Stock-Grainy schreibt `0x605D8344` dreimal in LUT +2084.

## Plugin-Zugang: zwei Zeilen und ein Stub

Grainy Film I (gespeichert 3) und II (`0x10003`) haben beide Heimatzeile 3. Die Zeilen 3–8 sind
belegt, die erste freie ist 9, danach 10. Der Prototyp setzt:

| Zeile | Adresse | Stock | Mit Option |
|---|---|---|---|
| 9 | `0x60601C8C` | `{0, 0x604B8320}` | `{3, Stub}` |
| 10 | `0x60601C94` | `{0, 0x604B8320}` | `{0x10003, Stub}` |

Alle anderen Schlüssel finden dasselbe wie vorher. Fehlende ART-Schlüssel (Gentle Sepia usw.)
laufen bis zur leeren Zeile 11 und landen im Standard.

Der Stub (`main_tint_stub.S`) macht dasselbe wie der Stock-Fall Cross Process I `0x604B818E`,
nur mit Plugin-Gruppen: je Kanal `0x604BDD42`, Request +14, `0x604B8049`; Ausgaben nach
(4,sp) / (d3) / (8,sp), Rückgabe 1 wie der Standard (damit wirkt der Kamera-Kontrast weiter);
`ret [d2,d3,a2,a3],28` des Selektors. Er wählt wie der Standard zwischen den Sätzen 920/940
(`0x604BDD81`). Bei Request +1071 = 2 oder ohne veröffentlichte Gruppen springt er in den Standard
`0x604B8320`. Jede Plugin-Kurve ist die Stock-Kurve mit Tönung:
`aus = ein + d(ein)`, d stückweise linear über 9 Stützstellen auf 0…1023, laufendes Maximum
(monoton). Dieselbe Ganzzahlrechnung wie im Labor.

## Emulator-Gegenprobe

[tone_tint.py](tone_tint.py) baut den Stub aus der fenykl-Quelle mit den Labor-Binutils an
`0x1B000000`, legt die Plugin-Daten (Gruppen, 18 Kurven) bei `0x1B100000` ab und ändert im exakten
Main nur die 16 Bytes der zwei Zeilen.

- **336 direkte Selektoraufrufe:** alle Tabellenschlüssel, Grainy I/II, sechs fehlende
  ART-Schlüssel, Bildmodi 2/3/5, je Farbraum, Tonbyte +1060 (0/2), +1071 (0/2) und zwei Modi.
  Grainy liefert genau die erwarteten Plugin-Zeiger mit Rückgabe 1 und einem gezählten Aufruf
  auf Kern 0. Bei +1071 = 2 und ohne Gruppen liefert es Stock. Alle anderen Schlüssel liefern
  Stock, ohne dass der Stub läuft.
- **64 verbundene Konfigurationsläufe** (Grainy I/II, 8 Stufen/Formate, 2 Farbräume,
  Test-Kurve und Classic-Neg.-Kurve): In Kind-0-Stufen enthält die gepackte LUT +2084 kanalweise
  exakt die Plugin-Kurven. Geändert sind nur diese LUT und die drei Zeiger bei +4644. Kind-3-Stufen
  bleiben bytegleich.
- **7 Gegenproben** (Muted, Natural, Cross Process, Vintage, Gentle Sepia, Daydream, Monotone
  Kind 3): Konfiguration bytegleich, Stub nie aufgerufen.

## Offline-Modell

Gleiche Zielbilder wie [RECIPES](RECIPES.md): offizielle GFX-ETERNA-55-F-Log2-LUTs auf den zwei
E120-RAWs, Ausgang die OM-Workspace-Renderings, Farbkorrektur mit Olympus' ColorCorrect-Antworten.
Kette wie in der Kamera: WB (linear) → RGB-Kurven → Y-Tonkurve → 12-Farben-HSL.

- *heute*: `fit_recipes.py` (WB, Tonkurve, HSL).
- *+CbCr*: zusätzlich ein konstanter Cb/Cr-Versatz nach der Tonkurve (Rang 2/3).
- *+RGB neu*: drei Kanalkurven (8 freie Stützstellen je Kanal, Weiß fest), alles gemeinsam angepasst.
- *+RGB Prototyp*: das ausgelieferte Rezept unverändert, nur die drei Kurven darauf gesetzt.
  Das liefert das Plugin heute.

Grauachse: Für neutrale Grautöne vergleicht das Modell sein a*/b* mit dem a*/b* des Fuji-Looks
bei gleichem L* (RMS über L* 10…92).

### Classic Negative

| | ΔE2000 Median / p90 | Grauachse a*b*-RMS |
|---|---|---|
| heute | 2,83 / 4,99 | 3,33 |
| +CbCr konstant | 2,04 / 4,94 | 3,41 |
| +RGB neu angepasst | **1,46 / 3,38** | **2,05** |
| +RGB Prototyp | 1,90 / 3,96 | 2,15 |

Classic Negs Grautöne (a*, b*): L* 15: −2,8 / 1,2; L* 35: −2,3 / −0,2; L* 65: +2,5 / +2,2;
L* 80: +3,8 / +2,8. Also kühl-grünliche Schatten und warm-rötliche Lichter, Spanne 6,7 in a*.
Heute bleibt das Modell bei etwa −1 / +1 auf der ganzen Achse. Mit RGB-Kurven, neu angepasst:
−2,3 / 2,1 → −2,9 / 1,0 → +0,8 / 3,2 → +3,3 / 3,3. Der Prototyp folgt schwächer: −1,0 / 1,1 → +0,9 / 2,5.

Der konstante Versatz verbessert das Bild-ΔE von CN stark, die Grauachse aber nicht. Er gleicht
einen Farbstich des Rezepts aus und tönt nicht. Das wäre billig über die Mischer-Offsets
(Rang 2) zu haben; der Mischer-Stub gehört aber zu `main_grain.c`.

### Alle Looks (ΔE2000 Median / p90; Grauachse heute → Prototyp)

| Look | heute | +CbCr | +RGB neu | +RGB Prototyp | Grau |
|---|---|---|---|---|---|
| Classic Chrome | 1,89 / 3,53 | 1,89 / 3,55 | 1,84 / 3,56 | 1,60 / 3,45 | 0,64 → 1,10 |
| Classic Neg. | 2,83 / 4,99 | 2,04 / 4,94 | 1,46 / 3,38 | 1,90 / 3,96 | 3,33 → 2,15 |
| Provia | 1,94 / 3,80 | 1,86 / 3,82 | 1,66 / 3,50 | 1,62 / 3,51 | 0,89 → 0,88 |
| Astia | 1,91 / 3,94 | 1,87 / 3,93 | 1,72 / 3,70 | 1,61 / 3,61 | 0,95 → 1,00 |
| Velvia | 1,92 / 4,47 | 1,99 / 4,46 | 1,85 / 4,22 | 1,68 / 3,99 | 3,14 → 1,29 |
| Pro Neg. Std | 1,60 / 3,42 | 1,52 / 3,41 | 1,42 / 3,04 | 1,35 / 3,07 | 0,81 → 0,89 |
| Eterna | 1,94 / 3,65 | 1,94 / 3,50 | 1,53 / 3,02 | 1,53 / 3,09 | 0,57 → 0,94 |
| Reala Ace | 2,22 / 4,10 | 2,21 / 4,17 | 1,77 / 3,76 | 1,81 / 3,77 | 0,91 → 1,50 |
| Eterna BB | 1,62 / 3,06 | 1,54 / 2,90 | 1,23 / 2,74 | 1,16 / 2,78 | 0,32 → 0,44 |

Bedeutung:

1. Classic Neg. und Velvia sind die Looks mit echter Grauachsen-Tönung (Fehler heute > 3). Bei
   beiden holen die RGB-Kurven sie zum großen Teil ein. Das bestätigt [LOOK-TEST](LOOK-TEST.md)
   (idealisiert hsl+split 1,5 / 4,6) mit der echten E120-Stufe.
2. Bei den anderen Looks verbessern die Kurven vor allem die Farben (0,1…0,4 ΔE). Die Grauachse
   wird dabei leicht unruhiger (Classic Chrome, Eterna, Reala Ace, bis +0,6). Die Kurven des
   Prototyps sind klein: höchstens ±50/1023, bei Classic Neg. ±36.
3. Der volle Gewinn (CN 1,46) braucht ein gemeinsam neu angepasstes Rezept. Das würde aber auch
   Muted im P-Modus ändern, das keine RGB-Kurven bekommen kann. Deshalb liefert der Prototyp die
   aufgesetzte Variante. Dass sie bei manchen Looks besser abschneidet als „neu“, liegt an der
   stufenweisen Anpassung (lokale Minima), nicht an der Stufe.

Grenzen: Desktopmodell auf zwei Motiven, OM-Workspace-Rendering statt Kamera-Gamma, Y-Tonkurve
als Kanalkurve genähert, Kontrast 0. ΔE misst Abstand, nicht Geschmack.

## Prototyp in fenykl

Branch `tint` (`look-muted` d71b4cf eingemergt): `main_tint.c/.h`, `main_tint_stub.S`, fünf Zeilen in `main.c`,
Simulator-Test `tests/sim/main/test_main_tint.c` + `tint_fw.S`, Eintrag in `tests/test_sim.py`.
Die Kurven kommen aus `look_tint.h`, Git-ignoriert wie `look_recipes.h`:

```sh
python3 -m e120_lab.tone_tint_model --out generated/tone-tint --header <fenykl>/sdk/projects/main/look_tint.h
```

- Option **„Tint“** im Reiter Look: *Off*; *Look* (die Kurve zum gewählten „Muted look“; Stock
  und Test haben keine); *Test* (Schatten R −70 / B +70, Lichter R +70 / B −70, Schwarz und Weiß
  unverändert).
- Aktiv nur, wenn Grain nicht Off ist (Weak, Strong, Heavy), also auf dem Farbträger Grainy Film, dessen Farben und Tonkurve
  schon das Muted-Rezept sind.
- Beim Start prüft das Modul die exakte Firmware (FNV-1a der Tabelle `0x260B6BC3`, des Selektors
  samt Hilfsfunktionen `0x5C947EFA`, der sechs Gamma-Kurven `0x0579FCED`, die 16 Gruppenwörter,
  die zwei leeren Zeilen). Schlägt eine Prüfung fehl, bleibt die Option wirkungslos.
- Zeilen nur aus dem exakten Stock-Zustand: Ziel zuerst, dann Schlüssel; Rückbau umgekehrt.
  Fremde Werte bleiben unberührt.
- Zwei Puffer (je 6 × 3 Kurven + Gruppen, zusammen 18 KB, unkached) wechseln sich ab. Ein neuer
  Look hat dadurch neue Zeiger, der Builder lädt neu. Ein freigegebener Puffer wird erst nach 2 s
  Ruhe neu beschrieben.

Tests: `uv run pytest -q tests/test_sim.py tests/test_plugin_build.py` → 46 bestanden,
2 übersprungen (brauchen das Stock-Image). Gebautes Plugin: Loader akzeptiert es, die Stub-Aufrufe
gehen PC-relativ auf `0x604BDD81`, `0x604BDD42`, `0x604B8049`.

## Kameratest

Kein Flashen. Nur `FENYKL.BIN` (Branch `tint`) auf die Karte, alte `FENYKL.LOG` sichern.

1. Reiter Look: „Grain diag“ = Off, „Muted look“ = ClassicNeg, „Grain“ = Weak, „Tint“ = Off.
2. ART, Grainy Film I, RAW+JPEG, ruhiges Motiv mit Grauverlauf und Farben (Graukarte, weiße Wand
   mit Schatten, Farbkreis), Stativ. Nach jeder Änderung den ART-Filter einmal wechseln und zurück.
3. Fotos:
   1. Tint **Off** → Referenz (Farbe, Muted-Rezept, Korn).
   2. Tint **Test** → erwartet: deutlich bläuliche Schatten, orange Lichter, Weiß weiß.
      **Sind die Lichter blau und die Schatten orange, ist die Kanalreihenfolge vertauscht
      (c0 = B).** Dann in `main_tint.c` die Kanäle 0 und 2 tauschen.
   3. Tint **Look** → Classic Neg. mit Tönung: leicht grünlich-kühle Schatten, warme Lichter.
   4. Grain **Off** (Tint Look bleibt) → Stock-Schwarzweiß, keine Änderung.
   5. Grainy Film **II**, Grain Weak, Tint Test → wie 3.2.
   6. P-Modus, Muted → unverändert gegenüber 3.1 ohne Korn (Tint wirkt hier nicht).
4. `FENYKL.LOG` und Fotos nach `generated/camera-runs/run6-tint/`.

Im Log: `tint: firmware checks ok, 9 looks`, beim Einschalten `key 00000003 -> tint stub`, pro
Grainy-Foto steigt `rgb calls: cpu0` um mindestens 1 (Live-Bild evtl. auf CPU2). Bei Einfrieren:
Akku raus, „Tint“ Off oder `FENYKL.BIN` löschen.

## Offen

- Kanalreihenfolge und die Stärke auf der Kamera (Test-Foto).
- Muted im P-Modus: nur über einen Code-Eingriff, z. B. einen Sprung im Standardpfad
  `0x604B8320` auf einen Stub, der für Muted (Request-Schlüssel 3) drei Kurven liefert, sonst
  Stock. Fünf Code-Bytes. Das widerspricht der Vorgabe „Daten statt Code“; nicht umgesetzt.
- Konstanter Cb/Cr-Versatz über die Mischer-Offsets +140 im Grainy-Stub (`main_grain.c`): laut
  Modell für CN deutlich (Bild 2,83 → 2,04), aber keine Tönung.
- Kontrast-/Gradationsregler der Kamera: Der Builder wendet sie auf die drei Kurven an
  (Rückgabe 1); im Emulator nur bei Kontrast 0 geprüft.

## Reproduktion

```sh
python3 -m e120_lab.tone_tint --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --stub <fenykl>/sdk/projects/main/main_tint_stub.S --build-dir generated/tone-tint/stub-build-new \
  --look generated/tone-tint/classic-neg.json --out generated/tone-tint/report-new.json
python3 -m e120_lab.tone_tint_model --out generated/tone-tint          # alle Looks, ~1 h
```

Kein Kamerazugriff, kein Flashen, keine Firmwaredatei erzeugt.
