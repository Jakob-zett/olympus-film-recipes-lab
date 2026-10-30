# E120: Weißabgleichsauswahl und Shifts bis zu den Request-Gains

[Probe](settings_wb.py), [Ergebnisse](evidence/settings-wb.json).

Die native WB-Auswahl, ihre gespeicherten Shiftpaare und die bereits geprüfte
Gain-Berechnung sind jetzt verbunden. Öffentliche Edits aktualisieren die
richtige Quelle; Originalcode kopiert die aktuellen Shifts über Metadaten
in den Job, berechnet Hauptbild- und Thumbnail-Gains und packt diese in den
1.116-Byte-Request. **Die Ausgangs-Gains bleiben synthetische Testdaten.**
AWB-Messung, Kamera-Presets, Sensor-Kanalzuordnung und Pixelwirkung sind nicht
Bestandteil dieser Probe.

## Zwei Arrays und gemeinsame aktuelle Felder

Record `0x84f9` enthält eine Shiftachse, Record `0x9679` die andere. Die
aktuellen Werte stehen jeweils bei Index 0 und sind über Properties 39 und
132 zugänglich. Die nativen Auswahlfunktionen `0x6029d6ee` und `0x6029d70d`
bestimmen die Quell-Properties für die ausgewählte öffentliche WB-Nummer.

| Öffentliche WB-Nummer | Quell-Properties | Index in beiden Records |
|---:|---|---:|
| 0 | 91 / 133 | 1 |
| 6 | 94 / 136 | 10 |
| 8 | 96 / 138 | 13 |
| 7 | 95 / 137 | 11 |
| 1 | 92 / 134 | 2 |
| 3 | 93 / 135 | 6 |
| 18 | 338 / 339 | 19 |
| 17 | 212 / 214 | 15 |
| 13 | 144 / 145 | 14 |
| 14 | 213 / 215 | 16 |
| 15 | 574 / 575 | 17 |
| 16 | 576 / 577 | 18 |
| 9 | keine; Sentinel 2000 / 2000 | – |

Alle 13 Zuordnungen werden mit den originalen Funktionen in beiden
Query-Bit-Fixtures geprüft. Die Nummern erhalten hier keine geratenen
Menü-, Lichtquellen- oder Kelvin-Bezeichnungen. Insbesondere ist eine
numerisch vorhandene Zuordnung noch kein Nachweis ihrer GUI-Verfügbarkeit.

Bei WB-Nummer 9 liefern beide Funktionen den Sentinel 2000. Der originale
Aktualisierer setzt die beiden aktuellen Shifts in der geprüften Fixture auf
null. Daraus folgt nicht, dass bei dieser Auswahl grundsätzlich keine weitere
Weißabgleichsverarbeitung stattfindet.

## Deklarierter Zahlenbereich

Die Firmwareliste bei `0x6038ee84` enthält 15 vorzeichenbehaftete Halbwerte
von **−7 bis +7**. Diese Liste ist jetzt als native Deklaration belegt; sie
ersetzt die frühere bloße Annahme eines Testbereichs. Eine Zuordnung der
Menübeschriftungen oder eine physische Farbeinheit folgt daraus nicht.

## Datenweg

1. Der originale öffentliche Setter verarbeitet Quelle und WB-Auswahl.
   `0x602a081a` lädt das gewählte Quellpaar und schreibt die gemeinsamen
   Properties 39 und 132.
2. Der Abschnitt `0x605115b4..0x605115e0` liest Index 0 beider Records über
   `0x60076b84` und schreibt die Metadaten-Halbwerte bei 18492 und 18494.
3. `0x604e3119..0x604e3135` überträgt deren untere Bytes in die signierten
   Jobparameter `chWBShiftRB` / `chWBShiftGM` bei 5668 und 5669.
4. Der unveränderte Abschnitt `0x60486294..0x6048631d` berechnet mit der
   nativen Routine `0x604bde9d` die beiden Gainvektoren bei Job 12190 / 12198.
5. Der native Packer übernimmt sie nach Request 988 / 996. Die Ergebnisse
   werden gegen eine unabhängige Integer-Rechnung geprüft.

Für die Schritte 2–4 werden lokale Objektzeiger und Stack-Slots ausdrücklich
bereitgestellt. Die jeweils umschließenden Aufnahmefunktionen und ihre
Pfadauswahl laufen nicht vollständig. Die Shifts werden nach der nativen
Metadatenkopie nicht nochmals durch den Testcode in den Job geschrieben.

## Auswahl, Isolation und Gegenproben

Zwei Query-Bit-Szenarien führen jeweils sechs Request-Fälle aus:

- Auswahl 0 übernimmt `(-7, +7)`; Auswahl 1 übernimmt `(2, -3)`.
- Eine Änderung der inaktiven Quelle 91 auf −1 lässt die ausgewählten Shifts
  und den gesamten Request bytegleich.
- Die erneute Auswahl 0 übernimmt `(-1, +7)`; eine aktive Änderung von
  Quelle 133 auf 0 wird unmittelbar zu `(-1, 0)`.
- Auswahl 9 setzt das aktuelle Paar auf `(0, 0)`; die nativen Gains entsprechen
  dann wieder den vorgegebenen Ausgangsvektoren.

Alle vier gespeicherten Testquellen werden auf gegenseitige Unverändertheit
geprüft. Unterschiede zwischen den Requests sind auf die 16 Bytes der beiden
aufgelösten Gainvektoren begrenzt.

Vier weitere Wechsel zwischen bestehenden Bildmodi 1 und 3 lassen die
WB-Auswahl 0 und ihr aktuelles Paar `(-1, 0)` unverändert. Das zeigt für diese
Fälle, dass eine Bildmodusumschaltung allein kein neues WB-Shiftpaar auswählt.
Eigene vollständige Rezeptprofile benötigen daher eine ausdrückliche
WB-Zuordnung; vorhandene globale/presetbezogene Quellen einfach umzuschreiben
würde keine unabhängigen neuen Profile schaffen.

## Grenzen und Reproduktion

Belegt sind 13 native Quellenzuordnungen, zwölf Requests und vier
Bildmoduswechsel. ACTIVE- und gespeicherte Bankdaten bleiben unverändert;
LIVE-/Current-Verhalten ist kein Nachweis nichtflüchtiger Speicherung.
Das enge Semaphor-100-Modell sowie ROM-/Reset-Fixtures bleiben Voraussetzungen.

Die Ausgangsvektoren sind `(512,384,256,256)` und `(384,512,256,256)`.
Sie sind keine gemessenen Kamerawerte. Die Probe behauptet weder vollständige
AWB-/Preset-Emulation noch einen vollständigen Capture-Snapshot, neue
Profilplätze oder sichtbare Fuji-Gleichwertigkeit. Kein Kamerazugriff,
kein Firmwareexport und kein Flash-Vorgang.

```sh
python3 -m e120_lab.settings_wb \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/settings-wb-new.json
```

Die Hashes von Eingaben, Quellen und Emulator stehen im Bericht. Die
[allgemeinen Offline-Tests](evidence/checks-settings-wb.json) sind separat
von den nativen WB-Fällen ausgewiesen.
