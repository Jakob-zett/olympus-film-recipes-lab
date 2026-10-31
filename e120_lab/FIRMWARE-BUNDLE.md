# E120: zusammenhängender Code in einem erweiterten Ladeabschnitt

Stand: 31.10.2026. [Builder und Probe](firmware_bundle.py),
[Prüfbericht](evidence/firmware-bundle.json).

Nachtrag: Die [Prepare-Fehlerprüfung](PREPARE-ERRORS.md) korrigiert zwei
Displacement-Bytes im Cleanup-Zweig. Größe, Platzierung und Aufrufziele bleiben
gleich. Der obige frühere Lade-/Zyklusbericht dokumentiert den damaligen Code;
die neue Fehlerprüfung führt den korrigierten, erneut verlinkten Code an seinen
Bundle-Adressen aus. Der aktuelle Bundle-Hash ist
`c5e8de9433bd586cd7cf414ee45032c0600dfcc509c9a770060f3cb92f01dcae`.

**Dies ist ein Platzierungskandidat, kein freigegebenes Kamera-Testpaket.**
Die Probe speichert ausschließlich unseren eigenen Maschinencode und einen
Bericht. Sie exportiert weder ein Update-Containerfile noch ein geändertes Main.

## Konkrete Speicheraufteilung

| Bereich | Adresse / Größe |
| --- | --- |
| Originaler Abschnitt 3 | `0x603f0000..0x60662000` |
| Unveränderte Konstruktorliste | `0x60661fa0`, 44 Bytes |
| Ende der Konstruktorliste | `0x60661fcc` |
| Beginn des vorgeschlagenen Zusatzcodes | `0x60662000` |
| Ende des Zusatzcodes | `0x60662834` — 2100 Bytes |
| Vorgeschlagenes neues Abschnittsende | `0x60663000` |
| Nächster Ladeabschnitt | ab `0x60673000`, unverändert |

Die 52 bereits geladenen Füllbytes nach der Konstruktorliste reichen für
diesen Code nicht aus. Der neue Ansatz erweitert die Ladegrenze um 4096 Bytes
in die folgende originale FF-Fläche. Die Dateilänge bleibt gleich: Der
dekodierte Main enthält diese Bytes bereits. Weder die elf Konstruktorzeiger
noch der nachfolgende Abschnitt 4 werden verändert.

Der zusätzliche Code wird gemeinsam aus den vier eigenen Assemblerquellen
für Job-Allokation, Presetkopie, Körnung und automatische Vorbereitung gelinkt.
Alle internen Bezüge erhalten dadurch ihre neuen Laufzeitadressen. Die Probe
benötigt keine zusätzlichen ausführbaren Erweiterungsregionen bei `0x1b...`.
Die emulierten Datenobjekte, Aufrufrahmen und Service-Rückkehrtrampoline bleiben
als ausdrücklich deklarierte Testmittel bestehen.

## Änderung der Ladeanforderung

Der Abschnitts-Endwert ist ein Immediate der Originalfunktion `0x6004200d`.
Für Abschnitt 3 wird das Wort bei `0x60042041` von `0x60662000` auf
`0x60663000` geändert. Der originale Loader `0x6004212d` erzeugt damit:

- Zielalias `0xa03f0000`;
- Quellalias `0x806cf000`;
- Länge `0x273000` statt `0x272000`;
- unveränderte Flags `0x101`.

Die logische Flash-Quelle endet dadurch bei `0x40942000`; der nächste
Abschnitt beginnt weiterhin bei `0x40952000`. Der Transfer greift auf exakt
die entsprechenden Dateibytes des Kandidaten zu. **Die Übertragung selbst
ist ein Host-Modell.** Storage-Backend, Loader-Abschluss, Cachepflege und
physische Ausführungsrechte werden nicht als ausgeführt ausgegeben.

## Ausführung aus dem übertragenen Abschnitt

