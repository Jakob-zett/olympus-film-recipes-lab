# Rezeptbank mit eigener Laufzeit-Lebensdauer

Die Laufzeitverwaltung erhält zwei zusätzliche APIs in
[`preset_runtime.s`](asm/preset_runtime.s): `preset_runtime_install_bank`
und `preset_runtime_choose_owned`. Der Installationsaufruf soll die Definitionen
von einem temporären Leser-/Importpuffer lösen, damit spätere Myset-Aufrufe
eine verlässliche Quelle haben. Es handelt sich um RAM-Lebensdauer; dauerhafte
Speicherung auf der Kamera ist damit nicht implementiert.

## Vertrag

Beide APIs verwenden Frame 64 und `[d2,d3,a2,a3]`.

- Install: a0 zeigt auf einen für die Dauer des Aufrufs unveränderlichen
  E1BK-Puffer, d0 ist seine Länge. Der native Bankprüfer läuft vor einer
  Allokation. Nach Kopieren aller 1984 Bytes wird die eigene Kopie erneut
  geprüft und erst anschließend veröffentlicht.
- Choose-owned: d0 ist die private ID 1..3. Die Verwaltung übernimmt den
  eigenen Bankzeiger unter derselben CPU0-Zustandsabsicherung wie die bisherige
  Auswahl. Ohne installierte Bank wird der Aufruf abgewiesen.
- Ein Runtime-Lebenszyklus erlaubt genau eine Bankinstallation, und nur ohne
  aktive private Auswahl. Ein Austausch unter laufender Auswahl ist nicht
  freigegeben. Stop/Start liefert einen neuen Lebenszyklus.
- Die ältere API mit externem Bankzeiger bleibt vor der Installation verfügbar.
  Danach akzeptiert sie ausschließlich den eigenen Bankzeiger. Dadurch können
  externe Aufrufer nicht unbemerkt andere Definitionen unter denselben IDs wählen.
- Stop entfernt Auswahlreferenz, eigene Bank und beide Owner. Bereits erfasste
  Bild-/Jobkopien müssen ohne diese Objekte weiterverarbeitet werden können.

Wort +12 des 32-Byte-Laufzeitdatensatzes enthält jetzt den eigenen Bankzeiger.
Zustand 5 kennzeichnet eine laufende Installation. Die Bank wird separat über
den originalen Heap angefordert; kein unbekannter Settings-Record wird erweitert.
Der gemeinsame Code wächst auf 7108 Bytes und bleibt vor der bisherigen Registry
bei `0x60663e00`. Abschnittsgrenze und Gates bleiben unverändert.

## Validierung

Die [Runtime-Probe](preset_runtime.py) enthält zusätzliche Fälle für ungültige
CRC vor Allokation, Allokationsfehler, eine absichtliche Eingabeänderung zwischen
erster Prüfung und Kopie, aktive Auswahl, erneute Installation, unabhängige
Auswahl nach Veränderung des Originalpuffers und vollständige Freigabe.
Der [native Lauf](evidence/preset-runtime.json) besteht mit 3.661.084
Instruktionen. Nach Freigabe der Bank und beider Owner werden die zwei bereits
erfassten Bilder weiter durch alle drei Farb-/Korn-Konfigurationsstufen geführt.
Neustart, erneute Installation, Auswahl nach Veränderung des Originalpuffers
und abschließende Freigabe bestehen ebenfalls; null eigene Allokationen bleiben.
Die Run-Grenze bleibt der originale Pufferfehler, kein erfolgreiches JPEG.

Der Heap selbst bleibt im Emulator ein enges Modell an den jeweiligen
Allokations-/Free-Rückkehradressen. Prüfer, Kopie, Veröffentlichung, Auswahl,
Owner-Konstruktoren und -Destruktoren laufen als Firmware-Code. Keine Kamera,
Speicherkarte oder physische Aktualisierung wird angesprochen.

## Weiterer Anschluss

Der [native kombinierte Importaufruf](RUNTIME-BANK-IMPORT.md) liest inzwischen
direkt in die eigene Runtime-Bank. Automatische Medienbereitschaft, Runtime-
Start und ein tatsächliches Kameraereignis als Auslöser fehlen weiterhin. Ebenso fehlen der Myset-Hook und sein eigener
Rückkehrzustand. Einmalige RAM-Installation ersetzt keine Save-/Reload-,
Power-Loss- oder physische Recovery-Qualifizierung.
