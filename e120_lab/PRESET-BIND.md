# E120: Weißabgleich aus demselben Presetblock wie Farbe und Tonkurve

Stand: 31.10.2026. [Maschinencode-Quelle](asm/preset_wb_bind.s),
[Builder und native Probe](preset_bind.py), [Ergebnisse](evidence/preset-bind.json).

**Aktueller Integrationsstand:** Die [Caller-Prüfung](CAPTURE-ORDER.md) zeigt,
dass der ursprüngliche Hook einen speziellen Pfad betraf. Für den nachgewiesenen
normalen Jobplan wird derselbe Code inzwischen vom Erwerbs-Call `0x6049a214`
aus aufgerufen. Die damaligen Tests unten bleiben begrenzte Bausteinbelege.

## Was jetzt implementiert ist

Ein **450-Byte-Eingriff in Kamera-Maschinencode** erweitert den untersuchten
E120-Verarbeitungsweg im Emulator. Nach dem originalen Erwerb eines eigenen
Farb-/Tonwertblocks liest er dessen WB-Shiftpaar und berechnet die Gains für
Hauptbild und Thumbnail neu. Der folgende originale Packer übernimmt diese
Werte zusammen mit dem Zeiger auf genau diesen Farb-/Tonwertblock.

Die bisherigen Proben hatten WB separat passend vorbereitet. Hier erhält der
Job absichtlich **(+6, −6)** als abweichenden Eingangszustand. Erst der neue
Maschinencode setzt die Werte des tatsächlich erworbenen Blocks, beispielsweise
**(−2, +3)** für A und **(+1, −1)** für B. Die Teststeuerung schreibt weder diese
neuen Job-Shifts noch die neuen Gain-Ergebnisse von außen hinein.

**Dieser Eingriff existiert nur im Emulator.** Der zusätzliche Codebereich ist
kein qualifizierter Kameraspeicherplatz. Es entsteht keine installierbare
Firmware, kein Menüeintrag und kein dauerhaft gespeichertes Benutzerpreset.

## Kleine Änderung am Originalcode, eigene ausführbare Erweiterung

Der Aufruf bei `0x60498d9a` zeigt im Test auf den neuen Code. Seine ursprüngliche
Zielroutine `0x604831a1` wird dort zuerst ausgeführt und behält die Referenz
auf den aktuellen Parameterblock. Am Ende geht es zum unveränderten Caller
zurück, einschließlich dessen originaler Pointer-Übernahme und Verarbeitung.

Nur das vier Byte breite relative Aufrufziel wird im RAM-Abbild geändert.
Der bestehende Nullquellen-Zweig bleibt erhalten. Ein zunächst untersuchter
Fünf-Byte-Sprung über den nachfolgenden Store wurde verworfen: Er hätte ein
vorhandenes Sprungziel innerhalb des überschriebenden Bereichs getroffen.
Die endgültige Aufrufumleitung vermeidet das und besteht einen expliziten
Nullquellen-Vergleich gegen Stock.

Die WB-Berechnung besteht aus dem exakten Originalabschnitt
`0x60486294..0x6048631d`. Seine zwei Aufrufe der Gain-Routine `0x604bde9d` und
der Metadaten-Hilfsaufruf werden auf ihre ursprünglichen Ziele neu adressiert.
Es wird keine neue Gleitkomma- oder Farbformel als Kameraverarbeitung ausgegeben.

Der neue Wrapper bewahrt die relevanten Register und den Stack. Für die
unveränderten Zweige werden zusätzlich sämtliche zurückgelieferten Register
gegen den Originalcode verglichen.

## Privates, begrenztes Datenformat

Der Laborcompiler schreibt in den nativ gewählten inaktiven Block bei +32
zwölf eigene Bytes: Kennung `E1PR`, Version 1, Länge 12, zwei signierte WB-Shifts
und reservierte Nullbytes. Diese liegen außerhalb der privaten Farb-/Tonwertdaten.
Das ist eine **eigene Struktur für diesen Prototyp**, kein Fund unbenutzter
Firmware-Metadaten oder freier nichtflüchtiger Speicherplätze.

Vor dem Lesen prüft der Code, dass der erworbene Zeiger einer der drei
Arbeitsblöcke des nativen Besitzerobjekts ist. Eine beliebige alte Beschreibung
mit nur 29 Bytes wird deshalb nicht außerhalb ihrer Grenzen gelesen.

Die zulässige Ausführung ist vorerst bewusst eng:

- erkannte private Kennung, Version/Länge/Reserve passend;
- gewöhnliche Gruppe und bisher untersuchter interner Bildmodus 3;
- Quellformat `0x0100` oder `0x0200`;
- Shifts im deklarierten Bereich −7…+7;
- keine zusätzlichen ART-WB-Modifikatoren;
- acht Basis-Gainwerte im Testbereich 16…4095, damit der untersuchte
  Integer-Rechenweg nicht durch Null oder ungeprüfte Verhältnisse verlassen wird.

