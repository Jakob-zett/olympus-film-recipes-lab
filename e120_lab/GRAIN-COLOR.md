# E120-Farbkörnung: kombinierter Laborprototyp

Stand: 30.10.2026. Kameraspezifischer Konfigurationsprototyp plus native
Desktop-Arithmetik-Gegenprobe. **Noch keine auf der Kamera geprüfte Funktion.**

Die Untersuchung adressiert den eigentlichen Firmwareauftrag: Bildfarben
im Kornpfad erhalten, obwohl die Kamera dafür keinen Regler anbietet.
Es wird kein externes Bildbearbeitungs-Preset als Kamerahack ausgegeben.

## Zwei getrennte Ursachen der Schwarzweiß-Ausgabe

1. Der E120-Selektor `0x604ba4f3` führt Grainy Film I/II zu einer festen
   Chromaausgabe. Die folgenden Builder schreiben `0x00808001` in das
   YC-Konfigurationswort +76.
2. Der originale Kornmischer enthält Source-0-Gains **1024 / 0 / 0**.
   Auch bei abgeschalteter fester Chromaausgabe reicht das nicht zum
   Farberhalt: Die beiden Farbkomponenten werden im Mischer unterdrückt.

Der Prototyp muss beide Stellen berücksichtigen. Die Source-1-Gains für
die Kornquelle bleiben **1024 / 0 / 0**: Die Textur soll weiterhin nur zur
Helligkeitskomponente beitragen.

## Tatsächlicher E120-Eingriff, ausschließlich im Emulator

[Implementierung](grain_color.py), [native Ergebnisse](evidence/grain-color.json).

- Die zwei geprüften Dispatch-Zeiger bei `0x60602554` und `0x6060255c`
  werden von `0x604ba53d` auf die vorhandene Null-Rückgabe `0x604ba604`
  umgeleitet. Ihre Schlüssel sind ausschließlich Grainy Film I/II.
- Ein Fünf-Byte-Sprung bei `0x604acca3` führt in einen **50-Byte-Block**
  im expliziten Emulatorbereich `0x1b000000`. Er übernimmt den originalen
  Abschluss des Mischer-Builders und setzt die beiden Source-0-Chromagains
  auf 1024. Source-0-Y, Source-1-Gains und übrige Mischerfelder bleiben gleich.
- Der originale Hilfsaufruf bleibt an seiner Callsite. In den direkten
  Gegenversuchen stimmen sämtliche Rücksprungregister mit Stock überein.
- Die gesamte Main-Änderung betrifft neun Bytes: fünf Sprungbytes und vier
  tatsächlich verschiedene Bytes in den beiden Tabellenzeigern. Der neue
  Code liegt nur in einer zusätzlich bereitgestellten Emulatorregion.

**56 Konfigurationen** decken beide Kornvarianten, zwei Farbraumwerte,
zwei ursprüngliche Pufferfüllungen und sieben Eingabe-/Stufenfälle ab.
In passenden Bildpfaden ändert sich ausschließlich das fixe Chromawort und,
bei aktivem Mischer, die beiden Source-0-Gainfelder. Tonkurvenauswahl, Job
und Kontext bleiben unverändert. **28 Bankprüfungen** verfolgen die Werte
durch originale YC- und ICM-Registerkopien in modellierten Speicher.

Zusätzlich: neun direkte Mischerfälle, sieben unveränderte Gegenkontrollen
und fünf Wiederverwendungen desselben Konfigurationspuffers.
Normaler Farbmodus, normales Monotone und andere getestete Mischer bleiben
unverändert. Die formatbedingt monochromen Wege `0x0304` und `0x03a4`
werden bewusst nicht pauschal geöffnet. Insbesondere bleibt die
Korntextur-/Maskenvorbereitung geschützt.

## Native Pixel-Gegenprobe

[Implementierung](grain_color_pixels.py), [Ergebnisse](evidence/grain-color-pixels.json).

Die Originalfunktionen `CICM16Bit::SelectedImageData`, `MultiplicationGain`
und `MixImage` aus der geprüften `OlyPomegranate_arm`-Bibliothek werden in
einem separaten Prozess ausgeführt. Die beiden Mischerblöcke stammen aus
den unveränderten bzw. modifizierten E120-Instruktionen im Emulator.

Die Übersetzung der kompakten Kamerawörter in die benannten Desktopfelder
von `tagICM_PARAM` ist **ein explizites Modell**. Offsets und Grenzen werden
dabei von normalisierten 8-Bit-Werten auf 16 Bit skaliert. Es wird keine
unabhängig gemessene Gleichheit mit der physischen ISP-Arithmetik behauptet.

In **500 Eingabekombinationen**, jeweils Stock und Kandidat, gilt:

| Prüfung | Stock | Kandidat |
| --- | --- | --- |
| Helligkeit | Begrenzte Summe aus Bild und Textur | Exakt dieselbe Summe |
| Cb | Konstanter Neutralwert | Exakt ursprüngliches Cb |
| Cr | Konstanter Neutralwert | Exakt ursprüngliches Cr |

Beispiel im internen 16-Bit-Raum: Quelle `(32768, 10000, 50000)` und
Texturwert `7967` ergeben bei Stock `(40735, 32768, 32768)`, beim Kandidaten
`(40735, 10000, 50000)`. Parameterpuffer, Randmarkierungen und Eingangspixel
bleiben unverändert. Zwei absichtlich unvollständige Kandidaten, die nur
einen Farbkanal erhalten, scheitern am vollständigen Farberhalt.

Das ist ein positiver Mechanismusnachweis, kein nachträgliches Zurückkopieren
der Farben in ein bereits schwarzweiß gerendertes Foto.

## Was weiterhin fehlt

- Der gesamte reale Aufnahmeweg einschließlich tatsächlicher Bildformate,
  Pufferlebensdauer, Scheduler und ISP-Pixelrechnung ist nicht geprüft.
- Der 50-Byte-Code hat hier **keine qualifizierte Kameraplatzierung**. Frühere
  Platzierungstests mit einem anderen, kürzeren Block werden nicht übernommen.
- Dieser Versuch würde die vorhandenen Grainy-Film-Einträge umleiten. Für
  das Endprodukt brauchen wir eine getrennte Profilbindung, damit die bisherigen
  Modi erhalten bleiben. Es sind noch keine zusätzlichen Profilplätze angelegt.
- Die Original-Grainy-Film-Tonkurven bleiben aktiv. Für neutrale Körnung über
  einem bereits abgestimmten Farbrezept müssen Tonwertbehandlung und Kornstärke
  weiter getrennt werden. Größe und Stärke sind noch keine kalibrierten
  Kameraregler.
- Kein Firmwarepaket erstellt, kein Flashen, kein Kamerazugriff. Die
  Originalfirmware auf dem Datenträger bleibt unverändert.

## Reproduktion

```sh
python3 -m e120_lab.grain_color \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-color-new.json
python3 -m e120_lab.grain_color_pixels \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --frameworks '/path/to/OM Workspace.app/Contents/Frameworks' \
  --out generated/grain-color-pixels-new.json
```

Die zweite Probe benötigt macOS ARM64 und die exakt geprüfte Desktopbibliothek.
Alle Berichte halten Eingaben, Codehashes und Grenzen fest.
