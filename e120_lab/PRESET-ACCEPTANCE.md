# Abnahmegrenze für den ersten Kameratest

`preset_acceptance.py` ist ein read-only Audit der vorhandenen Evidence-Dateien.
Es führt keinen Emulatorlauf aus, erzeugt keine Firmware und greift nicht auf
die Kamera zu. Für jeden Beleg werden die aufgezeichneten Quell-Hashes erneut
gegen den lokalen Arbeitsstand geprüft; veraltete Belege können deshalb keine
Bereitschaft vortäuschen.

Der erste vollständige Presetpfad muss Körnung enthalten. Für den ersten
kontrollierten Kameratest genügt dafür ein qualifizierter nativer Verbraucher-
und Lebensdauerpfad; sichtbare Pixelwirkung und eine unabhängige Größenachse
sind gesonderte Produktgates nach dem Test. Transport oder native
Konfigurationskopien zählen nicht als Verbraucherpfad. Die Abnahme verlangt:

- Myset-Auswahl, Capture-Snapshot und Rollback in einem vollständigen Ablauf;
- Erhalt bereits erfasster Bilder beim Profilwechsel;
- einen ausgeführten nativen Kornverbraucher mit dokumentierter Lebensdauer;
- aktuelle Evidence-Quell-Hashes und weiterhin keinen Kamera-/Firmwarezugriff.

Der aktuelle Auditstatus bleibt `camera_test_ready: false`, weil neben der
Myset-/Capture-Reihenfolge auch der Kamera-Ereignisaufruf für den nun vorhandenen
eingebetteten Start, finaler Speicherplatz,
Wiederherstellung, Firmwareversionsprüfung und die aktuelle Engine-Qualifikation
noch fehlen. Separat ist
`pixel_product_ready: false`: Die Kornprobe meldet keine ausgeführten Sensor-/ISP-
Pixel und Stärke/Größe sind nicht als unabhängige visuelle Regler bewiesen. HSL,
Tonkurve und WB sind deshalb als `transported`, nicht als fertige Kamera-
Presetregler klassifiziert.

```sh
PYTHONPATH=. python3 -m e120_lab.preset_acceptance \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/preset-acceptance.json
PYTHONPATH=. python3 -m unittest e120_lab.test_preset_acceptance -v
```
