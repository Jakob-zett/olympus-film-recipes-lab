# E120: öffentlicher Modus-Edit bis zur Abhängigkeitsphase

Die [Record-Domänen-Fortsetzung](EDIT-DOMAINS.md) behebt inzwischen den unten
beschriebenen fehlenden Record aus geprüften Stock-Deklarationen. Die frühere
Probe bleibt als reproduzierbarer Vergleich ohne diesen Bereich erhalten.

[Probe](registered_edit.py), [Ergebnisse](evidence/registered-edit.json).
Keine Kamera oder dauerhafte Speicherung; noch kein abgeschlossener GUI-Edit.

## Native Registrierung und Schreibpräfix

Die originalen Initialisierer bauen zusätzlich zur Typregistry zwei weitere
Verzeichnisse auf: 311 Callback-Deskriptoren und 221 Regel-Deskriptoren.
Alle nativen Hashketten und Quellzeiger werden geprüft. Property 111 verwendet
den Callback-Descriptor `0x6033b32c`; sein Post-Edit-Callback ist `0x602a0cd6`.

Sieben Präfixfälle beginnen am öffentlichen Setter `0x6029c270` und halten
vor der Abhängigkeitsfunktion `0x6029cf11` an. Öffentliche Werte werden nativ
in ihre zusammengesetzten Werte umgewandelt. Der Pfad aktualisiert anschließend
die Current-Records **und** die LIVE-Zellen von Settings 111 und 897.
Die gesamte übrige Test-Payload, einschließlich ACTIVE und Saved, bleibt gleich.

Jedes Präfix erhält einen eigenen Aufrufframe; die danach offene äußere
Transaktion wird nicht als beendet ausgegeben. Der negative Wert 54 wird
auch in diesem Schreibpfad zur Stock-Kombination `(7,0)` umgewandelt. Es
entsteht dadurch kein PEN-F-Profil oder zusätzlicher E120-Modus.

## Abhängigkeiten und aktueller Haltepunkt

Die native Rückwärtszuordnung für Setting 111 liefert 21 Regel-IDs:
428, 317, 9, 91, 133, 870, 47, 48, 49, 571, 56, 172, 112, 241, 102, 815,
821, 818, 824, 60 und 271. Für 897 gibt es in diesem Index keinen eigenen
Eintrag; daraus folgt nicht, dass das Feld generell frei von Abhängigkeiten ist.

Ein zusätzlicher Lauf führt den Edit mit den exakten initialisierten
Firmwaredaten sowie ausdrücklich inaktiven Rekursionszählern weiter. Er
erreicht die Abhängigkeitsphase, fordert dabei aber Record `0x7b62` an, der
im bisher verwendeten Record-Suffix nicht enthalten ist. Die Probe stoppt
vor dessen Fehlerdiagnose bei `0x600760ca` (Code `0x1c005002`). Weder ein
Recordwert noch ein erfolgreiches Callback-Ergebnis wird ergänzt.

Die Stockdatei enthält einen passenden Header-Kandidaten bei `0x600b1770`.
Dieser weitere Record-Bereich muss nativ gelesen und seiner Herkunft zugeordnet
werden, bevor die Fortsetzung belastbar ist. Der Post-Edit-Refresh wurde noch
nicht erreicht; Observer, Aufnahmeparameter und Speicherung bleiben offen.

```sh
python3 -m e120_lab.registered_edit \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/registered-edit-new.json
```
