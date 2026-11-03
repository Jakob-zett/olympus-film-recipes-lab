# Grenze der vollständigen Metadaten-Konverterprobe

**Neu: vollständiger Command22-Return für A und B.**
[Originaler Producer](oem_completion_context_probe.py),
[verbundene A/B-Probe](oem_connected_recipes_probe.py),
[Konverter-/WB-Qualifikation](evidence/oem-converter-qualified.json),
[unvollständiger Gesamtpfad](evidence/oem-connected-recipes.json).

Der Queue-Empfänger `0x604ececd` wählt für Command22 aus dem nativen Handle
bei Kontext+32 den Metadatenzeiger und den Datensatz
`0x618929c8 + (handle−1)*8`. Das genaue Fragment `0x604ed4e2..0x604ed528`
führt den originalen Handle-Getter aus, schreibt Metadaten nach +188,
Datensatz+4 nach Kontext+0, den Datensatz selbst nach Kontext+4 und aktiviert
Kontextbyte227. Die beiden Datensatzwörter werden nativ0/1. Die Probe prüft
sämtliche 288 Kontextbytes gegen die erlaubten Änderungen und erhält die
Nachbar-Randmarken. Command22 und der echte Handle sind deklarierte Eingänge;
Queue-Receipt und der gesamte Payload-Aufbau werden nicht ausgeführt.

`OUTER+4` ist damit als per-Handle-Kontroll-/Statuszeiger belegt. Die frühere
Request-/Parameterpuffer-Deutung war zu weitgehend. Der Callback liest diesen
Datensatz zunächst für seine Diagnoseinformation; weitere Aktionen hängen von
Callback-Code und Kontextbyte227 ab. Rollen von +12/+16 bleiben davon getrennt.

Beide Native-Konverter einschließlich Prepare kehren mit0 und erhaltenem ABI
zurück. Marker A/B, native WB-Gains und Wiederherstellung von +6/−6 bestehen.
Im anschließenden kind0-Konfigurationslauf derselben Jobs stoppen beide am
Opcode `f9 e0 40` bei `0x60134383`. `-m am33-2` nennt FADD, die Standard-
Disassembly UDF14. Das identifiziert noch keine E120-Hardwaresemantik oder
numerische ABI. [ISA-Befund](ISA-CONVERSION-NOTES.md)

Die fehlgeschlagene Konfigurationsstufe wird nicht als bestanden ausgegeben;
die alten isolierten HSL-/Ton-/Korn-Verbraucherprüfungen bleiben gesondert.
Kein Pixeljob oder JPEG wird behauptet. Die folgenden Absätze dokumentieren
die historischen Grenzen vor diesem Producer-Anschluss.

Die [vollständige Stock-Gegenprobe](evidence/oem-completion-stock.json) verwendet
den gleichen nativen Command22-Kontrollzeiger-Erzeuger, aber bytegenaues
Original-Main, Original-Heapgröße und Key2. Sie kehrt ebenfalls mit0 zurück.
Für den erhaltenen Quellshift +6/−6 ergeben sich Hauptbild-/Thumbnail-Gains
`[640,376,256,256]`. A ergibt dagegen `[460,374,256,256]`, B
`[532,382,256,256]`, jeweils gegen den nativen Gain-Vertrag geprüft.

**Aktuelle Fortsetzung vom 3. November.** [Tabellen-Werkzeug](oem_processing_tables_probe.py),
[Kandidat](evidence/oem-processing-tables.json), [Stock-Kontrolle](evidence/oem-processing-stock.json).
Der originale Erzeuger `0x60219e67` erstellt drei56-Halfword-Tabellen plus16
weitere Halfwords, zusammen368 Bytes. 69 Original-Recordquellen liefern die
Eingänge. Eine unabhängige Q8-Rechnung stimmt mit dem nativen Ergebnis überein;
die Quellen und Randmarkierungen bleiben unverändert. Vier native Selektoren
liefern die erwarteten Tabellenadressen. [Abgegrenzte Qualifikation](evidence/oem-processing-tables-qualified.json)

Damit erreichen beide Jobrouten die echte Prepare-Stelle `0x604f2db5`.
Der Quell-WB-Shift ist dort +6/−6. Im Kandidaten wird er innerhalb des
WB-Adapters vorübergehend −2/+3; die spätere Wiederherstellung ist in diesem
noch nicht zurückgekehrten Lauf nicht belegt. Beide Routen stoppen im originalen
Callback `0x604f3e0f` bei `0x604f3e2a` durch Null-Read: der Kontext bei `a1`
enthält bei +4 keinen Zeiger. Das leere opaque-Argument a0 des Dispatchers
ist davon verschieden. Kein Pixel-/Heapmangel und keine Grain-spezifische
Inkompatibilität werden aus diesem gemeinsamen Stopp abgeleitet.

