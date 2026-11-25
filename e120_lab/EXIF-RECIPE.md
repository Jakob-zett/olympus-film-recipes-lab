# Filmrezept-Name in den EXIF-Daten („Name in EXIF“)

Ziel: Jedes Foto der E-M10 II trägt in seinen Metadaten, mit welchem fenykl-Filmrezept bzw. Look es
entstanden ist. Später sieht man dann z. B. in Lightroom, digiKam oder `exiftool` unter **Artist**
(„Urheber“, „Künstler“) den Eintrag:

```
fenykl: Portra 400 (ClassicChrome)
```

Also das Rezept, das die fünf Look-Optionen gerade bilden, mit seinem „Muted look“ in Klammern.
Passt kein Rezept, steht nur der Look da (`fenykl: Velvia`). Höchstens 63 Zeichen.

fenykl-Branch `exif-recipe` (von `look-muted` 3674705), Commit `8ee93b7`:
`sdk/projects/main/main_exif.c` / `.h`, fünf Zeilen in `main.c`, Sim-Test
`tests/sim/main/test_main_exif.c`. Sim 51 bestanden / 2 übersprungen, Plugin baut, Loader
akzeptiert. Emulator-Probe [exif_recipe.py](exif_recipe.py),
[Ergebnisse](evidence/exif-recipe.json). **Noch nicht auf der Kamera getestet.**

## Kurz: was passiert, was nicht

- Neue Option **„Name in EXIF“** (Off/On, Standard Off) auf der Look-Seite des fenykl-Tabs.
- Es wird **nichts in den Flash gespeichert** und kein Code-Byte geändert. Deine echten Einstellungen
  unter *Copyright-Einstellungen* (Name des Fotografen, Copyright-Name, Ein/Aus) bleiben genau so,
  wie du sie gesetzt hast. Option Off, Kamera aus oder FENYKL.BIN löschen: Die Fotos sind wieder
  wie vom Werk.
- Solange die Option an ist, steht in **Artist** der Rezeptname statt deines Fotografennamens.
- Ist der Copyright-Schalter der Kamera **aus** (so bei deinen Fotos aus Lauf 7: beide Felder nur
  Nullbytes), schaltet fenykl ihn nur für die EXIF-Daten ein. Das Feld **Copyright** bleibt dabei leer
  (63 Leerzeichen). Ein Copyright-Name, den du hinterlegt, aber ausgeschaltet hast, landet so
  nicht im Bild.
- Ist der Copyright-Schalter **an**, bleibt dein Copyright-Name im Bild. Nur Artist wird ersetzt.
- Im Menü (auch beim Bearbeiten der Copyright-Einstellungen) nimmt fenykl alles zurück. Das Menü zeigt
  und ändert immer deine eigenen Werte.

## Woher Artist und Copyright kommen (Firmware 1.4, exakter Main-Block)

**EXIF-Feldtabelle** ab `0x606190f8`: Datensätze zu 12 Byte `{u16 Tag, u16 Typ, u32 Bytes,
u32 Offset im Metadatenblock}`. (Die frühere Lesart mit Offset 0x554 für Artist war um ein Wort
verschoben: `+0x554` ist DateTime.)

| Tag | Feld | Typ | Bytes | Blockoffset | Quelle |
|---|---|---|---:|---:|---|
| 0x010E | ImageDescription | ASCII | 32 | +0x5A8 | Konstante `0x6061c106` „OLYMPUS DIGITAL CAMERA“ |
| 0x0132 | DateTime | ASCII | 20 | +0x554 | Uhr |
| 0x013B | **Artist** | ASCII | 64 | **+0x568** | Property `0x5F01` |
| 0x8298 | **Copyright** | ASCII | 64 | **+0x824** | Property `0x5F11` |
| 0x9286 | UserComment | UNDEFINED | 125 | +0x88C | (nicht untersucht) |

