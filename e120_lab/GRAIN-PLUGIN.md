# Farbkörnung als fenykl-Option „Grain“

Stand: 24.11.2026. fenykl-Branch `grain` (auf `look-muted`), Modul
`sdk/projects/main/main_grain.c` + `main_grain_stub.S`. Emulator-Gegenprobe
[grain_plugin.py](grain_plugin.py), [Bericht](evidence/grain-plugin.json).
**Im Simulator und im Emulator geprüft, noch nicht auf der Kamera.**

## Kurzfassung

Die Option „Grain“ (Off / Weak / Strong, Reiter Look) macht aus dem ART-Filter
**Grainy Film I/II** einen Farbfilm: Das Foto behält seine Farben, bekommt die
Farben und die Tonkurve des „Muted look“-Rezepts und ein schwächeres Korn.
Off stellt alles zurück. Es wird kein Firmware-Codebyte geändert; nur drei
Sprungtabellen-Einträge, zwei freie Zeilen einer Schlüsseltabelle und zwei
Tonkurven-Tabellen (Daten) werden während „Weak/Strong“ umgestellt.

## Korrektur zum zweiten Kameralauf

[CAMERA-RUN-2](CAMERA-RUN-2.md) hält fest, dass der Mischer-Selektor-1-Eintrag
bei den Grainy-Film-Fotos nicht aufgerufen wurde und die Farbkette auf CPU2
läuft. Das Log (`generated/camera-runs/run4-recipes-diag/FENYKL.LOG`) zeigt nach
den zusammengefassten Zeilen mehr:

| Log-Zeit | Ereignis | Fixed-Chroma-Aufrufe | Mischer-Selektor 1 |
|---|---|---|---|
| 254–293 s | Grainy Film gewählt, Live-Bild, kein Foto | CPU2 1 → 8 | 0 |
| 294,5 s | Rec-View-Bild (Panel 33) erscheint | CPU0 2 | 0 |
| 295,7 s | | CPU0 5 | **CPU0 1** |
| 300,5 s | zweites Rec-View-Bild | CPU0 7 | 1 |
| 301,7 s | | CPU0 10 | **CPU0 2** |

Die beiden Rec-View-Zeitpunkte liegen 6,06 s auseinander, die EXIF-Zeiten der
Grainy-Film-Fotos PB240020/21 (ArtFilter 6) 6 s (19:46:49, 19:46:55). Pro
Standbild liefen also **5 Fixed-Chroma-Aufrufe und 1 Mischer-Aufruf auf CPU0**.
Die CPU2-Aufrufe gehören zum Live-Bild, das den Mischer nicht über Selektor 1
aufruft. Damit ist der im Emulator untersuchte Weg (`0x604ACC37` → Selektor
`0x604BD9E9` → Zeile `0x605F9D24`) der Weg echter Standbilder, und er läuft auf
dem Kern, auf dem auch fenykl läuft. Die Fotos sind wie erwartet Schwarzweiß
(Cb/Cr-Streuung 0,0).

## Entscheidung: Grainy Film als Träger

Zwei Wege waren möglich:

1. **Korn auf Muted-Aufnahmen.** Das Korn entsteht nur in der Drei-Job-Kette
   von Grainy Film (Texturvorbereitung, Zwischenbild, Mischer). Ob eine Aufnahme
   diese Kette bekommt, entscheidet der Klassifikator `0x6048699f` im Code
   ([CAPTURE-ORDER](CAPTURE-ORDER.md)). Die Mischerauswahl (`0x604BD9E9`) und die
   Kurvenauswahl (`0x604b9d29`) vergleichen außerdem fest mit den Grainy-Film-
   Schlüsseln `0x01010068`/`0x01020068`. Muted dorthin zu leiten bräuchte
   Code-Patches an mehreren Stellen, auf dem Bildweg ohne Rückfallebene.
2. **Grainy Film als Träger in Farbe.** Alle Grainy-spezifischen Stellen, die
   Farbe und Ton bestimmen, sind über Daten erreichbar (siehe unten). Das Korn
   selbst bleibt der unveränderte Originalweg.

Gewählt: **Weg 2.** Er braucht keine Codeänderung, nutzt die vorhandene
Korntextur und ist mit „Off“ vollständig rückgängig. Nachteil: Körnung gibt es
nur im ART-Modus Grainy Film, nicht im P/A/S/M-Bildmodus Muted.

## Die vier Änderungen (nur solange Weak/Strong)

| # | Stelle | Stock | Mit Option | Wirkung |
|---|---|---|---|---|
| 1 | Fixed-Chroma-Selektor `0x60602554`, `0x6060255C` | `0x604BA53D` | Chroma-Stub → `0x604BA604` | keine neutrale Chroma `0x00808001` bei +76 |
| 2 | Mischer-Selektor-1 `0x605F9D28` | `0x604ACC95` | Mischer-Stub | Bild-Cb/Cr-Gains 1024 (stock 0), Korn-Y-Gain 256/512 (stock 1024) |
| 3 | Deskriptor-Schlüsseltabelle, freie Zeilen `0x60602014`, `0x6060204C` | `{0, 0x604B9186}` | `{0x01010068 bzw. 0x01020068, 0x604B915A}` | Grainy Film I/II erhalten den Muted-Deskriptor (`0x60600CF8`/`0x60600D2C`) und damit die Rezepttabelle von „Muted look“ |
| 4 | Grainy-Schlusskurven `0x605E1F4E`, `0x605E2F4E` (je 256 × u16) | harte Grainy-Kurve | Inhalt der Muted-Kurve `0x605DF74E` | Rezept-Tonkurve statt Grainy-Kontrast |

