# Private Rückkehrinformation und Wiederherstellung

Der [native Return-Adapter](asm/myset_return_adapter.s) bietet drei getrennte
F0/32-Aufrufe. Er verwendet die echten Runtime-APIs; er ist nicht in Kamera-
oder UI-Callsites allein eingebaut; der gemeinsame
[Restore-Koordinator](MYSET-RESTORE-FLOW.md) verwendet sie inzwischen.

- `save_previous` merkt die aktuell ausgewählte private ID nur bei passendem
  Owner und passendem Slot. Eine vollständig ungebundene Registry ergibt ID 0,
  auch wenn der Destination-Owner noch einen alten Current-Slot enthält.
  Vorhandene gültige History wird nicht überschrieben.
- `prepare_return` bereitet die gemerkte ID über die native Runtime vor.
  Damit ist der Capture-Gate bereits vor der noch anzuschließenden ursprünglichen
  Kamera-Rückkehr aktiv.
- `finish_return` verlangt gültige History, passende Pending-ID und einen
  nativen Bank-Readback von 0. Erst dann fordert es den echten Commit an.
  Die gesamte History einschließlich CRC32 wird nur nach erfolgreicher privater Wiederherstellung gelöscht.

Im gemeinsamen Ablauf bestätigt der Bank-Save-Anschluss die native Bank-0-
Kopie und setzt Phase 3 samt CRC32. `prepare_return` akzeptiert diese Phase
zusätzlich zur älteren isolierten Phase 1. Der UI-Koordinator lässt ausschließlich
Phase 3 zu und prüft die Bankidentität vor Prepare sowie den vollständigen
dichten Transferblock vor Finish. Der isolierte ältere Bericht bleibt seinem
Quellstand zugeordnet und enthält diese neuen Kontrollen nicht.

CPU0, aktivierte Interrupts und ein eigenes Busy-Wort begrenzen die Aufrufe.
Ein abgewiesener Eintritt darf eine fremde Busy-Belegung nicht freigeben.
Die spätere Integration muss alle privaten Runtime-Änderungen serialisieren
und History, Runtime-Stop und Neustart gemeinsam verwalten. Der Adapter ist
keine allgemeine Wiederherstellung nach Firmware- oder Peripheriefehlern.

## Native Prüfung und Grenzen

Der [Bericht](evidence/myset-return-adapter.json) belegt A → B → A, ID 0 nach
vorheriger Nutzung und Unbind, wiederholtes Save/Prepare, fehlende History,
falsche ID, falsche Bank, späteren erfolgreichen Retry und vollständiges
Aufräumen. Unter A und B erfasste Payloads bleiben nach Rückkehr und Runtime-
Stop unverändert. CPU-/IRQ-Abweisung und Busy-Erhalt sind ebenfalls geprüft.

**Die Original-Settings-Rückkehr ist eine ausdrücklich gesetzte Vorbedingung.**
Der Test setzt Property 41 über den originalen Setter auf 0; er führt damit
nicht den vollständigen ursprünglichen Myset-Restore aus. Ein Bank-Readback
allein beweist weder die übrigen Kameraeinstellungen noch erfolgreiche Hardware-
Verarbeitung. Eine echte UI-Bindung, History über Neustarts beziehungsweise
Bankwechsel und allgemeine Fehler-Recovery werden nicht behauptet.

```sh
PYTHONPATH=. python3 -m e120_lab.myset_return_adapter \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json \
  --out generated/new-myset-return
```

Kein Kamerazugriff, kein Firmware-Export und keine Freigabe zum Aufspielen.
