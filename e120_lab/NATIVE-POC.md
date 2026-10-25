# Nativer E120-Picture-Mode-PoC

**Historische Vorstufe:** Der hier beschriebene Record-0-Edit 32→57 wird nicht
für ein Kamerapaket verwendet. Die vollständige LUT-Prüfung zeigte eine
zusätzliche Übertragung in einem anderen Modus. Aktueller Stand:
[überarbeiteter Record-2-Kandidat und Paketvorbereitung](DELIVERY.md).

Stand 25.10.2026. **Ein echter Firmware-Datenpfad ist offline nachgewiesen.**
Ein einzelnes Byte im E120-1400-Main verändert den zum Lightness-Feld der
PEN-F-Referenz korrespondierenden Koeffizienten von 32 auf 57. Die originalen
E120-Routinen wählen die Tabelle, bauen den Koeffizienten und kopieren ihn in
einen als RAM modellierten Registerbereich. Es wird kein modifiziertes Update
gespeichert und kein Gerät kontaktiert.

Das ist ein Forschungs-PoC für einen vorhandenen internen Picture Mode.
Es ist noch keine bedienbare Film-Recipe-Firmware, kein voller PEN-F-HSL-Port
und kein Nachweis einer bestimmten Farbe oder Helligkeitswirkung im JPEG.

Fortsetzung: Der [Pipeline-PoC](PIPELINE.md) erweitert die belegte Kette und
korrigiert die Request-Größe auf native 1.116 Bytes. Die alten 63 Szenarien
wurden mit dieser engeren Grenze erneut erfolgreich ausgeführt.

## Tatsächlich geprüfte Eingaben

E120 1.4 / Build 1400 und PEN-F 3.1 / Build 3101 wurden über den öffentlichen
offiziellen OM-Katalog heruntergeladen. Größen und vollständige SHA-256 stimmen
mit den vorab festgelegten Upstream-Identitäten überein. Jedes OE-Segment wurde
auf Modell, Build, Länge, Adresse, Payload-Hash, Prüfsumme und exakten Roundtrip
geprüft. [Beleg](evidence/official-inputs.json).