Zu 1: `0x604BA604` ist die eigene „kein Eintrag“-Rückkehr des Selektors
(`mov 0,a0; retf [d2,d3,a2],16`), wie für jeden Modus ohne feste Chroma. Der
Stub zählt nur und springt über `a1` dorthin.

Zu 2: Der Stub wiederholt den Stock-Eintrag `0x604ACC95` (Block = Kontext +8
+ 6056, Helfer `0x604AC945`, gemeinsamer Schluss `0x604AD1AD`) und ändert drei
Wörter: +68 = `0x04000400`, +72 = 1024, +112 = Gain. Er endet mit dem
`ret [d2,d3,a2,a3],20` des Builders, `d0 = d1 = 0` wie stock. Nur MDR (Rücksprung
des Helferaufrufs) unterscheidet sich. Der Helferaufruf ist ein zur Linkzeit
aufgelöster PC-relativer `call` auf ein absolutes Symbol (im gebauten Plugin
geprüft: `call 604ac945`).

Zu 3: Die Tabelle `0x60601EC4` (64 Zeilen `{Schlüssel, Ziel}`, offene
Adressierung ab `Schlüssel & 63`, Ende bei Schlüssel 0) enthält keinen
Grainy-Film-Eintrag; Grainy Film landet im gemeinsamen Standard
`0x60600BC0` (auch Natural, i-Enhance, Szenen). Beide Grainy-Schlüssel haben die
Heimatzeile 40; die neuen Zeilen 42 und 49 sind die ersten freien auf ihrem
Suchweg. Zeile 49 wird nur über die belegte Zeile 42 erreicht; das Plugin setzt
und entfernt beide gemeinsam. Gesetzt wird erst das Ziel, dann der Schlüssel;
entfernt erst der Schlüssel.

Zu 4: Die Tabellen werden nur über ihre Immediates `0x604b9d7b`/`0x604b9d8f`
in der Kurvenauswahl referenziert, einen Zeiger zum Umbiegen gibt es nicht.
In den früheren Grainy-Stufen steht im Emulator die neutrale Kurve
`0x605D8144`, erst die Schlussstufe nimmt die Grainy-Kurve. Das Plugin schreibt
dorthin die aktuelle Muted-Kurve; die setzt `main_look.c` je nach Rezept (oder
Stock). Ändert sich das Rezept, kopiert das Plugin die Kurve neu. Vorher prüft
es die Stock-Bytes per FNV-1a (`0x7817E221`, `0xE7C7F123`) und stellt sie bei
Off wieder her.

Jede Änderung erfolgt nur vom exakten Stock-Wert aus (Compare-and-Store unter
Interruptmaske, D-Cache-Flush auf CPU0). Fremde Werte bleiben unangetastet.
Beim Start prüft das Modul die Tabellenschlüssel, die Muted-Zeile und die
Stock-Codebytes, die der Mischer-Stub nachbildet; schlägt etwas fehl, bleibt die
Option wirkungslos.

**„Grain diag“ muss aus sein:** Diagnose und Körnung nutzen dieselben drei
Sprungwörter. Wer sie zuerst im Stock-Zustand findet, behält sie.

## Emulator-Gegenprobe

[grain_plugin.py](grain_plugin.py) baut die Stub-Quelle des Plugins mit den
Lab-Binutils an eine Emulatoradresse und wendet genau die Datenänderungen auf
das exakte 1.4-Main an (nur die erwarteten Bytes ändern sich):

- **27 direkte Mischerfälle** (9 Szenarien × Gain 256/512/1024): Bei Selektor 1
  ändern sich nur Quelle-0-Cb/Cr und Quelle-1-Y, alle Rückgaberegister bis auf
  MDR wie stock, genau ein gezählter Aufruf auf Kern 0. Bei Gain 1024
  byte-gleich mit dem früheren Code-Patch-Prototyp ([GRAIN-COLOR](GRAIN-COLOR.md)).
  Andere Selektoren unverändert, Stub nicht aufgerufen.
- **28 verbundene Läufe** (Mischer-Builder + Konfigurationsdispatcher im selben
  Zustand, beide Schlüssel, sieben Stufen/Formate, zwei Farbräume): byte-gleich
  mit dem Code-Patch-Prototyp plus denselben zwei Schlüsselzeilen. Gegenüber dem
  Prototyp ohne Zeilen ändern sich in Kind-0-Stufen 72 Bytes des Farbblocks (die
  Muted-Tabelle). Die maskengeschützten Formate `0x304`/`0x3A4` bleiben Schwarzweiß.
  Tonzeiger: frühe Stufen `0x605d8144`, Schlussstufe `0x605e1f4e`/`0x605e2f4e`
  (jetzt mit Muted-Inhalt).
