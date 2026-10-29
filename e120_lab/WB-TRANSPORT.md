# E120: Weißabgleich vor dem Request-Packer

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
