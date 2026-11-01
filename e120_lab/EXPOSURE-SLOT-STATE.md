# Originale Belichtungszustände unter korrigierter Multiplikation

Die [getrennte Simulatorqualifikation](MULQU-QUALIFICATION.md) war nötig, um
den originalen Initialisierer `0x605a1ed7` korrekt zu prüfen. Mit dem alten
Simulator ist dessen vermeintlicher Schreibbereich ein Rechenartefakt und
keine gültige Firmwarestruktur.

[exposure_slot_state.py](exposure_slot_state.py) leitet den erwarteten
Schreibbereich aus zwei 196-Byte-Blöcken ab. In jedem Block liegen zwei
88-Byte-Einträge und zwei kleine Abschlussfelder. Die Struktur endet genau
vor dem Modulzeiger `0x618a8028`, den Originalcode auf `0x618a7ea0` setzt.
140 beschriebene Bytes werden in zwei unterschiedlichen Ausgangsfüllungen
geprüft. Unbekannte Lücken bleiben ungemappt. Vier Getter-/Match-Fälle
verändern die Daten nicht; ein aktivierter Slot mit fehlendem Eingabepuffer
erzeugt den erwarteten Lesefehler. [Nachweis](evidence/exposure-slots-qualified.json).

Im verbundenen Myset-Vorstufenlauf wird diese echte Initialisierung vor dem
Originalaufruf ausgeführt. Der erste begrenzte Versuch erreichte danach einen
noch ungemappten Ausgabebereich. Die zweite Fortsetzung stellt ausschließlich
die drei belegten Ausgabeziele von 64, 58 und 16 Bytes bereit. Sie sind zunächst
nur beschreibbar; erst nach Rückkehr der jeweiligen originalen Kopierfunktion
werden exakter Inhalt und Aufrufrahmen geprüft und Leserechte freigegeben.
Es wird kein berechnetes Ergebnis durch Python erfunden.

Der [zweite verbundene Versuch](evidence/myset-qualified-outputs.json) bestätigt
alle drei Kopien, stoppt aber danach bei `0x6059cfaf`. Der vollständige
Vorstufenaufruf ist weiterhin nicht zurückgekehrt. Die zwei geplanten
Fortsetzungsversuche reichen deshalb nicht zur Myset-Abnahme. Ein weiterer
Zustandsnachbau benötigt eine neue, konkrete Integrationsentscheidung.

```sh
PYTHONPATH=. python3 -m e120_lab.engine_requalification \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json \
  --mode myset-outputs --out generated/new-myset-outputs
```

Dies qualifiziert weder aktuelle Kamera-/Objektivdaten noch den vollständigen
Task-, Myset-, Aufnahme- oder Pixelablauf. Kein Kamerazugriff und kein Flash.