Bei erkannter privater Kennung und nicht unterstützten Werten wird der private
Farb-/Tonwertzeiger verworfen; die ursprünglichen WB-Werte bleiben unangetastet.
Die ursprüngliche spätere Freigabe balanciert die erworbene Referenz auch dann.
Ein unbekannter Marker bleibt dagegen ein alter/custom Stock-Block: Er wird
unverändert behandelt, nicht als beschädigtes eigenes Preset erkannt. Eine
vollständige Integritätsprüfung des späteren Presetspeichers fehlt weiterhin.

## Mischzustand gezielt provoziert

Für beide Quellformate läuft folgender Versuch auf erhaltenem Besitzerspeicher:

1. A wird veröffentlicht, B nur vorbereitet.
2. Ein neuer Job enthält zunächst abweichende WB-Werte. Die native Übernahme
   hält nach dem Schreiben des **ersten** neuen WB-Bytes an.
3. Auf einem getrennten Teststack wird die originale Veröffentlichung von B
   versucht. Sie stoppt vor der RTOS-Wartefunktion, weil A noch referenziert ist.
   Die Presetdaten bleiben bytegleich.
4. Die angehaltene Übernahme läuft weiter und liest auch den zweiten WB-Wert
   aus A. Beide Gainvektoren und die vollständige Konfiguration stimmen mit A.
5. Erst nach der nativen Freigabe wird B veröffentlicht. Der folgende Job
   verwendet nun B für Farb-/Tonwertblock und WB.

Das ist ein kontrolliertes Interleaving des Originalcodes, kein ausgeführter
RTOS-Scheduler und kein Beweis für sämtliche CPU-/Interrupt-Zeitabläufe.
Insbesondere setzt der Schutz voraus, dass der reale Produzent aktive Blöcke
nicht außerhalb der geprüften Veröffentlichung überschreibt.

## Ergebnisse

- Zwei vollständige verbundene Szenarien, für Formate `0x0100` und `0x0200`.
- Fünf zusätzliche WB-Paare einschließlich −7/+7, +7/−7 und 0/0; Hauptbild und
  Thumbnail stimmen exakt mit der unabhängigen Integer-Kontrollrechnung überein.
- Zwölf abgewiesene private Eingaben: Version, Länge, Reserve, Shiftgrenzen,
  andere Gruppe/Modus/Format, ART-Modifikator und zu kleine/große Basisgains.
  Keine davon übernimmt teilweise neue WB-Werte; die Referenz wird freigegeben.
- Drei Original-Gegenproben: unmarkierter nativer Block, Nullquelle und eine
  externe alte Beschreibung. Job, Besitzer und alle Return-Register entsprechen
  dem ungeänderten Firmwarecode.
- Die Byteänderungen erfolgreicher Jobs sind auf den gebundenen Zeiger, zwei
  WB-Shiftbytes und zwei berechnete Gainvektoren beschränkt.

## Offen bleibt

**Körnung ist noch nicht in diesen gemeinsamen Block integriert.** Sie verwendet
in der Firmware zusätzliche Bildaufträge. Der vorhandene Farbkorn-Prototyp darf
nicht einfach als weiterer Regler dieses normalen Bildmodus ausgegeben werden.

Auch absolute WB-/Kelvin-Auswahl, AWB-Messung und Sensor-Kalibrierung fehlen;
die vorgegebenen Basisgains sind Testdaten. Verbunden sind hier relative Shifts.

Der Eingriff deckt nur einen geprüften Verarbeitungs-Wrapper ab. Andere
Aufrufstellen, Live-View und die vollständigen Aufnahme-/RAW-Pfade müssen
qualifiziert werden. Der echte Produzent der privaten Blöcke, gemeinsame
Menüauswahl, Speichern/Reset, physische Codeplatzierung und Wiederherstellung
sind weiterhin offen. „Alle Parameter als Kamerapreset“ ist noch nicht erreicht.

## Reproduzieren

Der Assembler/Linker lässt sich ausschließlich aus dem bereits lokal
vorliegenden, gepinnten GNU-Archiv bauen:

```sh
python3 -m e120_lab.toolchain \
  --archive toolchains/downloads/binutils-gdb-87ffb882.tar.gz --build assembler
python3 -m e120_lab.preset_bind \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --build-dir generated/preset-bind-new-build \
  --out generated/preset-bind-new.json
```

Neue Ausgabepfade sind erforderlich; vorhandene Ergebnisse werden nicht
überschrieben. Rohcode und Objektdateien verbleiben unter `generated/`, nicht
in einem Firmware-Updatecontainer. Die erzeugten 450 Bytes werden gegen den
geprüften Hash kontrolliert; Eingaben, Quellcode und Werkzeuge sind im Bericht
mit ihren Hashes festgehalten.