Die sieben direkten Header-/Converter-Callerpaare sind bei
`604fdcfa/604fdd19`, `604fdeda/604fdf01`, `604fdf98/604fdfb6`,
`604ff3ec/604ff40b`, `604ed8e8/604ed905`, `604f32d1/604f32ee` und
`604f8eda/604f8ef7` lokalisiert. Die betrachteten Caller `0x604f32a2` und
`0x604ed8b0` erhalten den Kontext bereits fertig und schreiben selbst nur den
neuen Job nach +192. Nächster Vertrag ist der ursprüngliche vorgelagerte
Context-Builder. Rollen von +12/+16 werden nicht aus einem anderen
192-Byte-Cache-Layout übertragen.

Die nachfolgenden Grenzen bleiben als historische, getrennte Diagnosen erhalten.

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

## Scratch-Auswahl und eine Fortsetzungsprobe

[Werkzeug](oem_scratch_probe.py), [sechs native Fälle](evidence/oem-scratch-layout.json),
[Fortsetzungsgrenze](evidence/oem-converter-scratch.json).
Der Getter `0x604ff073` liefert aus Kontext +24 die Auswahl 0/1/2.
Die originale Rechnung ergibt `0x61892d40 + Auswahl*204 + Kanal*102`.

| Kontext +24 | Auswahl | Kanal 0 | Kanal 1 |
|---|---:|---|---|
| 19 | 0 | `0x61892d40` | `0x61892da6` |
| 16 | 1 | `0x61892e0c` | `0x61892e72` |
| 0 (sonstige Werte) | 2 | `0x61892ed8` | `0x61892f3e` |

Alle sechs Fälle führen den originalen Getter, die originale Adressrechnung
und den vollständigen Löschhelfer aus. Genau 102 Bytes werden null; beide
16-Byte-Randmarkierungen bleiben unverändert. Der nächste absolute globale
Basiswert im Code ist `0x61892fa4`, genau 612 Bytes weiter. Dies belegt logische
Adressfälle. Kanal 1 ist ein deklarierter Testeingang; eine allgemeine Begrenzung
sämtlicher Aufrufer auf 0/1 und physischer Besitz werden daraus nicht abgeleitet.

Die vollständige Fortsetzung verwendet den tatsächlich belegten Kanal-0-Aufruf
bei `0x604f2a7a` und Kontext +24 =0. Nur dessen 102-Byte-Zeile wird mit Randmarken
bereitgestellt. Nach 9.223 Konverterinstruktionen bleiben diese unverändert.
Die Ausführung stoppt jetzt beim Task-ID-Getter `0x60031be2` mit Rückkehradresse
`0x60509b6c`. Für diesen zweiten Aufrufer wurde kein Task-Wert oder Erfolg geliefert.
Die bereits eingegrenzten Diagnoseaufrufe aus `0x604f0526` behalten ihr ausdrücklich
deklariertes Task-7-Modell. Prepare wird weiterhin nicht erreicht.

Der erste Versuch wurde durch die strenge Aufruferprüfung des bisherigen Drivers
als Ausnahme beendet. Die Wiederholung desselben Szenarios erfasst diese Grenze
als `unmodeled_service` mit Registern; sie führt keinen zusätzlichen Dienst aus.
Die unvorbereiteten Metadaten, aktiven Alternativpfade, physische Scratch-Zuordnung
und der reale Aufnahmeerzeuger bleiben offen. Nächster begrenzter Ansatz ist die
semantische Einordnung dieses Task-Getters. Ein allgemeiner RTOS-Nachbau oder
geratenes Nullsetzen weiterer Felder ist keine Fortsetzung dieser Probe.

## Native Task-Abfrage und bytegenauer Stock-Vergleich

[Task-Werkzeug](oem_task_probe.py), [drei API-Fälle](evidence/oem-task-query.json),
[Kandidatengrenze](evidence/oem-converter-native-task.json),
[Stock-Werkzeug](oem_stock_converter_control.py), [Stock-Grenze](evidence/oem-stock-converter.json).

Der originale Getter `0x60031be2` liest den CPU0-Konfigurationszeiger, zwei
Kontextflags und die Kennung des aktuellen Task-Objekts. Die CPU-Konfiguration
wird durch das Originalfragment `0x60032a3f..0x60032a53` gebunden. Zeigerslot6
der Originaltabelle und Task-ID7 sind deklarierte Eingänge; ein gestarteter
Scheduler oder die tatsächliche Kamera-Taskidentität werden nicht behauptet.
Im normalen Kontext liefert Originalcode 0 und schreibt ID7. Zwei unzulässige
Kontexte liefern `0xffffffe7`; das Ausgabeziel bleibt jeweils unverändert.

