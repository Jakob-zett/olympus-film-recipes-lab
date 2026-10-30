# E120: Weißabgleich vor dem Request-Packer

Die [neuere Settings-Anbindung](SETTINGS-WB.md) verbindet die nativen
WB-Quellen und öffentlichen Edits mit dieser Berechnung. Sie belegt auch die
Firmwareliste −7 bis +7; AWB-Ausgangsgains und vollständige Pfadauswahl bleiben offen.

## Erweiterung: native Shift-Berechnung

[wb_shift.py](wb_shift.py) führt jetzt den originalen Caller-Ausschnitt
`0x60486294..0x6048631d` samt Berechnung `0x604bde9d` aus. 75 Fälle prüfen
drei Grundvektoren und ein 5×5-Raster beider Shifts. Hauptbild und Thumbnail
werden getrennt berechnet; danach übernimmt der native Packer exakt die
resultierenden Vektoren. [Prüfbericht](evidence/wb-shift.json).

Die Probe wählt ausdrücklich den Pfad ohne Live-Guide, mit Metadaten-Modus 2
und ohne ART-Zusatzmodifikatoren. Basis-Gains sind synthetische Eingaben;
AWB-Schätzung, Kamera-Presets und das Ermitteln dieser Ausgangswerte fehlen.
Das Raster −7/−1/0/1/7 ist ein Testbereich, kein neu bestätigter Menüvertrag.

Die originalen Konstanten −2/100/2/100 erzeugen entgegengesetzte RB-Anpassungen
der ersten zwei Vektorelemente sowie eine gleichgerichtete GM-Anpassung.
Normalisierung, ganzzahlige Zwischenschritte und Rückskalierung verwenden den
kleineren der beiden letzten Elemente; diese letzten Elemente bleiben erhalten.
Bei beiden Shifts 0 wird der Quellvektor unverändert kopiert. Eine unabhängige
Integer-Rechnung wird für jeden Fall gegen die native Ausgabe geprüft.

Beispiel mit synthetischem Ausgangsvektor `(512,384,256,256)`:

| RB | GM | Berechneter Vektor |
| ---: | ---: | --- |
| 0 | 0 | 512, 384, 256, 256 |
| 1 | 0 | 522, 376, 256, 256 |
| 0 | 1 | 500, 376, 256, 256 |

Diese Zahlen sind keine Kelvin-, Farbtemperatur- oder Belichtungsangaben.
Physische Kanalzuordnung, sichtbare Farbwirkung und Speicherung bleiben offen.
Die Testfunktion weist Nullnenner, unpassende Vektorlängen, nicht geprüfte
Shiftwerte und normalisierte Verhältnisse mit möglichem Zwischenüberlauf zurück.

```sh
python3 -m e120_lab.wb_shift \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/wb-shift-new.json
```

## Frühere reine Transportprüfung

[Probe](wb_transport.py), [Belege](evidence/wb-transport.json).

Die originalen Diagnosebezeichnungen und Ladeinstruktionen identifizieren:

| Feld | Offset im Parameterobjekt |
| --- | ---: |
| `ausWBGain[0…3]` | 4942 |
| `ausWBGainThumb[0…3]` | 4950 |
| `ausWBGain5300K[0…3]` | 4958 |
| `ausWBGain7500K[0…3]` | 4966 |
| `chWBShiftRB` / `chWBShiftGM` | 5668 / 5669 |

Der native Packer übernimmt jedoch für die aktuellen Gains eigene Jobfelder:

| Quelle im Job | Ziel im Request |
| --- | ---: |
| Berechneter Vektor bei 12190 | 988 |
| Berechneter Thumbnail-Vektor bei 12198 | 996 |
| Parameterobjekt + 4958 | 1004 |
| Parameterobjekt + 4966 | 1012 |

Jeder Vektor besteht aus vier Halbworten. Vier unterschiedliche Markervektoren
belegen diese Kopien. Eine Gegenprobe verändert nur die ursprünglichen
Gainfelder sowie beide Shifts und lässt die berechneten Jobvektoren bestehen:
Der gesamte Request bleibt unverändert. Das ist eine Eigenschaft des isolierten
Packers, keine Aussage, dass die Kamera WB-Shift ignoriert.

Für einen Rezeptregler müssen wir daher die vorgelagerte Berechnung und deren
Auswahl zwischen AWB, Presets und individuellem Weißabgleich erschließen.
Ein bloßes Beschreiben von Shiftbytes im bereits vorbereiteten Auftrag reicht
nicht. Kanalreihenfolge, Skalierung und gültige Menüwerte sind weiterhin offen.
Die Marker sind keine fotografischen Weißabgleichswerte.

```sh
python3 -m e120_lab.wb_transport \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/wb-transport-new.json
```
