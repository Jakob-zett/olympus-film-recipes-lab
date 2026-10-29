# E120: zusätzlicher Record-Bereich im Modus-Edit

Die [Abfrage-Fortsetzung](RUNTIME-QUERY.md) löst inzwischen `0x1215` nativ
als Bitabfrage auf und verfolgt beide expliziten Bitzustände weiter. Die
frühere Grenze unten bleibt als eigener reproduzierbarer Schritt erhalten.

[Record-Initialisierung](record_domains.py), [Fortsetzungsprobe](edit_domains.py),
[Ergebnisse](evidence/edit-domains.json).

Der in der vorherigen Probe fehlende Record `0x7b62` gehört zu einem weiteren
Stock-Record-Bereich. Die originale Initialisierung lädt dessen Quellzeiger
`0x600b0758` an `0x60076195`; diese Instruktionsbindung wird geprüft.

Der native Parser erkennt dort 453 Records und legt deren Test-RAM-Layout
auf 4.964 Bytes fest. Alle Quell-/Zielbereiche und Record-Identitäten werden
geprüft. Einträge, die mit dem bereits vorhandenen Verzeichnis kollidieren
würden, werden vor der Übernahme abgewiesen. Die bisherigen Deskriptoren
bleiben exakt erhalten. Die Nutzdaten werden aus der Stockdatei kopiert,
nicht aus angenommenen neutralen Werten erzeugt.

Record `0x7b62` ist ein Halbwort mit Stock-Standardbytes `00 00` bei
`0x600b1774`. Seine semantische Bedeutung und mögliche gerätespezifische
Überschreibungen sind weiterhin ungeprüft. Die Fixture behauptet keinen
vollständig gebooteten oder ausgelesenen Kamerazustand.

## Neue Ausführungsgrenze

Ohne den zusätzlichen Bereich reproduziert die Probe die bisherige
Missing-Record-Grenze. Mit ihm erreichen öffentliche Moduswerte 1, 3 und 7
nativ die Abfrage `0x6017f252` mit Code `0x1215`, aufgerufen aus
`0x602aa4b8`. Der ursprüngliche Record bleibt dabei unverändert.

Der nächste Zugriff bei `0x6017f25b` liest das noch nicht qualifizierte
Laufzeitbyte `0xa1c1801d`. Die Probe hält am fehlenden lesbaren Zustand an.
Sie liefert keinen erfundenen Abfragewert und weist der Abfrage noch keine
GUI-, Sensor- oder IPC-Bedeutung zu. Der Post-Edit-Refresh ist weiterhin
nicht erreicht; vollständige Transaktion, Aufnahmezustand und Speicherung
bleiben offen.

```sh
python3 -m e120_lab.edit_domains \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/edit-domains-new.json
```

Nächster Schritt: diese Abfrage und ihren Initialisierungs-/Registrierungsweg
prüfen. Die drei zusätzlichen Rezeptprofile werden durch diese Fixture nicht
angelegt. Keine Kamera, Firmwareausgabe oder dauerhafte Speicherung.