Vor dem Ladeversuch ist der gesamte Abschnitt 3 einschließlich der neuen
Seite aus der ausführbaren Emulatorabbildung entfernt. Der Jobkonstruktor
scheitert dann an seinem tatsächlichen Instruktionszugriff. Erst nach der
nativ erzeugten Ladeanforderung und dem erklärten Dateibyte-Transfer werden
die Originalfunktionen und die Erweiterung ausführbar.

Anschließend laufen die elf originalen Abschnitt-3-Initialisierer mit den
bereits qualifizierten begrenzten RAM-Arenen. Der Zusatzcode bleibt bytegleich.
Danach wird die gemeinsame Prüfung der [automatischen Presetübernahme](PRESET-CYCLE.md)
unverändert wiederverwendet:

- zwei nacheinander erzeugte Jobs A/B mit gleichen wiederverwendeten
  Heap-Adressen und jeweils eigenen Farben, WB-Gains, Korn-Gains und Tonkurven;
- globales Umschalten während A, ohne dessen Kopie zu verändern;
- native Farb-/Kornkonfiguration und Register-/Ton-Schreiber;
- wirklicher Allokationsfehler, originale Kontextbereinigung mit frühem
  Freigeben des Quellenbesitzers und erneutem Erzeugen der Objekte;
- Ablehnungsfälle und bytegleicher Job ohne private Quelle.

Nach allen Jobs wird der Zusatzcode im emulierten RAM absichtlich überschrieben.
Dieselbe native Ladeanforderung und dasselbe Dateibyte-Modell stellen ihn
vollständig wieder her. Das prüft die Herkunft beim erneuten Laden, nicht die
physische Instruktionscache-Kohärenz oder einen weiteren vollständigen Bildlauf.

Die [nachfolgende Ladeprüfung](LOADER-COMPLETION.md) führt inzwischen auch
Callback und Lese-Wrapper bis zur Rückkehr aus. Die drei Teilaufträge werden
gegen ihre Dateibytes geprüft; die Erweiterung vergrößert ausschließlich den
letzten von 4096 auf 8192 Bytes. Untere NAND-Transfers und RTOS-Zustellung
bleiben Modelle, weshalb dies keine physische Ladefreigabe ist.

## Warum das noch keine Platzierungsfreigabe ist

Das FF-Muster ist kein Beweis für generell freien RAM. Die Referenzinventur
prüft alle drei dekodierten Komponenten auf rohe Zeigermuster zu vier
Adressdarstellungen sowie relative Sprung-/Aufrufkandidaten im Main.
Solche Treffer sind zunächst nur Bytefolgen, keine belegten Zugriffe:

- `0x60042041` ist der absichtlich geänderte exklusive Endwert.
- Der Main-Treffer bei `0x609617f5` liegt über zwei Instruktionsgrenzen und
  ist kein 32-Bit-Zeigeroperand.

Die [nachfolgende Referenzprüfung](BUNDLE-REFERENCES.md) ordnet inzwischen
18 Muster als Instruktions-/Bilddaten ein und bestätigt den einen Endwert;
sieben Payload-Fälle bleiben offen.

Weitere rohe Kandidaten werden im Bericht unverändert aufbewahrt. Eine
vollständige Klassifikation aller Daten-/Instruktionsgrenzen und ein Beweis
gegen berechnete Zugriffe, DMA-Ziele oder spätere Schreibvorgänge fehlen.
Ebenso fehlen physischer Boot-, Speicher- und Wiederherstellungsnachweis.

Die Presetauswahl und -speicherung der Kamera sowie der native Erzeuger der
privaten Rezeptdaten sind weiterhin offen. Die erfolgreichen Bildstufen
bleiben Diagnosegrenzen mit ungemappten Pixelzeigern; ein fertiges Kamera-JPEG
wird nicht behauptet.

```sh
python3 -m e120_lab.firmware_bundle \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --build-dir generated/firmware-bundle-new-build \
  --out generated/firmware-bundle-new.json
```

`extension.bin` im Buildordner enthält nur unseren eigenen Code. Es ist keine
Olympus-Updatedatei. Kein Kamerazugriff, Flashen oder Firmwareexport.
