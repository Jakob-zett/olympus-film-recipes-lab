# E120: Korngröße über den Resizer des Texturjobs

Stand: 25.11.2026. Originale E120-Firmware 1.4. [Probe](grain_size.py),
[Bericht](evidence/grain-size.json). fenykl-Prototyp: Branch `grain-size-v2` (auf `look-muted` d71b4cf),
Modul `sdk/projects/main/main_grain_size.c` + `main_grain_size_stub.S`.
**Im Emulator und im fenykl-Simulator geprüft, noch nicht auf der Kamera.**

## Kurzfassung

- Die Körnung ist eine gespeicherte 1536×1536-Textur aus weißem Rauschen
  (Autokorrelation bei 1 px: −0,001). Der Texturjob (Kind 3, Stufe `0xf002`,
  `0x0304` → `0x03a2`) kopiert sie im Stock **1:1** in einen Puffer von Formatgröße;
  der Mischer addiert ihn pixelweise. Deshalb ist das Korn auf der Kamera pixelfein
  (Kameralauf 3: Autokorrelation 0,04).
- **Die Firmware hat selbst einen Resizer in diesem Job.** Ist der Quellausschnitt des
  Requests kleiner als das Ziel, programmiert der originale Konfigurationscode den Block
  `0x9e000c98..0x9e000cf0` und vergrößert die Textur. Schritt (Register `0x9e000ca0`/`ca4`)
  = `4096·(ein−1)/(aus−1)`, also 2× → `0x7fe`, 3× → `0x550`. Ziel, Zielzeiger, Cache-Eintrag
  und Mischer bleiben gleich.
- **Ein Datenwort genügt als Zugang:** Eintrag 3 der Request-Kind-Tabelle `0x605D10FC`
  (Wort `0x605D1108`, Stock `0x6046ED33`). Der Dispatcher ruft ihn vor der Konfiguration auf;
  ein Plugin-Stub verkleinert dort nur den Quellausschnitt des Korntextur-Requests und
  springt zum Stock-Eintrag. Kein Firmware-Codebyte ändert sich.
- Es gibt **keine zweite Textur und keinen gespeicherten Größenwert**: E120 und PEN-F 3.1
  enthalten dieselbe Textur (gleicher SHA-256), die übrigen 39 Einträge der Klasse `0x8001`
  sind Masken mit Seitenverhältnis-Header. Das PEN-F-Creative-MONO-Korn ist ein PRNG ohne
  Radiusregler ([GRAIN.md](../docs/color/pen-f/GRAIN.md)).

## Was die Textur auf das Bild abbildet

| Größe | Quelle | Wert (Format 3) |
|---|---|---|
| Geometrie | `0x6049CA81`, Immediates im Code | 1280 / 1536 / 720 (Format 2: 640/896/480, 4: 1920/2176/1080) |
| Quell-Descriptor (Request +20) | Builder `0x6049CE75` | +10 Stride 1536, +12/+14 Breite/Höhe 1536×736, +16/+18 Resizer-Eingang 1536×736, +20/+22 Ursprung 0/0, +24/+26 Hälften 768/368 |
| Ziel-Descriptor (Request +276) | Builder | +10 736, +12/+14 1536×736, +16/+18 Ursprung 0/0 |
| Zeilenaufträge | Builder-Schleife `0x6049d09b` | je ≤1536 Zeilen; bei allen drei Formaten ein Auftrag |
| Spalten > 1536 (Format 4) | CPU-Kopie `0x6048387d` | Kopie der linken Spalten 0..639 |
| Mischer-Offset | Callback `0x6048C091` | Zeiger = Basis + (Joboffset & `0x1FFC0`) |

Die Stufe `0xf002` setzt im ganzen Main nur `0x6049D012` (Texturbuilder); ein Filter auf
diese Stufe trifft also nur den Korntexturjob. Der Cache-Schlüssel (`GRAIN-CACHE.md`) bestimmt
die Geometrie, nicht den Maßstab.

## Emulatorbelege ([grain_size.py](grain_size.py))

Kette: Builder → Kontextbindung → Kind-Dispatch → Konfiguration → Registerschreiber, Halt vor
der Jobregistrierung `0x6047A678` (Grenze von [grain_upload.py](grain_upload.py)).

**Welches Feld schaltet den Resizer ein** (Format 3, Host-Änderung am Request):

| Änderung | Resizer | Schritt H/V | Eingang `0x9e009c94` |
|---|---|---|---|
| nur +12/+14 = 768×368 | aus | – | 768×368 (nur Ausschnitt) |
| nur +16/+18 = 768×368 | **an** | `0x7fe`/`0x7fd` | 1536×736 |
| beide | **an** | `0x7fe`/`0x7fd` | 768×368 |
| Ziel verdoppelt | an | `0x7ff`/`0x7fe` | 1536×736 |

**Der fenykl-Stub in der Kette** (Stub aus der fenykl-Quelle mit den Lab-Binutils
assembliert, Tabellenwort umgebogen):

