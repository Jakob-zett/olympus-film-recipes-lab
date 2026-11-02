# Grenze der vollständigen Metadaten-Konverterprobe

Stand: 2. November 2026. [Werkzeug](oem_converter_front.py),
[gebundener Bericht](evidence/oem-converter-front.json).
Der Diagnoseversuch ist abgeschlossen; der vollständige Konverter ist **nicht bestanden**.
Keine Kamera angesprochen und keine Firmware exportiert.

Der Test führt die vollständige originale Header-Vorbereitung `0x604f26a1`
aus. Sie kehrt zurück, erzeugt den Grainy-Film-Schlüssel und setzt den
ursprünglichen Callback `0x604f3e0f`. Danach kehrt der ursprüngliche
Job-Konstruktor mit den modellierten Heap-Allokationen zurück. Der native
Accessor `0x604860dd` liefert nach vier Instruktionen den Parameterzeiger
**Job +36**. Dieser Befund begründet die Korrektur des älteren Ausschnitttests.

Anschließend startet die originale Routine `0x604f2866` an ihrem echten
Einstieg. Sie stoppt nach 10.046 Instruktionen bei `0x6013424a` mit
`instruction_fault`. Dort liegen `fb e0 80 00`; das vorhandene Disassemblierwerkzeug
zeigt `udf14 128,d0`. Die Semantik ist hier nicht qualifiziert. Der unmittelbare
Aufrufer liegt bei `0x604fa6e7`, Rückkehradresse `0x604fa6ee`.
Prepare bei `0x604f2db5` wird nicht erreicht. Zusätzliche Haltepunkte auf
Malloc/Free bestätigen, dass dieser erste Stopp kein übersehener Heap-Service
ist. Der Prozessorbefehl wird weder übersprungen noch durch Erfolg ersetzt.

## Eingangsannahmen und Gegenproben

- Kontexttyp `0x1003`, Szene 3, Q8-Skalierung 256, explizite WB-/Matrix-
  Kalibrierzeugen und Quell-Shift +6/−6. Diese Vektoren sind Laborwerte.
- Native Settings-/Capture-Ausschnitte stammen aus dem bestehenden Harness.
  Das ist kein vollständig ausgeführter Auslösevorgang. Viele nicht vorbereitete
  Metadatenbytes behalten `0xa5`; der erreichte arithmetische Pfad kann dadurch
  von einer echten Aufnahme abweichen.
- Optionale Metadatenflags 19161–19169 sind ausdrücklich ausgeschaltet.
  Flag 19163 aktiviert andernfalls einen zusätzlichen Vier-Slot-Cache bei
  `0xa1c2220c` (Stride 180). Dieser Ressourcenpfad bleibt unqualifiziert.
- Der Texturcache stellt nur eine vorbereitete Identität und Referenzzahl
  bereit; seine Pixel-/Texturinhalte und kalte Erstellung sind nicht geprüft.
- Task 7 wird nur für den exakt eingegrenzten Diagnose-Taskgetter modelliert.
  Ein schlankerer Lauf ohne den vollständigen Harness stoppte schon beim
  Lesen der fehlenden Trace-Konfiguration `0xa1c286ec`.

Diese Beobachtung belegt weder einen Defekt der Herstellerfirmware noch
das Scheitern des Rezept-Patches auf Hardware. Sie erlaubt auch keinen
positiven Nachweis des vollständigen Capture-/Konverterpfads. Die erfolgreiche
Verbraucherprobe ab `0x604f2d2a` bleibt ein gesonderter Ausschnittnachweis.

## Eine Gegenprobe mit originalem Reset

Der native Schreiber `0x60236357..0x6023635c` löscht Metadaten +18598 ausdrücklich.
[Kontrollwerkzeug](oem_converter_reset.py) und [Bericht](evidence/oem-converter-reset.json)
führen genau dieses Clear-/Store-Fragment aus: `a5a5` wird `0000`.
Der umschließende Erzeuger wird dabei nicht ausgeführt; ein universeller
aktiver Ausgangswert wird daraus nicht abgeleitet.

Dieser deaktivierte Pfad umgeht den unbekannten Befehl. Der Konverter erzeugt
nativ Hauptbild-/Thumbnail-WB-Basiswerte `(512,384,256,256)` und die vorbereitete
Identitätsmatrix. Nach 7.950 Instruktionen stoppt er im originalen Speicher-
Löschhelfer bei `0x47001df2`: Schreibzugriff auf `0x61892ed8`. Der Aufrufer
`0x604fee2a` fordert dort das Löschen von 102 Bytes an und berechnet den
Zeiger relativ zu `0x61892d40`. Dieser Scratch-Bereich ist noch nicht abgebildet.
Die tatsächliche Auswahl und Lebensdauer seiner Zeile bleiben zu klären.
Auch dieser Versuch erreicht Prepare nicht. Keine fehlende Ressource wurde
als erfolgreich beantwortet.

Die zwei Fälle trennen somit einen durch unvorbereitete Metadaten aktivierten
arithmetischen Pfad von einer zusätzlichen Scratch-Voraussetzung. Nächste
begrenzte Arbeit: Auswahl, Grenzen und Initialisierung dieses 102-Byte-
Arbeitsbereichs belegen; anschließend höchstens eine entsprechende Fortsetzungs-
probe. Andere aktive Metadatenwerte und der reale Aufnahmeerzeuger bleiben offen.
Ein allgemeiner RTOS-Nachbau oder geratenes Nullsetzen weiterer Felder ist
keine Fortsetzung dieser Probe.

```sh
PYTHONPATH=. python3 -m e120_lab.oem_converter_front \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/fresh-oem-converter-front \
  --context-type 0x1003 --full-fixture \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json
PYTHONPATH=. python3 -m e120_lab.oem_converter_reset \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/fresh-oem-converter-reset \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json
```
