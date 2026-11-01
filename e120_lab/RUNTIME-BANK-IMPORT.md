# Dateiimport direkt in die eigene Laufzeitbank

`preset_runtime_import_bank` verbindet den vorhandenen lesenden Import mit
der eigenen Bankinstallation in einem Firmware-Aufruf. Die API erwartet in
a0 einen langlebigen `bank_import`-Request mit Pfad, Staging-Puffer, Kapazität
1984 und Close-Token; Caller-Frame 64, `[d2,d3,a2,a3]`.

Die Verwaltung beansprucht Zustand 6 (importing), bevor sie Dateifunktionen
aufruft. Stop und Auswahl sind währenddessen gesperrt. Eine bereits installierte
Bank oder aktive Auswahl weist den Import vor dem ersten Datei-Aufruf ab.
Nach vollständigem Lesen, bestätigtem Schließen und Bankprüfung übernimmt
dieselbe Firmware-Ausführung die Daten in eine eigene geprüfte Kopie.
Zwischen Lesen und Installation kopiert kein Python-Code die Daten um.

## Lebensdauer und Fehler

Request und Staging gehören weiterhin dem Aufrufer. Nach erfolgreichem Import
ist der Close-Token null, und die private Bank ist vom Lesepuffer unabhängig.
Bei unklarem Close-Ausgang bleibt der Token im Request erhalten. Derselbe
Request erlaubt keine weitere Dateioperation, bis sein Ausgang geklärt ist.
Der Aufrufer muss Request/Staging entsprechend lange behalten; Runtime-Stop
löscht diesen fremden Token nicht und versucht kein blindes erneutes Schließen.

Dies ist noch kein automatisch ausgelöstes Boot-/Myset-Laden und keine
dauerhafte Speicherung. Die physische Zuordnung des modellierten C:-Pfades
zu einer Kamera-Speicherkarte bleibt offen.

## Prüfung

[`runtime_bank_import.py`](runtime_bank_import.py) verbindet Original-Wrapper,
FILECLBK-Router, Importadapter, Runtime-Besitz, Auswahl, Capture und die drei
Farb-/Korn-Konfigurationsstufen in einem Zustand. Dateiinhalt/Öffnen und
RTOS-Zustellung bleiben deklarierte Modelle.

Der Test entfernt vor der Auswahl den Staging-Puffer vollständig und vor
der Jobverarbeitung zusätzlich die private Bank und beide Owner. Er prüft
fehlende Datei, CRC, kurzen Read, wachsende Datei, Allokationsfehler nach
bestätigtem Close, Reentry während Datei-I/O und den unklaren Close-Ausgang.
Der [Gesamtlauf](evidence/runtime-bank-import.json) besteht mit 1.534.055
nativen Instruktionen. Die fünf sauberen Fehlerfälle, der erfolgreiche Import,
alle drei Konfigurationsstufen nach Freigabe der Ursprungsobjekte sowie der
bewusst ungelöste Close-Fall sind geprüft. Null runtime-eigene Allokationen
bleiben; der externe Close-Token/Handle wird getrennt als ungeklärt geführt.

Die Legacy-Codeblöcke sind nicht ausführbar. Nach Fixture-Aufbau bleibt nur
Main bis `0x60664000` verfügbar, zuzüglich exakt benannter FilePeer-Regionen.
Das macht versteckte Abhängigkeiten von späteren Abschnitten sichtbar und
reduziert die pro Emulationsschritt übertragene Datenmenge. Es ist kein
Nachweis eines vollständigen Kaltstarts oder der physischen Ladeabfolge.

```sh
PYTHONPATH=. python3 -m e120_lab.runtime_bank_import \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-runtime-bank-import
```

Kein Kamerazugriff, kein physischer Dateizugriff, kein Firmware-Export.
Erfolgreiche JPEG-Ausgabe, Kamera-Task-/Myset-Ereignis, dauerhafter Save/Reload
sowie Platzierungs-/Recovery-Freigabe bleiben offen.
