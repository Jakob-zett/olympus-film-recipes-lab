# Shortcut-Rückkehr mit gebundener Originalbank

Der gemeinsame Laborkandidat enthält einen eigenen Restore-Koordinator für
Aktion 2. Er verwendet den originalen Shortcut-Core `0x60299225`, Kennung 0,
mit dessen unverändertem C0/16-Vertrag. Das entspricht dem Core-Aufruf im
Original-Wrapper `0x608f8ba2`. Dessen Diagnoseausgabe wird nicht übernommen.
Der Original-Dispatcher löscht sein Shortcut-Flag auch nach einer Ablehnung;
der Koordinator löscht es erst nach erfolgreichem privaten Abschluss.

Die feste Core-Adresse ist nur für den bekannten Empfänger mit VTable
`0x60b9483c` zugelassen. Andere virtuelle Implementierungen werden nicht durch
vermeintlich gleichwertigen Code ersetzt. Der Builder prüft den originalen
VTable-Slot und den zugehörigen Aufruf bytegenau.

## Rückkehrinformation und Bank-0-Sicherung

Das 16-Byte-History-Record enthält ID, Phase, letzten Status und CRC32.

| Phase | Bedeutung |
|---|---|
| 0 | keine Rückkehrinformation |
| 1 | private Vorgeschichte erfasst; native Bankkopie noch nicht bestätigt |
| 3 | Bank-0-Kopie bestätigt und über CRC32 an die Vorgeschichte gebunden |
| 2 | private Rückkehr vorbereitet; Original-Restore noch nicht bestätigt |

Ein zusätzlicher Bereitschaftsgate ersetzt die originale Bank-Save-Callsite
`0x6029ee71` mit identischem C0/12-Rahmen. Nur beim ersten verwalteten Bank-0-
Save, während der frühe Adapter läuft, prüft er nach der tatsächlichen
Originalkopie alle 2056 Wörter zwischen Quell- und Zielblock. Erst bei Gleichheit
berechnet er CRC32 und setzt Phase 3. Die übrigen Bank-Saves laufen unverändert
zum Original. Ein bloßer äußerer Nullstatus darf die Bankkopie nicht bestätigen.

Der frühe Adapter verlangt diese Bestätigung vor seiner Phase-2-Übergabe an
den späten Adapter. Spätere Wechsel und Rückkehr prüfen, ob Bank 0 noch zur
gespeicherten Identität gehört. CRC32 dient der Erkennung unbeabsichtigter
Änderungen; es ist keine kryptografische Authentifizierung.

## Ablauf des Restore-Koordinators

CPU0, aktivierte Interrupts, passender Empfänger, freie Übergabe, bereite Runtime,
Phase-3-History und gesetztes Original-Shortcut-Flag müssen zusammenpassen.
Eine bereits aktive Schreibsperre führt vor jeder Vorbereitung zur Ablehnung.
Danach werden Bankidentität und echte private Prepare-Funktion geprüft. Neue
Aufnahmen bleiben während des Pending-Zustands gesperrt.

Der Original-Core läuft mit Kennung 0. Nur sein belegter Inhibit-Status 1 darf
den vorbereiteten privaten Wechsel abbrechen: aktuelles Rezept und Bank-0-
Identität bleiben erhalten, History geht zurück auf Phase 3, das Shortcut-Flag
bleibt gesetzt. Unbekannte Ergebnisse oder unpassende Daten behalten einen
Fehler-/Pending-Zustand; sie werden nicht als Wiederherstellung ausgegeben.

Beim vorgesehenen Abschluss müssen der gesamte dichte Transferblock und Bank 0
übereinstimmen, ihre Identität passen und der vorhandene native Getter für
Property 41 den Rückkehrwert 0 liefern. Erst dann läuft die private Finish-
Funktion. History und Shortcut-Flag werden danach gelöscht.

Belege: [Bank-Guard](evidence/myset-bank-guard.json),
[gemeinsamer Restore-Lauf](evidence/myset-restore-flow.json),
[248 Regressionstests](evidence/checks-restore-flow.json).

## Beweiskraft und Grenzen

Der Bereich `0x8b64` ist ein dichter Transferblock, nicht die Gesamtheit aller
wirksamen Current-Properties. Weitere Original-Consumer transformieren Werte
oder schreiben Felder außerhalb dieses Bereichs. Vollständiger Blockvergleich
und Property 41 sind daher notwendige Kontrollen dieses Prototyps, aber kein
hinreichender Nachweis einer vollständigen Kamera-/Belichtungsrückkehr.
Insbesondere bleiben semantische Mode-/Variant-/WB-Readbacks und die gesamte
ursprüngliche Erfolgskette zu qualifizieren. Der aktuelle Kandidat bleibt
für das Aufspielen gesperrt.

Der native Test unterscheidet ausdrücklich zwei Arten von Nachweisen:

- Tatsächlicher Original-Inhibit nach der privaten Vorbereitung, gefolgt von
  Cancel: kein vorgetäuschter Core-Erfolg, keine verlorene Rückkehrinformation.
- Separater bedingter Abschluss: der originale Bank-0-Load wird ausgeführt;
  der Rückgabewert 0 des gesamten Cores und die spätere Property-41-Vorbedingung
  werden ausdrücklich als Testzustand vorgegeben. Das ist kein ausgeführter
  vollständiger Original-Restore.

Die Bank-Save-Callsite, Prepare-/Finish-Funktionen und der Vergleich der beiden
Rezept-Payloads sind tatsächlicher nativer Code. Heap, Cache, Record-Service,
serialisierter CPU0-Kontext und anfängliche ROM-Default-Bankdaten bleiben
Laborvoraussetzungen. Live-Reload, Nebenläufigkeit, physische Speicherbelegung,
Wiederherstellung nach einem defekten Start und sichtbarer Bildeffekt sind offen.

```sh
PYTHONPATH=. python3 -m e120_lab.myset_bank_guard --out generated/new-bank-guard
PYTHONPATH=. python3 -m e120_lab.myset_restore_flow \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json \
  --out generated/new-restore-flow
```

Kein Kamerazugriff, kein Firmwareexport und keine Flash-Freigabe.