Die Konverterfortsetzung führt jetzt alle sechs beobachteten Task-Abfragen
nativ aus. Für diese Aufrufe gibt es keine eingesetzten Rückgabewerte mehr.
Sie erreicht nach 9.393 Instruktionen die Diagnosefunktion `0x600241d7` mit
Code `0x08010004` und Rückkehradresse `0x6050af83`. Der Range-Check bei
`0x6050c547` lehnt die angefragte Kennung0 ab (gültiger lokaler Teil 1–32).
Die Diagnose wird vor ihrer eigenen Ausführung beobachtet; Prepare bleibt
unerreicht. Der historische Python-Symbolname `ASSERT` beschreibt diesen
beobachteten Aufruf nicht ausreichend: die Funktion besitzt einen nichtfatalen
Rückkehrpfad und formatiert ansonsten Diagnoseausgaben.

Die Gegenprobe verwendet bytegenaue Originalfirmware, die originale Jobgröße
14.888 und ihren nativen Header-Schlüssel2. Nur die entsprechenden Labor-
Erwartungen für Header/Heap/Workerliste unterscheiden sich. Keine Firmware-
Rückgabe oder originale Fehlerprüfung wird ersetzt. Sie erreicht dieselbe
Diagnose mit gleichem Code und gleichem Rückkehrpunkt. Das grenzt den aktuellen
Stopp als gemeinsamen Befund dieses Laboreingangs ein. Es beweist weder
vollständige Stock-/Kandidatenäquivalenz noch einen fertigen Aufnahmeweg.

Nächste begrenzte Entscheidung: den belegten Diagnose-Ausgabeschalter und
seinen frühen nativen Return getrennt prüfen, anschließend höchstens eine
Fortsetzung mit beobachteten Diagnosecodes. Der bei der Kennungsprüfung
berechnete Fehlerwert darf dabei nicht ersetzt werden. Der reale Capture-
Erzeuger, weitere Metadaten und tatsächliche Task-/Ressourcenlebensdauer bleiben offen.

## Bekannter Logger kehrt nativ zurück

[Werkzeug](oem_logger_probe.py), [Kontrollfälle](evidence/oem-logger.json),
[Fortsetzungsgrenze](evidence/oem-converter-logger.json).
Das Resetfragment `0x6002419e..0x600241bd` erzeugt die sechs Kontrollbytes0;
das Laufzeitfragment `0x60211377..0x6021137f` setzt den Unterdrückungsschalter.
Es ist eine ausdrücklich deklarierte Diagnosevariante. Die umschließenden
Start-/Fehlerbehandlungsabläufe und ein Kamera-Default werden nicht behauptet.

Drei native Logger-Aufrufe kehren mit erhaltenem ABI in sieben Instruktionen
zurück. Die Gegenprobe mit freigegebener Ausgabe erreicht den echten Formatter
`0x600230c9` und stoppt dort. In der Konverterprobe darf ausschließlich der
bekannte Code `0x08010004` aus `0x6050af83` durch Originalcode zurückkehren.
Die ursprünglichen gesicherten Register und Status4 bleiben gleich. Andere
Diagnosen und unbekannte Dienste bleiben Stopppunkte.

Der erste Fortsetzungslauf benutzte wegen einer verschachtelten Driver-
Überschreibung noch den alten Logger-Haltepunkt. Der korrigierte Lauf verlangt
ausdrücklich den neuen Beobachter. Er kommt nach insgesamt 9.529 Instruktionen
zu `0x604f7ad2`: 16-Bit-Lesezugriff auf den noch nicht bereitgestellten Wert
`0xa1c18188`. Prepare bleibt unerreicht. Die nächste begrenzte Voraussetzung
ist die belegte Herkunft/Initialisierung dieses Wertes; ein Host-Nullwert darf
sie nicht ersetzen.

```sh
PYTHONPATH=. python3 -m e120_lab.oem_logger_probe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/fresh-oem-logger --continue-converter \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json
```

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
PYTHONPATH=. python3 -m e120_lab.oem_scratch_probe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/fresh-oem-scratch --continue-converter \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json
PYTHONPATH=. python3 -m e120_lab.oem_task_probe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/fresh-oem-native-task --continue-converter \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json
PYTHONPATH=. python3 -m e120_lab.oem_stock_converter_control \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/fresh-oem-stock-converter \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json
```
