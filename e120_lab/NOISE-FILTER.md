# E120: chNf bis zum nativen Konfigurationsverbraucher

[Probe](noise_filter.py), [48 Fälle](evidence/noise-filter.json).
Keine Firmwareausgabe, Kamera oder Pixelberechnung.

Die Diagnosebezeichnung `chNf` ist bereits dem Parameterfeld 5674 und Requestbyte
1062 zugeordnet. Die neue Probe packt das Feld mit Originalcode und führt danach
die native Konfiguration mit originalen Startup-Daten aus. Geprüft werden interne
Werte −2, −1, 0, 1, Modi 2/5, Formatklassen `0x100`/`0x200` und drei
Sensitivitätseingaben (1280/2560/5120). Das sind interne Szenarien, keine bestätigten
Menübezeichnungen oder ISO-Angaben.

Verbraucher bei `0x604b55d5`, `0x604b55e8` und `0x604b6070` lesen das Feld.
Der Wert 1 wählt gegenüber den übrigen untersuchten Werten andere Tabellen
bzw. Anpassungen. In der frühen Formatklasse ändern sich gegenüber 0 genau
18 Konfigurationsbytes; die spätere Klasse bleibt in diesen Fällen unverändert.
Werte −2 und −1 liefern gegenüber 0 hier ebenfalls keine Differenz.

Das beweist einen Verbraucher und eine stufenabhängige Konfigurationswirkung.
Es beweist nicht, dass −2/−1/0 dieselben Kamerabilder liefern, dass ein Wert alle
Rauschfilter abschaltet oder dass die Wirkung linear ist. Weitere Verarbeitung,
Sensordaten und Abhängigkeiten von anderen Flags sind nicht abgedeckt.
Langzeit-Rauschminderung bleibt ein eigenständiger, ungeprüfter Ablauf.

Für eigene Profile fehlen weiterhin Menüwert-Zuordnung, vollständige
Verarbeitungspfade, unabhängige Speicherung und das Zusammenspiel mit Körnung
und Schärfung. Als Nächstes sind die übrigen `chNf`-Verbraucher sowie die
Schwarzweißfilter-/Tonungsfelder und Tonkurven zu verfolgen.

```sh
python3 -m e120_lab.noise_filter \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/noise-filter-new.json
```
