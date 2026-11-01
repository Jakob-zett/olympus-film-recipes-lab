# Verbundener Myset-Lauf mit begrenzten Dienstmodellen

Der [aktuelle Lauf](evidence/myset-services.json) verbindet den originalen
Myset-Vorstufenaufruf mit dem nachgewiesenen Display-Handler. Er ist weiterhin
kein vollständiger Kamera- oder UI-Ablauf. Der Originalaufruf kehrt noch nicht
zurück; der aktuelle Halt liegt beim indirekten Schreiben nach `0xa1c468f2`
bei `0x6004261c`.

## Was tatsächlich ausgeführt wird

Der Display-Aufruf wird nur an der beobachteten Callsite mit Ziel `0x92`,
Kommando `0x1b`, korrekt gebundenem Stack-Payload und Modus 1 oder 2 angenommen.
Der Original-Dispatcher, vollständige Farbmodus-Handler und Original-
Antwortaufbau laufen im selben Emulatorzustand auf einem separaten Stack.
Die Antwort muss denselben Payload-Pointer und den deklarierten Sender-Token
enthalten. Erst dann wird ihr Status an den ursprünglichen Aufrufer übergeben.
Payload und suspendierter Aufruferframe bleiben unverändert.

Ein Defekt des nativen Empfängerlaufs erzeugt keine erfolgreiche Rückgabe.
Andere Ziele, Kommandos, Aufrufer, Pointer, Modi und Wiedereintritt werden
abgewiesen. Die Tests prüfen diese Gegenfälle ausdrücklich.

## Ausdrückliche Modellgrenzen

| Bereich | Native Ausführung | Verbleibende Annahme |
| --- | --- | --- |
| Display | Dispatch, Handler, Register-Schreibfolge und Antwortpaket | Zugelassene Task-Vorfilter, aktives Display, Format 16, Ersatz-RAM für Register; RPC-Transport und Journal modelliert |
| Eingabequeue 6 | Originaler Leer-Rückweg und danach der ursprüngliche Aufrufer | Keine weiteren Eingaben; nur nichtblockierender Poll mit Kapazität 12 und initialer Empfangslänge null |
| Benachrichtigungen | Originalinitialisierung der 300 Einträge, echter Publisher und FIFO-Daten | Semaphore 51 konfliktfrei; Event-Kontext als explizite Aufrufereingabe null; keine nachgewiesene UI-Verarbeitung der Events |
| Ladeanforderung des Blitzmoduls | Originaler Befehl `0x100`, dessen Prädikat und Rückweg | Software-Ladeauftrag zuvor durch Original-Reset inaktiv; Semaphore 70 konfliktfrei; kein physischer Ladezustand behauptet |

Der Poll liefert den originalen Leerwert `-1` bei weiterhin null empfangenen
Bytes. Er behauptet keine erfolgreiche Nachrichtenannahme. Ein blockierender
Poll, andere Parameter oder eine nicht ausdrücklich leere Queue werden nicht
auf diese Weise behandelt.

Die Benachrichtigung `0x04020060` wird tatsächlich in den Original-Ring
geschrieben und bleibt im Bericht sichtbar. Sie wird nicht zugunsten eines
scheinbar fertigen Myset-Aufrufs verworfen. Zwei getrennte Publisher-Proben
prüfen auch einen nichtnull Event-Kontext und erhalten ihn unverändert.

Der Blitz-Gegenfall ist wesentlich: Bei anfänglich aktivem Softwareauftrag
erreicht Originalcode den Send-Dienst und wartet weiter. Diese Variante wird
nicht bestätigt oder als abgeschlossen ausgegeben. Ein Softwareflag null ist
kein Nachweis einer physisch abgeschlossenen Ladeoperation.

## Neue RAM-Ausgaben ohne erfundene Eingaben

[`native_first_write.py`](native_first_write.py) kann ausschließlich einen
fehlgeschlagenen, unveränderten absoluten Original-MOV in den bereits nativ
belegten ersten RAM-Bereich zulassen. Adresse, Opcode, Quellregister, Breite,
Ausrichtung und fehlende bestehende Abbildung müssen stimmen. Danach wird
genau dieser Befehl ausgeführt; erst nach Prüfung der geschriebenen Bytes
wird der Bereich lesbar.

Unbekannte Reads, indirekte Stores, MMIO, bestehende Read-only-Bereiche und
Adressen außerhalb dieses Bereichs bleiben gesperrt. Im verbundenen Lauf
werden auf diese Weise lediglich zwei Halbwörter definiert. Der aktuelle
indirekte Zugriff wird ausdrücklich nicht übernommen.

## Reproduktion und nächster Schritt

```sh
PYTHONPATH=. python3 -m e120_lab.engine_requalification \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json \
  --mode myset-inactive-charge --out generated/new-myset-services
```

Der nächste Eingriff muss den konkreten Objekt-/Settervertrag des verbleibenden
Zugriffs belegen. Die Ausgaberegel wird dafür nicht pauschal auf indirekte
Speicherzugriffe erweitert. Vollständiger Rücklauf, Original-Settings-Readback,
die vier Myset-/Shortcut-Fälle und die automatische Rezeptbindung bleiben offen.
Keine Kamera wurde angesprochen und kein Updatecontainer exportiert.
