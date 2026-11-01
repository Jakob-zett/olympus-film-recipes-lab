# Getrennte Prüfung der vorzeichenlosen Multiplikation

Der bisherige GNU-Simulator erweitert die 8- und 16-Bit-Immediate-Operanden
von `MULQU` mit `EXTEND8` bzw. `EXTEND16`. Seine eigenen Quellkommentare
beschreiben dagegen eine Nullerweiterung. Im originalen E120-Initialisierer
bei `0x605a1ed7` führt die Konstante `0xc4` dadurch zu einer Schrittweite von
−60 statt 196 Bytes. Die zwei vorgesehenen 196-Byte-Blöcke enden genau am
folgenden Modulzeiger `0x618a8028`; die alte Berechnung schreibt vor den Block.

[`mulqu_engine.py`](mulqu_engine.py) baut einen getrennten Vergleichssimulator
aus gehashten lokalen GNU-Builddateien. Genau die beiden unsigned Ausdrücke
werden korrigiert. Originalquelle, Standardbinary und `libsim.a` bleiben
unverändert. Der vorhandene Runner wird mit dem neuen Semantikobjekt und den
gleichen MN103-Architekturflags verbunden. Das ist eine begründete Korrektur
des Modells, kein Messnachweis auf dem Kameraprozessor.

Die [47 Mikroproben](evidence/mulqu-qualification.json) prüfen Nullwerte,
Grenzwerte, hohe Operanden, unteres/oberes Ergebniswort und N/Z-Flags.
Zwei signed Gegenproben erhalten ihre bisherige Bedeutung. Eine weitere
Probe kombiniert Multiplikation und Addition der originalen Tabellenbasis.
Die korrigierte Engine besteht alle Fälle; die bisherige weicht in 16 Fällen
von der jeweils erwarteten Rechnung ab.

Der [originale Slot-Initialisierer](evidence/exposure-slots-qualified.json)
läuft danach mit zwei unterschiedlichen Ausgangsfüllungen durch. Die 140
geschriebenen Bytes werden gegen die unabhängig aus den Originalschleifen
abgeleitete Struktur geprüft. Unbeschriebene Lücken bleiben ungemappt.
Vier Getter-/Match-Fälle sind unverändernd; ein aktiver Slot mit fehlenden
Eingabedaten erzeugt weiterhin einen echten Speicherfehler.

Die [vier Baseline-Varianten samt gebundenem Kornbild](evidence/baseline-seed-qualified.json)
bestehen auch mit der korrigierten Engine. Damit sind genau diese Läufe erneut
qualifiziert. Andere historische Berichte werden weder pauschal verworfen
noch automatisch als erneut geprüft behandelt. Statische Bytefunde sind keine
Belege dafür, dass eine problematische Instruktion tatsächlich ausgeführt wurde.

```sh
PYTHONPATH=. python3 -m e120_lab.mulqu_engine \
  --out generated/mulqu-engine/penf-mn103-corrected
PYTHONPATH=. python3 -m e120_lab.engine_requalification \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json \
  --mode baseline --out generated/new-qualified-baseline
```

Der alternative Builder setzt den vorhandenen gehashten GNU-Build voraus.
Abweichende generierte Quellen werden abgewiesen. GNU-Quellen und daraus
gebautes Binary behalten ihre ursprünglichen Lizenzbedingungen; sie werden
nicht als MIT-Firmwarebestandteil oder als Kamera-Update ausgegeben.