**Füllen pro Aufnahme:** Die EXIF-Blockfüllung `0x6051000e` wird aus dem Aufnahme-Code über
`0x6050e787` aufgerufen (Aufrufer `0x602389d5`, `0x60238b7d`). Darin, ab `0x60510fc1`:

1. Schalter = Property **`0x5EF1`** (u8; Einstellung 361 = Copyright-Einstellungen Ein/Aus), gelesen
   über den Property-Getter `0x60076b84`. Ist er 0, bleiben **beide** Felder unberührt (Nullbytes).
2. Sonst `0x60511e41(Block + 0x568, 64, Property 0x5F01)`: Feld mit Leerzeichen füllen, den String
   bis zu seinem NUL kopieren (höchstens 63 Zeichen, Elementzahl der Property), NUL auf Byte 63.
3. Ebenso Copyright: `0x60511e41(Block + 0x824, 64, Property 0x5F11)`.

Jeder Lesezugriff geht **bei jeder Aufnahme** durch die Property-Registry (`0x60076078`: Eintrag
`id >> 4`, Override-Tabelle `0xa1bf01f4` zuerst, solange `u16 0xa1be81f0 != 0`). Die Werte werden
also nicht beim Ändern der Einstellung, sondern beim Auslösen gelesen.

**Speicherort:** Die drei Properties gehören zum **Mode-Store** (Typ `0x2c`, Vorlage `0x600fb168`,
Deklarationen ab `0x600fb170`: `0x5EF1` ×1, `0x5F01` ×63, `0x5F11` ×63, alle u8, Standard leer).
Die Registry-Initialisierung parst diesen Store mit dicht gepackten Objekten ab `0x61b3cac8`, dem
Arbeitspuffer des Stores (`0x61b3cac0`, 128 KiB). Die Speicherroutine `0x60074ead` vergleicht diesen
Arbeitspuffer per `memcmp` mit der Sicherung und überträgt **den Puffer selbst** (`0x60073b90`).
Die Registry liest sie nicht. Ein umgebogenes Registry-Wort erreicht deshalb nie den Flash.

**Einstellungs-Cache:** Die Einstellungsschicht (Getter `0x602cb5f2`, Setter `0x602cb645`, IDs 0…1027)
merkt sich pro Einstellung den Objektzeiger beim ersten Zugriff (`0xa1c187d4 + 4·ID`, aktiv solange
Byte `0xa1c19ee0 != 0`; einmal beim Boot geleert von `0x602cb509`, einziger Aufrufer in der
Init-Kette `0x602ba285`). Das betrifft nur den Schalter (Einstellung 361). Die beiden Namen sind
keine skalaren Einstellungen.

## Der Weg für das Plugin (nur Daten, nur RAM)

Geprüfte Kandidaten:

1. **RAM-Kopie der Einstellung** direkt beschreiben: abgelehnt. Das Objekt liegt im
   Arbeitspuffer des Mode-Stores, der beim nächsten Speichern im Flash landen würde. Dein
   Fotografenname wäre dauerhaft überschrieben.
2. **Registry-Wort auf eine Plugin-Kopie umbiegen:** gewählt. Wie die R/B-Vertauschung (`wb_base`)
   speichert fenykl die uncached Adresse einer eigenen Kopie in das Registry-Wort. Der Store bleibt
   unberührt.
3. Per-Shot-Block nach dem Füllen beschreiben: bräuchte einen Code-Hook, also verworfen.
4. **ImageDescription:** kommt aus einer Konstanten. Dort sind nur 22 Zeichen Platz vor
   „Version x.x“ (Software-Feld). Ein längerer Text überschriebe Nachbar-Strings, oder man müsste
   ein Code-Immediate ändern. Verworfen.

Ablauf in `main_exif.c` (Plugin-Task, alle 50 ms, nur bei Option On und außerhalb eines Menüs):