| Format | Stufe | Ziel | Quelle | Schritt H/V |
|---|---|---|---|---|
| 2 | x1.5 / x2 / x3 | 896×480 | 597×320 / 448×240 / 298×159 | `0xaa7`/`0xaa7`, `0x7fd`/`0x7fb`, `0x54f`/`0x547` |
| 3 | x1.5 / x2 / x3 | 1536×736 | 1024×490 / 768×368 / 511×245 | `0xaa9`/`0xaa5`, `0x7fe`/`0x7fd`, `0x550`/`0x54f` |
| 4 | x1.5 / x2 / x3 | 1536×1088 | 1024×725 / 768×544 / 511×362 | `0xaa9`/`0xaa8`, `0x7fe`/`0x7fe`, `0x550`/`0x550` |

In allen 12 Fällen: genau ein Stub-Treffer auf Kern 0; außer Bytes 0..7 (nativer
Eigentümerverweis, auch stock) ändern sich nur die Quellfelder +12..+26; die Register sind
**identisch** mit derselben Änderung per Host; Zielgröße und Zielzeiger wie stock. Bei x1
(Faktor 4096) ist alles byte-gleich mit stock. Zehn Direktfälle prüfen den Filter (andere
Stufe, anderes Quell-/Zielformat, schon skaliert, Faktor außerhalb 1024..4095: unverändert)
und dass `a0`, `d2`, `d3`, `a2`, `a3`, `sp`, `mdr` den Stock-Eintrag unverändert erreichen.

## Rangliste der Kandidaten

1. **Resizer im Texturjob über Tabellenwort `0x605D1108` + Stub** — fest belegt bis zur
   Registerprogrammierung, rein datengesteuert, mit Off vollständig rückgängig.
   Umgesetzt als fenykl-Option „Grain size“.
2. **Textur selbst ersetzen** (z. B. vorbereiteten Puffer im Cache-Eintrag `0xa1c21674`+8
   mit grobem Rauschen überschreiben) — braucht das unbekannte Pixelformat `0x03a2` und
   Timing gegen den Cache; nicht verfolgt.
3. **Geometrie-Immediates** (`0x6049CA81`) — ändern Puffergröße und Cache, nicht den Maßstab;
   außerdem Codebytes. Verworfen.
4. **Cache-Schlüssel / Formatbyte** — wählt nur die Formatgeometrie. Verworfen.
5. **Grainy Film I/II** — unterscheiden sich nur in der Schluss-Tonkurve
   ([GRAIN-VARIANTS](GRAIN-VARIANTS.md)). Kein Größenregler.

## Erwartung und offene Punkte

- Interpolation des Resizers ist unbekannt. Gerechnet auf der Stocktextur: 2× ergibt
  Autokorrelation bei 1 px 0,50 (nächster Nachbar) bzw. 0,72 (bilinear), 3× 0,67/0,86,
  1,5× 0,33/0,56. Bilinear senkt die Kornamplitude auf etwa 0,67 (Stärke wirkt schwächer).
  Die Stärke ist davon getrennt: Mischerwort +112 skaliert die Amplitude etwa linear
  ([CAMERA-RUN-4](CAMERA-RUN-4.md)); ein Verlust durch die Interpolation lässt sich mit der
  nächsthöheren „Grain“-Stufe ausgleichen. Größe (Resizer im Texturjob) und Stärke (+112 im
  Mischer) liegen in verschiedenen Jobs und berühren keine gemeinsamen Wörter.
- Ob die Hardware Vergrößerung in diesem Job zulässt, zeigt erst die Kamera.
- Format der Standbilder ist nicht nachgespielt; der Stub arbeitet formatunabhängig.
- Die vorbereitete Textur wird gecacht: Nach einer Änderung den ART-Filter wechseln.
- Live View nutzt denselben Job; ein gröberes Korn sollte schon im Sucher sichtbar sein.

## Kameratest (Benutzer)

Kein Flashen; nur `FENYKL.BIN` tauschen. fenykl-Branch `grain-size-v2` bauen.

1. `FENYKL.BIN` auf die Karte, alte `FENYKL.LOG` sichern.
2. Reiter **Look**: „Grain diag“ = Off, „Grain“ = Off (oder Weak), „Grain size“ = **Off**.
3. Modusrad **ART**, **Grainy Film I**, RAW+JPEG, ruhiges Motiv mit glatter Fläche (Wand), Stativ/Tisch.
4. Je Stufe: „Grain size“ einstellen, ART-Filter einmal weg und zurück auf Grainy Film I,
   Live-View-Korn ansehen, ein Foto:
   1. Off (Referenz), 2. x1.5, 3. x2, 4. x3, 5. wieder Off.
5. Kamera aus, `FENYKL.LOG` und Fotos nach `generated/camera-runs/run7-grain-size/` kopieren.

Im Log: `grain size: firmware checks ok`, dann pro neu vorbereiteter Textur
`textures scaled: cpu0 …`/`cpu2 …` und `last destination W x H`. Bleibt der Zähler bei 0, wurde
die Textur nicht neu vorbereitet (Cache) – dann Kamera aus/an und wiederholen. Auswertung:
Autokorrelation der Hochpass-Struktur bei 1 px auf der Wandfläche (stock 0,04).
Hängt die Kamera oder ist das Bild gestört: Akku raus, „Grain size“ = Off oder `FENYKL.BIN` löschen.

## Reproduktion

```sh
python3 -m e120_lab.grain_size \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --stub <fenykl>/sdk/projects/main/main_grain_size_stub.S \
  --build-dir generated/grain-size-build-new \
  --out generated/grain-size-new.json
```

Kein Kamerazugriff, kein Firmwareexport, keine Pixelverarbeitung.
