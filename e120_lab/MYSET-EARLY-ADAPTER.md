# Nativer früher Myset-Adapter mit echtem Prepare und Cancel

Der [Assembler-Prototyp](asm/myset_early_adapter.s) bereitet die private
Rezepttransaktion vor, bevor der unveränderte originale Core `0x602991f1`
betreten wird. Er ist separat im Labor verlinkt und noch nicht in den
Kamera-Kandidaten beziehungsweise die UI-Callsite eingebaut.

## Tatsächlicher Aufrufvertrag

Die Callsite `0x6071b125` verwendet `[d2,d3],16`. Der Adapter behält dieses
ABI bei und reserviert zusätzlich 16 eigene lokale Stackbytes. Auch der
Original-Core wird mit `[d2,d3],16` aufgerufen. Die bereits geprüften privaten
Runtime-Funktionen verwenden ihre jeweiligen eigenen Aufrufrahmen.

CPU0 und aktivierte Interrupts werden vor einer privaten Zustandsänderung
geprüft. Ein kurzer lokaler Interruptschutz sichert die Belegung des
Adapter-Busy-Worts. Die Keys 53, 54 und 55 werden auf die privaten IDs 1, 2
und 3 abgebildet. Key 56 bereitet ID 0 (Entbindung) vor. Bei vollständig inaktiver Runtime
und leerer Auswahl läuft er ohne privaten Start direkt über den Original-Core.
Fremde Keys werden abgewiesen; eine private ID 4 existiert nicht.

Falls noch keine Runtime existiert, startet der Adapter sie über den echten
eingebetteten Startaufruf. Danach muss `prepare_owned` erfolgreich sein.
Erst im Zustand 7 wird der Original-Core betreten. Ein Null-Rückgabewert des
Originals bleibt pending; hier findet keine private Veröffentlichung statt.
Nur der belegte originale Inhibit-Rückgabewert 1 löst `finish(cancel)` aus.
Andere Ausgänge beziehungsweise ein fehlgeschlagener Cancel bleiben als
Fehler `0x9ec5` erkennbar.

## Native Nachweise

[myset_early_adapter.py](myset_early_adapter.py) verwendet die echte verlinkte
Runtime, ihre Bank-/Owner-Verwaltung und die wirklichen Capture-Hooks. Prepare,
Finish und der Original-Core werden nicht durch erfolgreiche Rückgabewerte
ersetzt. Die bestehenden Heap-/Cache-/Semaphore-Fixtures bleiben kenntlich.

Der [aktuelle verbundene Bericht](evidence/myset-early-fourth.json) ergänzt
Key/Phasen-Handoff für den [späten Adapter](MYSET-LATE-ADAPTER.md) und belegt für alle
vier Keys:

- echter Pending-Zustand und richtige ID bereits am Original-Core-Eingang;
- unveränderte vorherige Auswahl bis zu diesem Punkt;
- Ablehnung einer neu erfassten Aufnahme während Pending;
- Wiedereintritt auf separatem Stack ohne Beschädigung des äußeren Frames;
- Ausführung des wirklich schreibgesperrten Original-Cores mit Rückgabe 1;
- nativer Cancel mit Erhalt vorheriger Auswahl und ursprünglicher Moduswerte;
- vollständige Wiederherstellung von Stack und gesicherten Registern.

Hinzu kommen unzulässige CPU-/IRQ-Kontexte, fremde Keys, eine schon bestehende
Pending-Transaktion und Start-on-Demand. Nach ausdrücklichem Stop bleiben
keine eigenen Allokationen übrig.

## Offene Grenzen

Der erfolgreiche Original-Myset-Pfad wird nicht ersetzt oder behauptet.
Später Dispatcher und private Rückkehr besitzen separate, begrenzte Proben.
Der vollständige Originalablauf des vierten Mysets sowie Fehler nach früher
Stock-Mutation bleiben offen. Der Bericht enthält noch einen historischen
Limit-Text zum damals fehlenden späten Adapter; dessen aktueller Stand steht
in [MYSET-LATE-ADAPTER.md](MYSET-LATE-ADAPTER.md). Der ursprüngliche UI-Helfer kann Ablehnungen weiterhin hinter
Status null verstecken; der Prototyp ist deshalb nicht als fertiger UI-Hook
freigegeben. Physische Platzierung und Kamera-Task-Synchronisation sind ebenfalls
nicht qualifiziert. Es wurde keine Kamera angesprochen oder Firmware exportiert.

```sh
PYTHONPATH=. python3 -m e120_lab.myset_early_adapter \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json \
  --out generated/new-myset-early-adapter
```