Die [offizielle Supportliste](https://support.jp.omsystem.com/en/support/imsg/digicamera/download/software/firm/e1/)
führt E-M10 Mark II 1.4. Der Katalog meldet ebenfalls 1400; die im Request
verwendete installierte Version ist ein Platzhalter, keine Abfrage von Jakob-zetts
Kamera. Temporäre signierte Download-URLs und Binärdateien bleiben unter dem
ignorierten Ordner `firmware_files/` und werden nicht veröffentlicht.

## Adressen und beobachteter Datenfluss

Die Adressen gelten **nur für den exakten E120-1400-Main-Hash**
`309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39`.
Der Emulator verwendet die flache Basis `0x60021020`. Acht frühe
Descriptor-Zeilen stützen diese Zuordnung zwischen Container-Quelloffset und
Zieladresse. Ein ergänzender nativer Loader-Probe bestätigt den Ladeauftrag bis
zur Storage-Service-Grenze; der tatsächliche Speichertransfer bleibt ungetestet.

| Stelle | Adresse / Wert | Beleg |
| --- | --- | --- |
| Descriptor-Auswahl | `0x604b8f1a` | Originalcode verarbeitet den Request-Schlüssel aus +8/+9/+10 |
| HSL-Auswahl | `0x604b974d` | Ruft bei passenden Flags die generische Auswahl und den Builder auf |
| Generischer Builder | `0x604b93d8` | Liest 28-Byte-Tabellensätze, verarbeitet Gains, baut 24-Byte-Ausgabesätze |
| Gewählte Tabelle | `0x605eeff0` | Exakt gleich einer generischen PEN-F-Tabelle, kein PEN-F-COLOR-Tabellenport |
| Geändertes Feld | `0x605ef000`, dekodierter Offset `0x5cdfe0` | Record 0 +16, signed little-endian 16 Bit: `20 00` → `39 00` |
| Builder-Ausgabe | Output +`0x2ba` | Koeffizient 32→57; alle anderen Ausgabebytes identisch |
| Koeffizienten-Kopierer | `0x604790a2` | Native 73-Wort-Kopie von Output +676 nach Ziel +728 |
| Modellierter Registerwert | Ziel +`0x2ee` | Genau ein Byte verändert; übriger Zielpuffer identisch |

Die Modusmatrix zeigt den Effekt für **internen Modus 3**, Request-Byte 1063=0
und aktive Auswahlflags `0x64602e`. Die Variante 1063=1 verwendet eine andere
Tabelle. Andere geprüfte Modi bleiben unverändert. Die Verbindung dieses
internen Werts mit einer konkreten Menübezeichnung ist noch nicht qualifiziert.
Auch „Record 0“ wird noch keiner beobachteten E120-Bildfarbe zugeordnet.

Der [Loader-Probe](evidence/loader-request.json) führt 76 originale Instruktionen
ab `0x6004212d` aus und stoppt **vor** Storage-Service `0x60073b90`. Für die
explizit vorgegebene Abschnittsnummer 3 entstehen nativ die Quell-/Zielaliase
`0x806cf000` / `0xa03f0000`, Länge `0x272000` und Flags `0x101`.
Das entspricht Runtime `0x603f0000…0x60662000`; unser Feld liegt darin bei
logischer Flash-Adresse `0x408ce000`. Ohne den expliziten Abschnittszustand
stoppt die Gegenprobe mit einem Speicherfehler. Es wurde kein Storage-Backend
ausgeführt und kein Abschnitt tatsächlich von einer Kamera gelesen.

## Kontrollen und Grenzen

[63 native Szenarien](evidence/native-picture-mode-1116/report.json) bestehen:

- 48 Kombinationen aus internen Modi 1…12, zwei Descriptor-Varianten und
  aktiven/inaktiven Flags. Unveränderte Rückgaberegister, Kontext und
  Instruktionszahl werden verglichen.
- Acht Gain-Eingaben an Request +1038 einschließlich Zwischenwerten und
  Randbereichen. Jeweils 32→57 im Builder und anschließend im nativen Kopierer.
- Ein Sentinel-Bypass, der die Änderung nicht konsumiert.
- Sechs Moduswechsel mit wiederverwendetem Ausgabepuffer; kein zurückbleibender
  Wert in den geprüften anderen Modi.

Zusätzlich wird die echte Datei ausschließlich im Arbeitsspeicher rekonstruiert:
ein geändertes encodiertes Payload-Byte und ein Prüfsummenbyte, identische
Komponentenmetadaten, unveränderte andere Komponenten und bytegenaue Rücknahme
zur offiziellen Originaldatei. Das rekonstruierte Update wird nicht gespeichert.

Aufrufkonvention, Stack und gesicherte Register werden geprüft. Unbekannter
Speicher und unbekannte Instruktionen stoppen den Emulator. Der Registerbereich
ist absichtlich synthetischer RAM; der Versuch behauptet keine bestätigte
physische E120-MMIO-Adresse. Keine NAND-, Sensor-, Cache-, Timing- oder ISP-
Pixelarithmetik wird emuliert. Die bekannte Alignment-Lücke des GNU-Emulators
bleibt ausdrücklich bestehen.

## Reproduktion

Python 3.12; Befehle vom Repository-Hauptverzeichnis aus. Die offiziellen
Originale müssen separat und exakt vorhanden sein. Neue Ausgabeordner verwenden.

```sh
python3 tools/om_firmware_catalog.py --model-id 1200 --model-name 'E-M10 Mark II' \
  --out firmware_files/e120-catalog --download
python3 tools/om_firmware_catalog.py --model-id 1220 --model-name PEN-F \
  --out firmware_files/penf-catalog --download

python3 -m e120_lab.compare \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --reference firmware_files/penf-catalog/OLY_E_122_3101_0000_0000.BIN \
  --out generated/e120-comparison-new
```

Nur die zwei Katalogbefehle greifen auf das Netz zu. Download allein prüft
noch nicht die erwarteten Firmwarehashes; der anschließende Vergleich tut das
vor jeder Analyse. Er weist elf passende generische Referenztabellen nach.
Die PEN-F-COLOR-Tabelle hat in keinem der drei E120-Segmente einen exakten Treffer.

Der benötigte GNU-Quellstand ist
[`87ffb882e0f4d73401a0746177ffabb8e8bbe4ac`](https://gnu.googlesource.com/binutils-gdb/+archive/87ffb882e0f4d73401a0746177ffabb8e8bbe4ac.tar.gz).
Das aktuelle Archiv hat SHA-256
`afec66cf3187901df8faef4c970178f6791ceacb2de5ba5d96f0a2e1317169f8`, abweichend
von Upstreams älterem Archivhash. Deshalb wurde **der gesamte Git-Quellbaum
einschließlich Dateimodi und Symlinks** rekonstruiert und gegen den offiziellen
Commit-Baum `059d50a3cc76bd13dc10f21023863674e6da515c` geprüft. Die MN103-Dateien
entsprechen zusätzlich den ursprünglichen Einzelhashes. Es wurde keine
Quellprüfung abgeschaltet und der alte Archivhash nicht vorgetäuscht.

```sh
python3 -m e120_lab.toolchain \
  --archive toolchains/downloads/binutils-gdb-87ffb882.tar.gz --build emulator
python3 -m e120_lab.toolchain \
  --archive toolchains/downloads/binutils-gdb-87ffb882.tar.gz --build disassembler
python3 -m e120_lab.qualify_engine \
  --reference firmware_files/penf-catalog/OLY_E_122_3101_0000_0000.BIN \
  --out generated/engine-check-new.json
python3 -m e120_lab.native_probe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/e120-native-new
python3 -m e120_lab.loader_probe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/e120-loader-new.json
python3 -m e120_lab.disassemble \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --objdump toolchains/mn103-disasm-build/binutils/objdump \
  --out generated/e120-windows-new
```

Der Wrapper korrigiert außerdem eine BSD-sed-Unverträglichkeit in der generierten
GNU-Makefile-Regel. Ohne den abschließenden Strichpunkt entsteht eine leere
Modulliste, und der Simulator stoppt bei `nr_cpus == 1`. Nach der Korrektur wird
die Engine-Initialisierung wieder eingebunden. CPU-Semantik oder Firmwarecode
werden dadurch nicht geändert. [24 ursprüngliche native Tests](evidence/engine-qualification.json)
bestätigen danach unter anderem Prüfsummen, Farbkonvertierung, MAC-Register,
Speichergrenzen, Berechtigungen und das Stoppen von Syscalls/Traps.

## Nächste Forschungsentscheidung

**Go für weitere Offline-Analyse eines statischen Picture-Mode-Parameters.**
Vor einem nutzbaren Hack fehlen die Verbindung zum Menüeintrag, der komplette
Aufnahme-/Preview-/Video-Pfad, Lade- und Speicherlebenszyklen sowie visuelle
Kontrollen und belastbare Recovery-Evidenz. Für einen vollen Editor kämen
GUI, persistente Profile, RAW-Entwicklung und deren Nebenwirkungen hinzu.

Das Angebot, die Kamera anzuschließen, wurde nicht als Erlaubnis zu Zugriffen
oder Updates behandelt. Für den erreichten Befund ist kein Anschluss nötig.
