# E120: nächsthöherer Parameterpfad

**Historischer Zwischenstand.** Die hier noch fehlende Startinitialisierung
ist inzwischen geklärt. Der Record-0-Edit wurde nach Prüfung vollständiger
LUT-Uploads verworfen. Der aktuelle Record-2-Kandidat und die Paketprüfung
stehen in [DELIVERY.md](DELIVERY.md).

Der bestehende Ein-Byte-PoC wurde um native Auftragserzeugung, Verknüpfung mit
dem Besitzer, höhere Farbkonfiguration und die echte Bankauswahl erweitert.
Die Kamera wird weiterhin nicht angesprochen. Die originalen und veränderten
Firmwaredaten bleiben nur im Arbeitsspeicher der Offline-Probes.

## Neuer belegter Umfang

| Schritt | E120-Code / Struktur | Tatsächlich geprüft |
| --- | --- | --- |
| Kopier-/Füllhilfen laden | `0x60021285…0x6002129d` | Native Schleife kopiert 4.096 verifizierte Datei-Bytes nach `0x47001000`; Quellalias `0xa113e800` wird als bereitgestelltes Leseergebnis modelliert |
| Parameterauftrag packen | `0x60486f63` | Native Packer-Ausgabe ist **1.116 Bytes**. Modus aus Job +14 und Variante aus Job +36+5675 kommen im Request an |
| Quellbeschreibung kopieren | `0x6048eb0b…0x6048eb1c` | Native 64-Byte-Kopierschleife aus einem vorhandenen Job-Aufrufer; dessen davorliegende Prüfungen werden nicht ausgeführt |
| Operationseintrag wählen | `0x60486e0b` | Native Auswahl des ersten freien 52-Byte-Eintrags bei Job +14044 |
| Auftrag verknüpfen | `0x60486e63 → 0x60486e7d` | Native Verknüpfung von Request +4 und Operationseintrag +8 |
| Farbkonfiguration aufrufen | `0x604b500e → 0x604bab14/42 → 0x604ba774` | Höhere Aufrufkette erreicht die bereits geprüfte HSL-Auswahl `0x604b974d` |
| Koeffizientenbank wählen | `0x604789cf` | E120-Code wählt für die vorgegebenen Masken 8 / `0x10000` die Adressen `0x9e001800` / `0x9e005800` und ruft den nativen Kopierer auf |

Die Adressen gelten für denselben exakt geprüften E120-1400-Main wie im
[vorherigen PoC](NATIVE-POC.md). Die Bankadressen sind jetzt aus E120-Code
hergeleitet; im Versuch liegen dort ausschließlich modellierte RAM-Puffer.
Vor dem nachfolgenden LUT-Aufruf wird angehalten.

**Wichtige Korrektur:** Die vorige isolierte Probe verwendete einen synthetischen
Request von 1.132 Bytes entsprechend der PEN-F-Vorlage. Der E120-Packer setzt
seinen Auftrag auf 1.116 Bytes zurück und befüllt ihn innerhalb dieser Grenze.
Die alte Probe wurde auf 1.116 Bytes eingeengt und erneut mit ihren 63 Szenarien
ausgeführt. Der Farbparameter-Befund bleibt bestehen. Alte Berichte bleiben
als frühere Evidenz erhalten; der aktuelle Bericht ist
[native-picture-mode-1116](evidence/native-picture-mode-1116/report.json).

## Ergebnisse und Gegenproben

Der [Pipeline-Bericht](evidence/pipeline-stage/report.json) enthält:

- **40 Konfigurationen:** interne Modi 1…5, zwei Varianten, zwei Quellformat-
  Klassen (`0x0100`/`0x0200`) und inaktive bzw. gezielt gesetzte Dirty-Flags.
  Der komplette 8-KiB-Konfigurationspuffer wird zwischen Stock und Kandidat
  verglichen. Für Modus 3 / Variante 0 / Flag `0x20` ändert sich ausschließlich
  der erwartete Koeffizientenwert 32→57 bei Puffer +`0x4c6`.
- **Vier Bankpfade:** beide Formatklassen und beide nativ ausgewählten
  Koeffizientenbänke. Nur das erwartete Byte bei Bank +`0x2ee` unterscheidet
  sich; die andere Bank bleibt vollständig unberührt.
- **Sechs Wechsel** mit wiederverwendetem Konfigurationspuffer: 3→2→3→4→3→1.
  Der veränderte Wert bleibt nicht in den geprüften anderen Modi zurück.
