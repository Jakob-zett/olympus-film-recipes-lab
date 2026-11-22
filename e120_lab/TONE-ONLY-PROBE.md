# E120 Tonwertprobe für den späteren Kameratest

Am 22. November 2026 wurde eine einzelne Änderung an der Tonkurve der
verifizierten E120-Firmware 1.4 im Emulator geprüft. Sie hebt die Mitteltöne
an. Der Tabellenwert bei Index 128 steigt von 510 auf 541 auf der
10-Bit-Skala. Die Kurve bleibt monoton und behält Schwarz- und Weißpunkt.
Die Änderung betrifft 263 Bytes einer vorhandenen 512-Byte-Tabelle. Sie
benötigt keine neuen Funktionen, Betriebsarten oder Speicherbereiche.

## Ergebnis im Emulator

Der Test durchläuft die originalen Routinen für Request, Bildkonfiguration
und Übertragung der Tabellenwerte in die beiden modellierten ISP-Bänke.
Er vergleicht Stock und Änderung in 23 Konfigurationen und jeweils zwei
Bänken. Die Eingangsdaten sind definierte Testfälle. Getestet wurden
die internen Modi 1 bis 5, zwei Quellformatklassen und zwei Varianten.

- In acht Bankvergleichen des internen Modus 3 mit Toneingang 0 werden
  alle 256 Werte der angepassten Kurve exakt übertragen. 248 Werte ändern sich.
- Die 38 übrigen Bankvergleiche stimmen bytegenau überein. Darunter fallen
  andere Modi und drei zusätzliche Toneingänge desselben Modus.
- In den positiven Fällen stimmen die übrigen LUT-Daten, Farbkoeffizienten,
  Konfiguration und der geprüfte Aufrufzustand mit Stock überein.

Die Tests verwenden modellierte Registerbänke, modellierte Ressourcensperren
und einen leeren LUT-Cache. JPEG-Wirkung, Verhalten beim Kamerastart und
Zuordnung des internen Modus 3 zum sichtbaren Menüeintrag bleiben offen.
Die veränderte Tabelle existiert nur während des Testlaufs im Arbeitsspeicher.
Der Lauf speichert ausschließlich Messdaten und Prüfsummen als JSON.
Der umfangreichere Myset-Kandidat bleibt ein eigener Entwicklungsstand.
[Versuchsbericht](evidence/tone-only-probe.json) · [Code](tone_only_probe.py)

## Folgerungen für Farbe, Bedienung und Korn

Die E-M10 Mark I zeigt einen Farbeditor am ART-Wählrad und zusätzliche
Bildmodi mit eigenen Tonkurven. Für den ersten E120-Test genügt der
vorhandene Modus. Für spätere Auswahl und Speicherung bleibt die vorhandene
Myset-Struktur sinnvoll. Der Editor der Mark I liefert eine Bedienvorlage,
während dessen konkrete Daten und Adressen zur Modellversion E113 gehören.
[Mark-I-Projekt](https://github.com/Meghnus/om10mi-mods/blob/a73028a8cc38d581e0279c0890811d68e8a8ca0b/README.md)

Für Körnung hat E120 bereits einen nativen Weg mit Textur, Puffern und
Mischparametern. Labormessungen der Konfiguration und eine arithmetische
Desktop-Gegenprobe decken den Erhalt von Cb und Cr ab. Der nächste
aussagekräftige Nachweis wäre ein Bildausschnitt am Ende des E120-Bildpfads,
bei dem sich mit aktivem Korn die Helligkeitstextur ändert und die
Farbkanäle erhalten bleiben. Der vorhandene CPU-Emulator führt die
ISP-Pixelrechnung nicht aus. Caduceus liefert mit seiner CPU-Körnung eine
zweite Möglichkeit, falls sich der native Weg nicht bis zum JPEG belegen
lässt. Dafür müsste E120 den tatsächlichen Bildpuffer mit geklärtem Format,
CPU-Zugriff, Cache-Verhalten und Lebensdauer bereitstellen.
[E120-Kornpuffer](GRAIN-NATIVE-BUFFERS.md) · [Farbkörnung](GRAIN-COLOR.md) ·
[E-P7-Vergleich](CADUCEUS-UPDATE-2026-11-22.md)

## Voraussetzung für einen Bildvergleich auf der Kamera

Maßgeblich ist die Gehäuseversion im Kameramenü unter Einstellungen →
Firmware. Die bisherige Menüangabe ist 1.2 und die Probe ist an 1.4
gebunden. OM führt 1.4 für die Mark II und dokumentiert die Aktualisierung
auf eine neuere Originalversion über OM Workspace. Ein E120-Ladeweg für
die modifizierte Variante und der Rückweg zur Originalfirmware sind separat
zu belegen. Der frühere MTP-Gerätecheck bestätigt die USB-Verbindung.
[Handbuch, S. 98](https://download.omsystem.com/pages/inst/em10m2/manual_em10m2_ENU.pdf#page=98) ·
[OM-Firmwareübersicht](https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/firm/e1/) ·
[USB-Basisprüfung](USB-BASELINE.md) · [Ausstehende Voraussetzungen](E120-CAMERA-TEST-PLAN.md)

Sobald der passende Modus, Ladeweg und Rückweg belegt sind, können wir
dasselbe Kamera-RAW mit identischen Einstellungen zweimal kameraintern
entwickeln und die JPEG-Mitteltöne vergleichen. Diese Vergleichsmethode
hält Szene und Belichtung konstant. Sie setzt voraus, dass der betreffende
Bildmodus im E120-RAW-Entwicklungsweg dieselbe Tabelle verwendet. Ein
Aufnahmevergleich soll anschließend bestätigen, dass der Effekt auch
direkt beim Fotografieren ankommt.
[Handbuch zur RAW-Entwicklung, S. 95](https://download.omsystem.com/pages/inst/em10m2/manual_em10m2_ENU.pdf#page=95)

## Reproduktion

```sh
python3 -m e120_lab.tone_only_probe \
  --main /path/to/decoded/e120-main.bin \
  --engine /path/to/penf-mn103 \
  --out generated/tone-only-probe.json
```

Die Probe prüft die Hashes der dekodierten Firmware und des unveränderten
Emulators. Ausgaben gehen in eine neue JSON-Datei.
