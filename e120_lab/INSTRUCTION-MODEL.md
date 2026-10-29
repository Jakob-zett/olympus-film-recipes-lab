# Begrenztes BSCH-Modell für E120

Am 29.10.2026 unabhängig geprüft im originalen
[Panasonic-Handbuch 232A7-012E, XVI-67, PDF-Seite 519](https://mk4-wiki.denkdose.de/_media/artikel/nav_nx/teardown/mn103s.pdf#page=519),
gespiegelt von einem Drittanbieter.

BSCH durchsucht die Quelle rückwärts ab der durch die unteren fünf Zielbits
bestimmten Startposition. Startwert 0 beginnt bei Bit 31. Ein Treffer ergibt
dessen Nummer und Carry 0, kein Treffer ergibt Zielwert 0 und Carry 1. Andere
Statusflags sind undefiniert. Branches können das Ergebnis sofort auswerten;
allgemeine PSW-Lesezugriffe unterliegen einer Verzögerung.

[instructions.py](instructions.py) unterstützt ausschließlich den E120-Befehl
`f6 71` an `0x604be46b` mit unmittelbar folgendem `BCC`. Ort und Bytefolge
werden geprüft; nur Zielregister/Carry/PC ändern sich. Die übrigen Flags bleiben
ohne Bedeutungsbehauptung erhalten. Emulatorbinary und Firmware bleiben unverändert.
Das Modell bestätigt keine tatsächliche Kamerahardware.

Prüfungen: 1.024 Einzelbit/Start-Kombinationen, Rückwärtssuche bei mehreren Bits,
ignorierte höhere Startbits, leere Quelle und ungültige Operanden. Zusätzlich
läuft die native E120-Hilfsfunktion für 34 Bitmaps: leer, voll und jedes einzelne
freie Bit. Stack und gesicherte Register werden geprüft.

Sechs Kontextfälle mit `--native-ids` führen den originalen Kennungsallocator aus.
Aus einer ausdrücklich leeren Bitmap vergibt er `0x801f`, setzt Bit 31 und
verknüpft Kennung, Auftrag und Pool über originale Funktionen. Locks und
Betriebssystemzustand bleiben Testszenarien.

[Native Belege](evidence/grain-context-native-ids.json), [Tests](test_instructions.py).
Ältere Berichte mit modellierter Kennung `0x8000` bleiben historische Belege.