- **Drei Fehlerkontrollen:** Ein 1.115-Byte-Zielpuffer, fehlende native Kopier-
  hilfen und eine fehlende Besitzerverknüpfung führen jeweils zu einem
  nachvollziehbaren Speicherfehler. Sie werden nicht durch Nullwerte oder
  pauschale Erfolgsantworten verdeckt.

Packer-Ausgaben sind vor und nach dem Tabellenedit bytegleich. Kontext,
Besitzerzustand, gesicherte Register, Stack und Instruktionszahl der höheren
Konfiguration werden ebenfalls verglichen.

## Was dabei noch modelliert wird

Ein synthetischer Job enthält einen Modus, eine Variantenwahl und eine
256×256-Quellbeschreibung. Die Pixeladresse bleibt absichtlich ungemappt.
Der vorherige Job-Callback ist explizit nicht registriert; E120s eigener
Optional-Callback-Pfad gibt in diesem Fall 1 zurück. Das ist keine Nachbildung
des tatsächlichen Kamera-Callbacks oder einer abgeschlossenen Aufnahme.

Die Probes verbinden isolierte Routinen und den ausgewiesenen Kopierausschnitt.
Sie führen weder die gesamte ursprüngliche Job-Funktion noch Task-Übermittlung,
Allocator-Checks, ISR-Abschluss, Capture-/Preview-Lebenszyklus oder ISP-Pixelcode
aus. Quellformatklassen werden deshalb nicht als belegte „Foto“- und „Preview“-
Modi bezeichnet. Auch die Bankmasken und `0x20` sind explizite Eingabe-Szenarien.

## Konkrete noch offene Initialisierung

Mit dem vollständigen Dirty-Maskenwert `0xffffffff` halten Stock und Kandidat
an derselben Stelle an: Instruktion `0x604b8dd3` liest den Zeiger bei
`0x615dff8c` aus einer elfstelligen Tabelle ab `0x615dff78`.
Der Verbraucher ist disassembliert; die Herkunft bzw. Initialisierung dieser
RAM-Tabelle ist noch nicht nachgewiesen. Die erfolgreiche Probe benutzt den
gezielten Update-Pfad `0x20`. Sie beweist keine vollständige Initialisierung.

Ein zusätzlicher Versuch, die ursprüngliche primäre Job-Funktion `0x60488b45`
mit einem noch unvollständigen Job zu starten, erreichte nach 514 Instruktionen
einen ungemappten Zugriff auf `0x8050` bei `0x60482632`. Das ist eine Grenze
dieses Fixtures, kein beobachteter Kameraabsturz. Dafür wurde kein breites
Hardware- oder Betriebssystemmodell ergänzt.

## Bildmodus-Bezeichnung

Eine native Diagnose-Switchroutine ordnet ihren Enum-Wert 3 der Zeichenfolge
`COLORTONE_FLAT` zu; 1/2/4/5 liefern `COLORTONE_VIVID`, `COLORTONE_NATURAL`,
`COLORTONE_PORTRAIT` und `COLORTONE_MONOTONE` (exakte Ausgaben im Bericht).
Der Zusammenhang dieser Diagnose-Enum mit dem Request-Feld und dem sichtbaren
Kameramenü ist noch nicht durchgehend verfolgt. Deshalb wird der PoC weiterhin
als **interner Modus 3** bezeichnet und nicht als bestätigter Menüeintrag
„Muted“ oder „Flat“ ausgegeben.

## Reproduktion

Python 3.12 und der bereits qualifizierte lokale MN103-Emulator genügen. Kein
neuer Download ist erforderlich. Aus dem Repository-Hauptverzeichnis:

```sh
python3 -m e120_lab.pipeline_probe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/e120-pipeline-new
python3 -m e120_lab.native_probe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/e120-1116-regression-new
python3 -m e120_lab.disassemble \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --objdump toolchains/mn103-disasm-build/binutils/objdump \
  --out generated/e120-pipeline-windows-new
python3 -m e120_lab.check --out generated/e120-pipeline-checks-new.json
```

Der nächste präzise Forschungsauftrag ist die Initialisierung von `0x615dff78`
und die Herkunft des Job-Modus vor dem Packer. Erst danach lässt sich eine
vollständige Erstkonfiguration und die Menü-/Capture-Verbindung seriös prüfen.
Für diese beiden Schritte ist weiterhin keine Kamera oder Firmwareinstallation
erforderlich. Visuelle Wirkung und sichere Wiederherstellung bleiben offen.
