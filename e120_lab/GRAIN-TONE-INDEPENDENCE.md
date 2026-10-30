# E120: Kornmischer und Schluss-Tonkurve getrennt variieren

[Probe](grain_tone_independence.py), [Ergebnis](evidence/grain-tone-independence.json).
Stand: 30.10.2026. Reiner Offline-Versuch, keine neue Firmwaredatei.

Die bisherigen direkten Mischerproben werden um den originalen Abschluss-
Callback und die vollständige untersuchte Tonwertkonfiguration erweitert.
Dabei werden vorhandene Speicherpuffer weiterverwendet, jedoch ausdrücklich
frische Aufrufrahmen gesetzt. Die Testreihenfolge ist konstruiert und belegt
keinen vollständigen Produktionsablauf mit Bildjobs und Scheduler.

1. Der originale Builder erzeugt den Mischerblock für Grainy Film I oder II
   in Stufe `0x0100`. Der bestehende 18-Byte-Emulatoreingriff setzt ausschließlich
   die drei Rohwörter +68/+112/+152 auf 0, 512 oder 1024.
2. Der originale Callback `0x6048c4f4` setzt beim Kind-3-Testrequest die Stufe
   auf `0x0101`. Es wird kein Bildjob ausgeführt oder als erledigt vorgetäuscht.
3. Die native Konfiguration `0x604b500e` wählt die Schlusskurve der Variante
   oder die gemeinsame Override-Kurve. Der Mischerblock bleibt erhalten.

**72 Vergleiche** decken zwei Varianten, drei Formatklassen, zwei vorherige
Pufferfüllungen, zwei Kurvenauswahlen und drei Rohwerte ab. Beim Vergleich
Stock gegen Eingriff bleiben Request, Kontext, Kurvenzeiger, sämtliche
übrigen Konfigurationsbytes und alle drei Rücksprung-Registerzustände gleich.
Zusätzlich werden zwölf native Mischer-Uploads in beide modellierte
Registerbänke geprüft.

Damit ist eine Trennung auf Konfigurationsebene belegt: Der Rohmischer lässt
sich ändern, ohne gleichzeitig eine andere Tonkurve auszuwählen. Daraus folgt
noch keine visuell konstante Helligkeit oder Kontrastwirkung. Mischung,
Clipping und Rauschen können das sichtbare Ergebnis trotzdem beeinflussen.

Weiterhin offen:

- Welcher Wert entspricht sichtbar welcher Stärke oder einem Neutralpunkt?
- Lässt sich die Korngröße unabhängig steuern?
- Wie wird Körnung in einen Farbmodus eingebunden, ohne dessen Farben zu verlieren?
- Wie wirken Korn, Schärfung und Rauschfilter im tatsächlichen Bild zusammen?

Die Werte 0/512/1024 heißen deshalb nicht „Aus/Schwach/Stark“. Der verwendete
Sprungzielbereich existiert nur im Emulator. Der Versuch erweitert die
Evidenz für vorhandene Grainy-Film-Pfade; er erstellt keinen Acros- oder
Classic-Chrome-Modus mit Körnung.

```sh
python3 -m e120_lab.grain_tone_independence \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-tone-independence-new.json
```
