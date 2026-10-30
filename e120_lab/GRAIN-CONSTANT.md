# E120: geteilte Mischer-Konstante ist kein isolierter Kornregler

[Probe](grain_constant.py), [18 Gegenversuche](evidence/grain-constant.json).
Alle Änderungen entstehen ausschließlich im Host-RAM; keine Firmwaredatei wird
geschrieben. Die zwei experimentellen Zahlenwerte sind keine Rezeptparameter.

Der Mischer-Builder lädt an `0x604acc56` die Konstante 1024. Für Grainy Film I
und II, jeweils in den geprüften Request-Kinds 0 und 3 bei Stufe `0x0100`,
landet sie in drei Blockwörtern: Offset 68, 112 und 152. Der vollständige
164-Byte-Mischerblock ist zwischen diesen vier Stock-Szenarien identisch.
Das macht die beiden ART-Varianten nicht insgesamt identisch; andere Bildstufen
werden von dieser Gleichheit nicht erfasst.

Die Probe ersetzt allein dieses Immediate durch 0 bzw. 512. Der originale
Builder und die originalen Registerschreiber werden anschließend ausgeführt.
Für die Grainy-Film-Fälle erreichen die geänderten Werte beide modellierten
Registerbänke exakt; 16 isolierte Uploadprüfungen bestätigen die Kopie.

Die Änderung bleibt jedoch nicht auf Grainy Film beschränkt: Auch die aktiven
Mischerpfade 4, 5, 6 und 18 verwenden dieselbe Konstante. Selbst die
Default-Konfiguration ändert sich, was bei deaktiviertem Mischer noch keinen
sichtbaren Bildeffekt beweist. **Ein globaler Immediate-Patch wird daher als
unabhängiger profilgebundener Kornregler verworfen.**

Die Werte könnten Mischgewichte oder andere Skalierungen steuern; die konkrete
Pixelbedeutung, Einheiten, Neutralpunkt und Begrenzung sind noch nicht bewiesen.
Insbesondere bedeutet der Versuch mit 0 nicht nachgewiesen „Körnung aus“.
Eine Vorschau darf diese Zahlen deshalb noch nicht als kalibrierte Kornstärke
behandeln. Ein gezielt begrenzter Eingriff braucht zusätzlich die vollständige
Operation, beide Bildeingaben und die tatsächliche Mischfunktion.

```sh
python3 -m e120_lab.grain_constant \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-constant-new.json
```

Die [anschließende Variantenprobe](GRAIN-VARIANTS.md) findet in der späteren
Kind-3-Stufe `0x0101` unterschiedliche Tonkurven für I/II. Der Variantenwechsel
ist deshalb ebenfalls nicht als unabhängiger Kornstärke-/Größenregler belegt.

Die [begrenzte Emulator-Injektion](GRAIN-ISOLATED.md) verändert inzwischen
nur den Selektor-1-Zweig und prüft drei rohe Mischerwörter einschließlich
Pufferwiederverwendung. Dies löst die numerische Isolation in den geprüften
Fällen, nicht die noch unbekannte Bedeutung als Kornstärke.