- **Artist:** Registry-Wort von `0x5F01` → Kopie mit dem Text. Zwei Puffer: Ein neuer Text kommt in
  den anderen Puffer, dann wird das Wort einmal umgestellt. Eine Aufnahme sieht nie einen halben
  Text.
- **Schalter aus:** Wort von `0x5EF1` → Kopie mit 1, Wort von `0x5F11` → leere Kopie. Das geschieht
  nur, solange das Cache-Wort von Einstellung 361 auf das Store-Objekt zeigt. Ein leeres Cache-Wort
  füllt fenykl mit genau diesem Wert, wie es der erste Zugriff der Firmware täte. Dann schreibt der
  Setter des Menüs weiter in den Store. Findet fenykl im Cache-Wort die eigene Kopie, setzt es das
  Wort auf das Store-Objekt zurück. Bei abgeschaltetem Cache oder einem fremden Cache-Wort bleibt
  der Schalter unberührt, und es gibt dann keinen Namen im Bild.
- **Menü oder Off:** Alle Wörter zurück auf die Store-Objekte.
- Jede Änderung ist ein einzelner ausgerichteter 32-Bit-Store unter Interrupt-Maske. Sie erfolgt nur
  vom geprüften Wert aus: Der Eintragskopf muss `{ID, Anzahl}` der Property nennen. Zurückgegeben
  wird nur, solange das Wort noch die Kopie hält. Wandert der Eintrag in die Override-Tabelle,
  gibt fenykl zurück und setzt beim nächsten Takt dort neu.
- Ein Wert, den außer fenykl niemand schreiben sollte (ein geändertes Registry-Wort, ein Schreiben in
  eine Kopie), lässt das Modul alles zurückgeben und bis zum nächsten Einschalten pausieren.
  Log: `exif: … off until the next boot`. In dem Fall wäre eine Eingabe verloren und müsste
  wiederholt werden.

## Emulator-Nachweis

`exif_recipe.py` prüft 17 Byte-Fenster des Main-Blocks (Tabelle, Füllcode, Kopierroutine, Store,
Speicherroutine). Dann baut es die Registry mit dem Original-Parser `0x600760d6` aus der vollen
Mode-Store-Deklaration (`current_settings.setup(full_mode=True)`) und führt den **originalen
Füllausschnitt** `0x60510fc1..0x60510ff2` auf einem genullten Block aus:

| Fall | EXIF Artist | EXIF Copyright | Store-Puffer |
|---|---|---|---|
| Nutzer: Schalter an | `Lab Artist` + Leerzeichen | `Lab Copyright` + Leerzeichen | – |
| Nutzer: Schalter aus (Werkszustand deiner Fotos) | leer (Nullbytes) | leer (Nullbytes) | – |
| Schalter an, Artist umgebogen | `fenykl: Portra 400 (ClassicChrome)` | `Lab Copyright` | unverändert |
| zurückgegeben | `Lab Artist` | `Lab Copyright` | unverändert |
| Schalter aus, Schalter/Artist/Copyright umgebogen | `fenykl: Portra 400 (ClassicChrome)` | 63 Leerzeichen | unverändert |
| zurückgegeben (Schalter aus) | leer | leer | unverändert |
| 63-Zeichen-Grenze | erste 63 Zeichen | `Lab Copyright` | – |

Einstellungs-Cache, mit dem Original-Getter/-Setter von Einstellung 361:

- **Cache gefüllt** (Store-Objekt) und Schalter umgebogen: Ein Menü-Schreiben (On, dann wieder Off)
  landet im **Store**. Die Füllung liest weiter die Plugin-Kopie (Artist = Rezeptname).
- **Cache leer** beim Umbiegen: Der Setter cached die **Plugin-Kopie**, sein Schreiben geht dorthin
  und bleibt auch nach dem Zurückgeben der Registry so. Das ist die Gefahr, die fenykl vermeidet,
  indem es den Cache vorher selbst mit dem Store-Objekt füllt. Die Reparatur (Cache-Wort → Store-Objekt)
  wird ebenfalls geprüft.

