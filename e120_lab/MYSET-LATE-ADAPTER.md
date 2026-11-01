# Später Myset-Abschluss unter explizitem Handoff-Vertrag

Der [native Prototyp](asm/myset_late_adapter.s) verbindet einen vorbereiteten
privaten Wechsel mit dem Original-Dispatcher `0x6077cd34`. Der separate
Laboraufruf verwendet F0/64; er ist kein direkt installierbarer Ersatz für
dessen ursprüngliches 00/8-ABI.

Das gemeinsame frühe Handoff enthält Busy, Key, Phase und letzten späten
Status. Phase 1 bedeutet, dass der Original-Core noch ausgeführt wird.
Nur dessen Null-Rückweg setzt im frühen Adapter Phase 2. Diese Markierung ist
kein Hardware-/JPEG-Erfolgsnachweis. Ein tatsächlicher Inhibit-Abbruch löscht
Key und Phase; unbekannte Ausgänge bleiben als Fehlerphase sichtbar.

## Geprüfter später Pfad

Die [native Probe](evidence/myset-late-fourth.json) setzt das erfolgreiche
frühe Handoff ausdrücklich als Testvorbedingung. Sie behauptet keinen
vollständigen erfolgreichen frühen Myset-Abruf. Danach führt sie den wirklichen
späten Shortcut-Pfad mit bereits gesetztem Shortcut-Flag aus: Die Original-
Firmware überspringt dabei ihren Core. Lediglich Diagnoseausgabe wird weggelassen.

Vor diesem Aufruf müssen CPU, Interruptzustand, Key, Phase, Runtime-Pending-ID
und Schreibfreigabe stimmen. Nach dem Original-Return muss der ursprüngliche
Getter für Property 41 die erwartete Bank liefern. Erst danach wird die echte
Runtime-Finish-Funktion zur Veröffentlichung aufgerufen. Bank-Readback allein
wird ausdrücklich nicht als vollständiger Original-/Peripherie-Erfolg gewertet.

Die Probe belegt:

- Phase 1, fremde Keys, ununterstützte Aktionen und Schreibsperre erreichen
  den Original-Dispatcher nicht.
- Ein falscher Bank-Readback nach dessen echtem Rückweg erhält Pending und
  die vorherige Auswahl.
- Passender Readback aktiviert den vorbereiteten Block über die echte Runtime.
- Ein weiterer identischer Abschluss kann das verbrauchte Handoff nicht erneut
  verwenden.
- Bereits unter A erfasste Daten und ein nach dem Commit unter B erfasstes
  Bild behalten ihre getrennten Payloads, auch nach Runtime-Stop.

## Offene Integration

Der normale späte Core und die Shortcut-Rückkehr sind in dieser Probe nicht
qualifiziert. Aktion 2 wird deshalb noch abgewiesen. Key 56 entbindet im geprüften Shortcut-Zweig die private Auswahl, erhält
Original-Moduswerte und bestehende Bildkopien. Bei inaktiver Runtime erfolgt
der Originalaufruf ohne Allokation. Der gesamte normale vierte Myset-Abruf
ist damit noch nicht qualifiziert. Original-Settings-Restore,
frühe Teilfehler, tatsächliche UI-Ereignisbindung, Thread-Synchronisation und
physische Platzierung bleiben zu klären. Kein Kamera-Hook wurde installiert.

```sh
PYTHONPATH=. python3 -m e120_lab.myset_late_adapter \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json \
  --out generated/new-myset-late-adapter
```


## Korrigierter Fehler im normalen Zweig

Die frühere Aktion-0-Formel `key-52` war kein korrekter allgemeiner Readback:
Der normale Core stellt den vorherigen Property-41-Wert wieder her. Der
[Normal-Apply-Wrapper](MYSET-NORMAL-APPLY.md) liest diesen Wert vor dem Core,
erfasst dessen echte Inhibit-Ablehnung und prüft zusätzlich den dichten
Zielbankblock. Bei Ablehnung wird der bereits frühe Pending-Zustand erhalten;
eine ursprüngliche Teiländerung wird nicht als rückgängig ausgegeben.

Die ältere positive Probe oben gilt weiterhin nur für den übersprungenen
Shortcut-Core bei Aktion 1. Aktuelle Normal- und Restore-Nachweise haben eigene,
explizit begrenzte Testbedingungen.
