# Zweiter Kameralauf: 12-Farben-Rezepte wirken, Farbkette läuft auf CPU2

Stand: 24.11.2026. fenykl `main` mit „Muted look“ (12-Farben-Rezepte auf PEN-F-Geometrie)
und „Grain diag“ (fenykl `look-muted`, `d12dd75`). 64-GB-SDXC (exFAT). Fotos, ORFs und Log
lokal unter `generated/camera-runs/run4-recipes-diag/`.

## Farben

Gleiches Motiv (Kunstlicht, WB Sonne, Muted), nach jedem Rezeptwechsel Bildmodus
Natural → Muted:

| Foto | Muted look | Lab-Chroma Mittel | p90 |
|---|---|---|---|
| PB240017 | Stock | 50,6 | 61,6 |
| PB240018 | Test (alle 12 Farben S +300) | 73,5 | 86,8 |
| PB240019 | ClassicChrome | 39,3 | 51,8 |

Die umgebogene 12-Farben-Tabelle (Maske `0x0FFF`) erreicht das Kamera-JPEG. Classic Chrome
ist sichtbar gedämpfter. Ob es ohne Moduswechsel ebenfalls wirkt, wurde nicht getrennt geprüft.

Die ORF-CMIO-P-Slots +0x398/+0x3E0 enthalten auch bei Muted-Aufnahmen die gemeinsame
Natural-Tabelle (`0x605ED848`/`0x605EE41C`). Sie sind kein Nachweis der tatsächlich verwendeten
Modus-Tabelle.

## Körnungs-Diagnose

Die zählenden Stubs hinter den Sprungtabellen-Einträgen liefen fehlerfrei:

| Eintrag | Aufrufe bei zwei Grainy-Film-Fotos |
|---|---|
| Grainy Film I/II Fixed-Chroma-Selektor (`0x60602554`/`5C`) | CPU2: 4, CPU0/1: 0 |
| Kornmischer Selektor 1 (`0x605F9D28`) | 0 |

- Die Farbkonfiguration der Grainy-Film-Kette läuft auf **CPU2**. fenykl-Code-Hooks (Byte-Patch +
  I-Cache auf CPU0) sind dafür ungeeignet; umgebogene Datenzeiger auf Plugin-Code laufen dort
  dagegen nachweislich.
- Der Mischer-Selektor-1-Eintrag wurde bei diesen Fotos **nicht** aufgerufen. Der im Emulator
  untersuchte Mischerweg ist damit nicht der Weg dieser Aufnahmen; er muss neu gesucht werden.

## Korrektur (24.11.2026, später)

Das Log enthält nach den hier zusammengefassten Zeilen die beiden Grainy-Film-Standbilder
(Rec-View bei 294,5 s und 300,5 s, EXIF 19:46:49/55): pro Foto 5 Fixed-Chroma-Aufrufe und
**1 Mischer-Selektor-1-Aufruf auf CPU0**. Die CPU2-Aufrufe davor kamen vom Live-Bild. Der im
Emulator untersuchte Mischerweg ist also der Weg echter Standbilder, und er läuft auf CPU0.
Details und die daraus gebaute Option: [GRAIN-PLUGIN](GRAIN-PLUGIN.md).