```sh
.venv/bin/python -m e120_lab.exif_recipe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out e120_lab/evidence/exif-recipe.json
```

(Der Emulator `toolchains/mn103-gnu-build/penf-mn103` muss gebaut sein.)

Grenzen: Registry und Store sind ein synthetisches Verzeichnis mit Standardwerten. Kein voller Boot,
keine Override-Tabelle, keine gespeicherten Kameradaten. Vom Füllen läuft nur der Ausschnitt,
nicht der IFD- und Dateischreiber. Auf welchem Kern die Füllung läuft, ist nicht belegt. fenykl
speichert die uncached Adresse wie bei `wb_base`.

## Kameratest

Vorbereitung: FENYKL.BIN von Branch `exif-recipe` auf die Karte (`sdk/projects/main/build/em10ii/`),
SHA-256 `bf919223…cc56`. Notiere vorher unter *Einstellungen (Schraubenschlüssel) → Copyright-
Einstellungen*, ob der Schalter an ist und welche Namen eingetragen sind.

1. **Werkszustand:** Option „Name in EXIF“ **Off**, ein Foto. Erwartung: Artist/Copyright wie bisher
   (bei dir leer).
2. **Mit Rezept:** fenykl-Tab → Look → „Name in EXIF“ **On**. Menü verlassen, mit der Fn-Taste
   (NextRecipe) z. B. „Portra 400“ wählen, ein Foto. Dann ein anderes Rezept, noch ein Foto.
   Erwartung: Artist `fenykl: Portra 400 (ClassicChrome)` bzw. das zweite Rezept.
3. **Ohne Rezept:** Im Tab nur „Muted look“ auf z. B. Velvia ändern, sodass kein Rezept mehr passt
   (z. B. Grain anders als im Rezept). Foto. Erwartung: `fenykl: Velvia`.
4. **Menü zeigt deine Werte:** Copyright-Einstellungen öffnen. Erwartung: Schalter und Namen genau wie
   notiert (nicht „On“, nicht der Rezeptname).
5. **Option Off:** wieder Off, Foto. Erwartung: wie Schritt 1.
6. **Nichts gespeichert:** Kamera aus und wieder an, Copyright-Einstellungen prüfen. Erwartung:
   unverändert wie notiert.
7. Optional, wenn du einen Copyright-Namen nutzt: Schalter an, Name eintragen, Option On, Foto.
   Erwartung: Artist = Rezept, Copyright = dein Name.

Prüfen am Rechner: `exiftool -Artist -Copyright P*.JPG` (oder in Lightroom unter Metadaten →
„Urheber“). Die Kamera füllt mit Leerzeichen auf. Manche Programme zeigen die nicht an.

Bitte die **FENYKL.LOG** mitbringen. Erwartete Zeilen:

- beim Start `exif: Artist a1beb178: 003f5f01 <Objekt>`, `switch a1beb170: 00015ef1 …` und
  `setting cache 1: <Objekt oder 0>`;
- bei On `Artist "fenykl: …" (Copyright switch copy On)`;
- im Menü `words back to the store`.

Steht dort `Copyright Off, cache …: no name in EXIF`, war der Cache nicht nutzbar. Dann bitte den
Wert melden.

## Offene Punkte

- Kameratest (oben). Unbelegt sind insbesondere die Belegung des Einstellungs-Caches nach einem
  echten Boot und ob die Tastatur-Eingabe der Copyright-Namen als Menü-Zustand (`0x11`) läuft.
- ORF: Die Rohdatei hat ebenfalls ein Artist-Feld. Ob es aus demselben Block kommt, ist nicht
  geprüft.
- Der Rezeptname sagt nichts über den Bildmodus. Läuft die Kamera nicht in ART Grainy Film, wirkt
  ein Teil des Rezepts nicht ([FILM-RECIPES](FILM-RECIPES.md)). Der Bildmodus steht aber in den
  Olympus-Makernotes.
