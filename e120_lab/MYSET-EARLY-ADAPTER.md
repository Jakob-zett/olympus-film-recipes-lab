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
und 3 abgebildet. Dieser Laboraufruf lehnt Key 56 und fremde Keys ab;
das bedeutet ausdrücklich keine Änderung des vierten Mysets auf der Kamera.
Dessen Stock-Passthrough beziehungsweise private Rückkehr bleibt vor einer
UI-Installation umzusetzen.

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

Der [aktuelle verbundene Bericht](evidence/myset-early-handoff.json) ergänzt
Key/Phasen-Handoff für den [späten Adapter](MYSET-LATE-ADAPTER.md) und belegt für alle
drei Keys:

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
Der spätere Dispatcher, dessen übersprungener Shortcut-Core, vierter Myset,
Rückkehr zur vorherigen privaten Auswahl und Fehler nach früher Stock-Mutation
bleiben offen. Der ursprüngliche UI-Helfer kann Ablehnungen weiterhin hinter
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
