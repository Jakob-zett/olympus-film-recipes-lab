# Rezeptbank über originale Datei-Anfragen einlesen

[Datei-API-Prüfung](file_access.py), [Importadapter](bank_import.py),
[gemeinsamer Import-/Auswahltest](bank_import_connected.py),
[Maschinencode](asm/bank_import.s).
[Datei-API-Bericht](evidence/file-access.json),
[Import-/Request-Bericht](evidence/bank-import.json),
[verbundener Bericht](evidence/bank-import-connected.json),
[188 Werkzeug-/Unit-Tests](evidence/checks-bank-import.json).

Die gespeicherten Läufe bestehen: sieben Seek-Fälle mit 18 Datei-Anfragen,
elf Importfälle plus vier Request-Gegenproben sowie der verbundene Import
einschließlich fünf Fehlerfällen mit unveränderter aktiver Auswahl. Der eigene
Import-/Auswahladapter umfasst 319 Bytes. Im verbundenen Lauf werden
1.405.188 Instruktionen im Emulator ausgeführt.

Dieser Anschluss führt die originalen Datei-Wrapper und den FILECLBK-Router
mit dem neuen Bankprüfer und der nativen Auswahl zusammen. Er greift auf
keine Kamera, Speicherkarte oder gemountete Datenträgerabbildung zu.
Dateiinhalt, Öffnen und RTOS-Zustellung bleiben erklärte Modelle.

## Aus der E120 selbst ermittelte Aufrufe

| Funktion | Wrapper | Im geprüften Pfad weitergereicht an |
| --- | --- | --- |
| Open | `0x60564829` | `0x60570dc0` |
| Close | `0x60564832` | `0x60571318` |
| Read | `0x605649bb` | `0x60571fb1` |
| Tell | `0x60564a4a` | `0x6057226d` |
| Seek | `0x60564ab4` | `0x605722a1` |

Der originale Kontextprüfer `0x6056fbdf` unterscheidet CPU0 im FILECLBK-Task
17, andere CPU0-Tasks und die zweite CPU. Der Test stellt CPU0/Task 7 bereit.
Die Wrapper erzeugen Anfragen an Queue 34 mit Operationen `0x10001`,
`0x10002`, `0x10005`, `0x10007` und `0x10008`. Ihre Parameter werden unverändert
an den ursprünglichen Router `0x60564414` übergeben. Die Dispatcher-Aufrufe,
Ergebnisablage und Rückkehr der Wrapper laufen nativ. RTOS-Queue-Erzeugung,
Zustellung und Antwort sind ausdrücklich modelliert.

Die Shared-Pakete von 128 Bytes werden an genau den überprüften Allokations-
und Free-Aufrufen bereitgestellt und danach sofort aus der Emulatorabbildung
entfernt. Open im geprüften CPU0-Pfad verwendet seine Parameter auf dem Stack.
Andere CPU-/Taskvarianten sind damit nicht freigegeben.

## Seek-Konstanten nicht aus C übernehmen

Die vollständige originale Seek-/Tell-Funktion und ihre Handle-Listenprüfung
laufen auf einem deklarierten registrierten Dateiobjekt. Sie ergeben:

- `0`: relativ zur aktuellen Position;
- `1`: relativ zum Dateiende, mit nichtpositivem Offset;
- `2`: absolute Position, mit nichtnegativem Offset.

Sieben Fälle prüfen Dateiende, Anfang, relative Schritte und Begrenzung an den
Dateirändern. Die übliche C-Zuordnung wäre hier falsch. Das Dateilängenfeld
liegt im geprüften Objekt bei +268, die Position bei +308.

## Nur vollständige, geschlossene und geprüfte Daten auswählen

Der Import öffnet ausschließlich mit `r`. Er prüft die Länge am Dateiende,
setzt die Position absolut auf null, liest genau 1984 Bytes und prüft die Länge
anschließend nochmals. Danach wird die Datei geschlossen und die Bank nativ
validiert. Erst dann darf der verbundene Adapter die gewünschte private ID
über `bank_select` übernehmen. Er reicht dafür denselben Lesepuffer direkt
weiter; kein Host kopiert zwischen Lesen und Auswahl die Daten an eine andere
Bankadresse.

Der Aufrufer stellt einen separaten, korrekt ausgerichteten Staging-Puffer
bereit. Fehler nach gültiger Request-Prüfung löschen dessen Bank-Magic und
liefern keinen verwendbaren Bankzeiger. Ungültige Kapazität, Zeiger-Ausrichtung,
fehlender Pfad oder ein bereits ungelöster Close-Vorgang werden vor Datei-I/O
abgewiesen. Bei einem fehlgeschlagenen Import bleibt die aktive Definition
im verbundenen Test bytegleich erhalten.

## Unklarer Close-Ausgang bleibt ausdrücklich offen

Ein nicht erfolgreich bestätigter Close hinterlässt einen Token im eigenen
Request. Er ist **keine Erlaubnis zum blinden erneuten Schließen**: Auf echter
Hardware könnte der ursprüngliche Vorgang bereits erfolgt sein oder eine
Antwort fehlen. Der Request blockiert einen weiteren Import, bis diese
Situation qualifiziert aufgelöst ist. Das verhindert, dass die Information
über den noch ungeklärten Vorgang überschrieben wird.

Der Test modelliert eine Ablehnung vor Zustellung; dabei bleibt das deklarierte
Dateiobjekt aktiv. Er behauptet weder physische Leckfreiheit in diesem Fall
noch eine implementierte Recovery-/Retry-Prozedur. Die erfolgreiche saubere
Read-only-Close-Strecke läuft dagegen vollständig nativ und löscht die
Handle-Gültigkeit. Dirty-/Schreibmodi und alle Close-Fehlerpfade sind nicht
vollständig qualifiziert.

## Prüfumfang und verbleibende Grenzen

Der isolierte Import prüft gültige, fehlende, zu kurze, zu lange und beschädigte
Dateien, kurze Reads, Größenänderung während des Reads sowie Transportfehler
bei Open, Seek, Read und Close. Vier zusätzliche Request-Gegenproben dürfen
keine Dateianfrage erzeugen.

Der verbundene Lauf verwendet Datei-Wrapper, Router, Bankprüfung, native
Materialisierung/Auswahl, Capture und erste Farbstufe in einem gemeinsamen
Emulatorzustand. Anschließend müssen fünf fehlerhafte Importe die aktive
Auswahl unverändert lassen. Der Schlusszustand enthält absichtlich den
ungeklärten Close-Token; er wird nicht als freigegebenes physisches Handle
ausgegeben.

`C:\OLYLAB\BANK.E1B` ist ein synthetischer kameratypischer Testpfad. Die
originale Buchstabenumrechnung liefert für Volume 0 zwar C, belegt aber allein
nicht dessen physische SD-Zuordnung. Mount-/Taskbereitschaft, echte Medien-I/O,
parallel schreibende Clients, Start-/Reload-Ereignis, Menü und dauerhafte
Kameraspeicherung bleiben offen. Es wird kein Firmware-Update exportiert.

```sh
python3 -m e120_lab.file_access \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/file-access-new.json
python3 -m e120_lab.bank_import \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/bank-import-new
python3 -m e120_lab.bank_import_connected \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/bank-import-connected-new
```
