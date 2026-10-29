# E120: Abfrage 0x1215 und ihre Rolle im Modus-Edit

Die [Reset-Fortsetzung](EDIT-RESET.md) initialisiert inzwischen die unten
fehlenden Felder durch Originalcode und vollständiger erschlossene Default-
Records. Der ältere Zwei-Zustands-Test bleibt als Vergleich erhalten.

[Native Abfrageprobe](runtime_query.py), [60 Fälle](evidence/runtime-query.json),
[Edit-Fortsetzung](query_edit.py), [zwei Zustände](evidence/query-edit.json).

Die zuvor offene Abfrage `0x6017f252` mit Code `0x1215` ist für die geprüften
Eingaben nun ohne Antwort-Stub ausgeführt. Der originale Decoder findet sie
in Gruppe 1, Eintrag 9 der Stock-Tabelle. Er liest das Flagwort bei
`0xa1c1802c`; das Ergebnis entspricht Bit 9. Eine Bedeutung wie Kamera-,
Sensor- oder Menüstatus wird dem Bit dadurch noch nicht zugewiesen.

60 Fälle kombinieren vier untersuchte Tabellenpositionen, drei Werte des
vorher fehlenden Gate-Bytes und fünf Flagwörter. Die vier Tabellenzeiger stammen
aus den originalen initialisierten Daten und zeigen hier auf dieselbe Tabelle.
Das Gate-Byte verändert das Ergebnis dieser konkreten Abfrage nicht. Andere
Bits des Flagworts werden anhand von Einzelbit- und Gegenmasken abgegrenzt.
Diese Aussagen gelten nicht automatisch für andere Abfragecodes oder
Tabellenselektoren.

## Fortsetzung mit expliziten Laufzeitzuständen

Mit Bit 9 gleich 0 bzw. 1 wird der öffentliche Modus-Edit für Wert 1 weiter
ausgeführt. Die Abfrage selbst läuft nativ, ihre Antwort wird nicht gesetzt.
Beide Varianten überschreiten die frühere Abfragegrenze und halten anschließend
an unterschiedlichen fehlenden Daten:

| Bit 9 als Testeingabe | Native Lesestelle | Fehlendes Laufzeitfeld |
| ---: | --- | --- |
| 0 | `0x602b4f2a` | Byte bei `0x61869538` |
| 1 | `0x602b4fa8` | Halbwort bei `0x618696fc` |

Diese Zustände sind keine Beobachtungen der angeschlossenen Kamera. Die
Fortsetzung zeigt, dass beide Antworten relevant unterschiedliche Logik
auslösen. Die neuen Felder bleiben ungemappt; Initialisierung und Besitzer
müssen vor weiterer Ausführung geprüft werden. Refresh-Callback, abgeschlossener
Edit, Aufnahmeparameter und neue Profile sind weiterhin nicht nachgewiesen.

```sh
python3 -m e120_lab.runtime_query \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/runtime-query-new.json
python3 -m e120_lab.query_edit \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/query-edit-new.json
```

Keine Kamera, Firmwareausgabe oder dauerhafte Speicherung.
