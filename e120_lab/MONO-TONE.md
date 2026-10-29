# E120: Schwarzweißfilter, Tonung und Tonkurven

[Probe](mono_tone.py), [native Ergebnisse](evidence/mono-tone.json).
200 Kombinationen, 24 Prüfungen wiederverwendeter Konfigurationspuffer,
48 Tonwertfälle und sechs direkte Filterselektor-Aufrufe.

## Filter und Tonung

`ucMonoFilter` (Parameter 5676 → Request 1065) wählt für Werte 1…4 vier
18-Byte-Matrizen ab `0x605ececa`; 0 und die Gegenprobe 255 liefern beim
isolierten Selektor keinen Tabellenzeiger. Die Probe verwendet 0…4 als interne
Werte und ordnet ihnen noch keine Menüfarbnamen zu.

Diese Matrizen werden mit `ashCMX` verrechnet. Die erste Erkundung mit einer
Nullmatrix konnte deshalb keinen Filtereffekt zeigen. Der qualifizierte Bericht
verwendet ausdrücklich die synthetische Diagonalmatrix 256/256/256, keine
kameraseitig kalibrierte Matrix. Die veränderten Matrixbytes liegen bei
Konfigurationsoffset 612…629. Eine physikalische Skalierung wird nicht behauptet.

`ucMonoColor` (5677 → 1066) verändert beim internen Modus 5 dagegen die
Tonungsbytes 601/602. Im geprüften Modus 2 wird die Tonung ignoriert.
Der Filter verändert auch dort die Matrix: Eine Beschränkung auf Schwarzweiß
müsste durch Menü-/Profilverwaltung oder andere vorgelagerte Logik erfolgen.
Sie darf nicht für den hier ausgeführten Verbraucher vorausgesetzt werden.

Alle 25 Filter-/Tonungs-Kombinationen werden für beide Modi, zwei Formatklassen
und zwei Farbraumwerte geprüft. Die Änderungen beider Regler betreffen getrennte
Bytes; die kombinierte Ausgabe entspricht exakt der Zusammenführung ihrer
Einzeleffekte. 24 Wiederverwendungsfälle prüfen das Zurücksetzen im Bereich
600…631. Das belegt Konfigurationsmechanik, keine perceptuelle Unabhängigkeit,
keinen gesamten Moduslebenszyklus und keine Speicherung.

## Tonwertsteuerung

`chTone` (5672 → 1060) wählt in den geprüften Modi 2/3/5 folgende Tabellen:

| Interner Wert | Ausgewählte Tabelle |
| --- | --- |
| −1 | `0x605e134e` |
| 0 | `0x605d8144`, in Modus 3 `0x605df74e` |
| 1 | `0x605e114e` |
| 2 | `0x605d8144` in den vorgegebenen Szenarien |

Jede Tabelle umfasst 256 monotone Halbwortwerte von 0 bis 1023. Hashes und
Stichproben stehen im Bericht. Das ist nicht die gesamte JPEG-Kennlinie;
insbesondere der interne Wert 2 hängt von weiteren Eingaben ab. Die Tabellen
werden von mehreren Modi geteilt. Direkte globale Änderungen wären daher
keine isolierten neuen Profile. Freie Schatten-/Mittelton-/Lichterregler und
ihre Speicherung sind damit noch nicht implementiert.

```sh
python3 -m e120_lab.mono_tone \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/mono-tone-new.json
```

Keine Kamera, Pixelberechnung, Firmwaredatei oder neuen Rezepte erzeugt.