- **7 Gegenproben** anderer Modi: Konfiguration unverändert, kein Stub-Aufruf.
- **130 Deskriptorfälle** (alle 56 Tabellenschlüssel, beide Grainy-Schlüssel,
  sieben fehlende Schlüssel, je zwei Farbräume): Grainy Film I/II liefern exakt
  das Ergebnis von Muted; jeder andere Schlüssel denselben Deskriptor wie vorher.
  Fehlende Schlüssel enden nur an einer späteren leeren Zeile (Register `a1`).

## Simulator (fenykl)

`tests/sim/main/test_main_grain.c` mit `grain_fw.S`: Stubs gegen Fakes an den
echten Adressen (Register, Stack, Blockwörter, Zähler), Off/Weak/Strong,
Neukopie bei neuer Muted-Kurve, vollständige Rückstellung, fremde Wörter/Zeilen/
Tabellen bleiben unangetastet, fehlgeschlagene Firmwareprüfung macht die Option
wirkungslos, Menüdeklaration. `uv run pytest -q tests/test_sim.py
tests/test_plugin_build.py`: 44 bestanden, 2 übersprungen (brauchen das
Stock-Image). Der Ghidra-ISA-Check lief nicht (kein Ghidra im Container).

## Offen, erst auf der Kamera prüfbar

- Ob das JPEG wirklich farbig wird: Weitere Schwarzweiß-Stellen außerhalb der
  geprüften Konfiguration sind nicht ausgeschlossen.
- Ob die Rezept-Tonkurve richtig sitzt: Nutzt eine echte Grainy-Aufnahme in
  einer frühen Stufe doch schon die Muted-Kurve, wirkt sie doppelt (zu hart).
  Dann in `main_grain.c` die Schlusskurven mit `0x605D8144` (neutral) füllen.
- Kornstärke 256/512 sind Startwerte, keine Fuji-Kalibrierung. Größe/Körnigkeit
  bleibt die von Grainy Film.
- Andere Grainy-Eigenheiten (Schärfe, Rauschfilter, ART-Effekte) bleiben stock.
- Weißabgleich des Rezepts: Er wirkt über die Farbmatrix-Basen
  (`main_rbswap_*`) und sollte auch für Grainy Film gelten; nicht geprüft.
- Die Farbkonfiguration wird pro HSL-Generation zwischengespeichert. Nach einer
  Änderung von „Grain“ oder „Muted look“ den ART-Filter einmal wechseln.

## Kameratest-Anleitung

Kein Flashen nötig: Der Loader ist schon auf der Kamera. Nur `FENYKL.BIN` auf
der Karte tauschen.

1. Plugin bauen (fenykl-Branch `grain`) und `FENYKL.BIN` auf die Karte kopieren.
   Alte `FENYKL.LOG` vorher sichern.
2. Kamera an, Reiter **Look**: „Grain diag“ = **Off**, „Muted look“ =
   ClassicChrome, „Grain“ = **Off**.
3. Modusrad auf **ART**, Filter **Grainy Film I**, Bildqualität RAW+JPEG.
   Ein ruhiges, buntes Motiv (z. B. Farbkreis am Laptop) vom Stativ oder Tisch.
4. Fotos, jeweils nach dem Umstellen den ART-Filter einmal auf einen anderen und
   zurück auf Grainy Film stellen:
   1. Grain **Off**, Grainy Film I → erwartet: stock Schwarzweiß.
   2. Grain **Weak**, Grainy Film I → erwartet: Farbe (ClassicChrome), feines Korn.
   3. Grain **Strong**, Grainy Film I → wie 2, kräftigeres Korn.
   4. Grain **Weak**, Grainy Film II → wie 2.
   5. Modusrad **P**, Bildmodus **Muted**, gleiches Motiv → Vergleich Farbe/Ton ohne Korn.
   6. Zurück auf ART Grainy Film I, Grain **Off** → wieder Schwarzweiß.
5. Kamera aus, `FENYKL.LOG` und die Fotos (`DCIM`) auf den Rechner kopieren
   (z. B. nach `generated/camera-runs/run5-grain/`).

Im Log zeigt `grain: firmware checks ok`, dass die Option bereit ist. Pro Foto
mit Weak/Strong sollten `chroma calls: cpu0` um etwa 5 und `mixer calls: cpu0`
um 1 steigen. Friert die Kamera ein: Akku raus. Danach „Grain“ auf Off stellen
oder `FENYKL.BIN` von der Karte löschen; ohne Plugin ist die Kamera nach dem
Einschalten stock.

## Reproduktion

```sh
python3 -m e120_lab.grain_plugin \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --stub <fenykl>/sdk/projects/main/main_grain_stub.S \
  --build-dir generated/grain-plugin-build-new \
  --out generated/grain-plugin-new.json
```

Kein Kamerazugriff, kein Flashen, keine Firmwaredatei erzeugt.
