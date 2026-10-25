# E120: technischer Befund und Arbeitsplan

Quellenstand: Upstream `539fcf1`, lokal gelesen am 25.10.2026.
Alle Angaben zu echten Firmwaredateien unten stammen aus dem Repository;
die zugehörigen Binärdateien lagen in dieser Untersuchung nicht vor.

## Vorhandene E-M10-II-Unterstützung

Das [Firmwareinventar](../provenance/firmware-inventory.json) kennt E-M10 II / E120
als `model_bytes=1200`, also die Bytes `12 00` im OE-Header. Zwei Stockreferenzen:

| Datei / interner Build | vollständige SHA-256 |
| --- | --- |
| `OLY_E_120_1300_0000_0000.BIN` / `0x1300` | `275ac4d31393a30b7569102f9fd53e51e679643f29293229927b8f1577563a10` |
| `OLY_E_120_1400_0000_0000.BIN` / `0x1400` | `ff9d302318ecf6e06c0b31c181fc6a185e93623e819749db31cec7977fa92052` |

Beide haben laut Inventar 69.599.232 Bytes und drei Komponenten:

| Typ | Payload-Bytes | Containeradresse | Befund |
| --- | ---: | --- | --- |
| `0x100` | 21.364.672 | `0x40300000` | Main; Build 1300 bzw. 1400, unterschiedliche Hashes |
| `0x101` | 27.262.912 | `0x41760000` | Gleicher Payload-Hash in beiden Stockreferenzen |
| `0x106` | 20.971.456 | `0x43160000` | Unterschiedliche Payload-Hashes zwischen den Versionen |

Das Inventar nennt für 1.4 auch eine OM Digital Solutions Downloadadresse.
Sie wurde nicht aufgerufen; heutige Erreichbarkeit und Herkunft wurden nicht
extern verifiziert. Ein passender Dateiname reicht als Identitätsprüfung nicht.

[Historische Vergleiche](../provenance/historical-patches.json) dokumentieren für
beide Versionen zwölf geänderte Main-Bytes in einem zusammenhängenden Bereich:
1.3 bei **dekodiertem Main-Offset** `0x50d50c`, 1.4 bei `0x50d52b`. Encodiert sind
es jeweils 16 geänderte Bytes einschließlich Prüfsumme. Andere Payloads und
Metadaten bleiben laut Quelle gleich. Diese Einträge enthalten keine E120-
HSL-Änderung und belegen für sich auch nicht die semantische Wirkung der zwölf
Bytes. Die tieferen nativen Tests im historischen Kapitel betreffen andere
Modelle; deren Ergebnisse werden hier nicht auf E120 übertragen.

Die [Disassembly-Metadaten](../provenance/disassembly-windows.json) enthalten
E120-1400-Fenster für Einstieg `0x60021020…0x60021114` und
`client_and_precheck` bei `0x60eb8522…0x60eb8778`. Sie sind an den Main-Hash
`309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39` gebunden.
Die eigentlichen Listings sind nicht enthalten. Das ist ein Ausgangspunkt für
spätere MN103-Analyse, keine jetzt überprüfte Ladeabbildung oder Recovery-Zusage.

## Was der PEN-F-HSL-Hack tatsächlich macht

Gelesen wurden Buildskript, Manifest, HSL-/Struktur-/Validierungsdokumentation
und zentrale Assembly-Pfade für Bildparameter, Speicherung, Transport und RAW.

| Teil | Technische Bedeutung | E120-Portierungsbedarf |
| --- | --- | --- |
| OE-Container | 16-Byte-Permutation + XOR, additive 32-Bit-Prüfsumme, Metadatenprüfung | Formatwerkzeug ist wiederverwendbar; exakte E120-Identität bleibt Pflicht |
| Stock-COLOR-Builder | PEN-F-Tabelle: 12×28 Bytes, zehn LUTs, Trailer = 3.028 Bytes | E120-Tabelle, Verbraucher und tatsächliche Parametereffekte finden |
| Image-Parameter-Hook | Läuft nach Stock-Builder, ergänzt H/L; erhält Saturation und Registerkontext | E120-Aufrufkonvention, Kontext, Rücksprung, Speicher und Laufzeitabbildung neu belegen |
| Editor + Speicherung | H/S/L-Auswahl, Wertebereich ±7; markierte H/L-Zellen im nativen Settings-System | Kein belegtes E120-Gegenstück zu PEN-F-COLOR-Profilen/IDs; keine Speicherplätze übernehmen |
| Bildbesitz/Transport | Schnappschüsse pro Capture-/Preview-Owner, Übergabe in den Bildauftrag | Lebenszyklen, Nebenläufigkeit, Preview/Foto/Video separat verstehen |
| RAW/ORF/Backup/Wi-Fi | Weitere Verbraucher und Schnittstellen derselben Daten | Eigene Portierungsarbeit; nicht für den ersten Daten-PoC nötig |

PEN-F hat in der geprüften Version vier Container-Komponenten; E120 hat drei.
PEN-Fs Main-Containeradresse `0x403a0000` und COLOR-Tabelle `0x60622d74` sind keine
E120-Adressen. Selbst gleiche Main-Länge beweist keine Kompatibilität.
`compare_color_generations.py` vergleicht PEN-F, E-P7 und OM-3, **nicht E120**.
Der tief untersuchte PEN-F-Pfad betrifft den COLOR-Modus; gewöhnliche Picture
Modes nutzen zusätzlich andere Controls, u.a. sechsachsige Hue-/Saturation-
Parameter. Daher ist ein vorhandener Picture Mode ein sinnvoller E120-Einstieg,
ohne einen kompletten PEN-F-Editor vorauszusetzen.

Der PEN-F-Builder fordert exakt Stock-3101, überprüft ursprüngliche Bereiche,
Assembler-Ausgabe, Überlappungen, Gesamt-Payloads und Release-Hash. GNU MN103-
Binutils sowie Stock sind nötig. Er wurde hier **nicht ausgeführt**. Ebenso
wurden weder native Emulatorprobes noch hardwareabhängige Tests ausgeführt.
Die 63 Standardtests benutzen synthetische Container, Modellhilfen und einen
simulierten Wi-Fi-Client; der optionale Loopbackserver war nicht aktiviert.

## Machbarer erster Firmware-PoC

Arbeitsannahme: Einen bereits existierenden Picture Mode auf E120 finden und
einen dort tatsächlich konsumierten Farbkoeffizienten ändern. Zunächst ein
einziger H- oder L-Halbwortwert in einer bestehenden Tabelle, ohne neue GUI,
neuen Code oder persistente Einstellung. Das begrenzt die Zahl unbekannter
Schnittstellen. Ein statischer Tabellenwert kann trotzdem mehrere Modi oder
Bildpfade beeinflussen; alle Verweise und Übergänge müssen untersucht werden.

Diese Annahme ist **noch nicht bestätigt**. Falls E120 einen anderen
Farbpfad verwendet, muss zunächst dessen sechsachsiger oder anderer nativer
Parameter verstanden werden. Einfach dieselben Offsets oder die PEN-F-Slider-
Skalen zu verwenden wäre kein Port.

Der jetzt ausgeführte PoC ist die überprüfbare Vorstufe: H/L-Konvertierung,
Sektorabbildung, gezielte binäre Änderung, vollständiger Differenznachweis,
Prüfsummenprüfung und Rücknahme an selbst erzeugten Daten. Er zeigt weder einen
Bildlook noch die Ausführung einer einzigen echten E120-Instruktion.

## Meilensteine mit Abnahmekriterien

| Schritt | Status | Konkretes Abschlusskriterium |
| --- | --- | --- |
| M0: Quellen und reproduzierbares Labor | Erledigt | Gepinnter Clone, separater Branch, Quellenbefunde, Tests, synthetischer H/L-PoC |
| M1: Exaktes E120-Stock lokal prüfen | Werkzeug fertig, reale Eingabe fehlt | Autoritativ bezogene Datei, SHA-256/Komponenten/Roundtrip stimmen; Herkunft dokumentiert |
| M2: Bildpfad kartieren | Offen | Load-/Runtime-Abbildung, Picture-Mode-Dispatch, Tabelle, H/S/L-Felder und Verbraucher mit Disassembly nachgewiesen |
| M3: Nativer Offline-PoC | Offen | Ein Koeffizient in dekodierter Kopie geändert; native Routine konsumiert ihn; andere Modi, Nachbarfelder und Parameterübergaben kontrolliert |
| M4: Vollständige Portierungsentscheidung | Offen | Befund zu GUI, Speicherung, RAW, Preview/Video, Tabellen-Sharing und nicht emulierter ISP-Wirkung; begründetes Go/No-go |

Ein vollständiger Editor ist ein erheblich größeres Reverse-Engineering-Projekt
als eine statische Tabellenänderung. Eine belastbare Aufwandsschätzung ist erst
nach M2 möglich; vorher sind weder ein schneller Port noch ein erfolgreicher
Hardware-Hack zugesichert. M2/M3 können weiterhin rein offline stattfinden.
Hardwaretests wären ein eigener, später ausdrücklich zu beauftragender Schritt.

## Unbekannte Voraussetzungen und Risiken

- Installierter Firmwarestand der konkreten Kamera unbekannt; für diese Phase irrelevant,
  für spätere Hardwarearbeit zwingend zu bestimmen.
- Keine lokale, unabhängig bestätigte E120-Originalfirmware vorhanden. Der Katalog
  liefert erwartete Identitäten, ersetzt aber nicht Herkunftsnachweis und lokale Prüfung.
- Keine bestätigte E120-HSL-Tabelle, Parameter-Skalierung, Picture-Mode-Zuordnung,
  GUI-/Settings-Struktur, freien Codebereiche oder sichere Recovery-Prozedur.
- MN103-CPU-Emulation bildet die ISP-Pixelrechnung nicht ab. Gute Prüfsummen und
  bestandene Tests beweisen weder sichtbare Bildwirkung noch Boot-/Flashsicherheit.
- Bereits Upstream dokumentiert einen PEN-F-Ausrichtungsfehler, den die Emulation
  nicht erkannte, und Grenzen der Wiederherstellung nach Startfehlern.
- Upstream-Lizenzumfang ist begrenzt. Die neue MIT-Lizenz gilt nur für unsere
  eigenen Ergänzungen; keine Firmware oder vorhandene Fremdquelle wird umlizenziert.

Nächster sinnvoller Schritt ist M1 mit unabhängig bestätigter E120-1.4-Datei,
anschließend rein lesende Analyse des Bildpfads. Das Labor ist dafür vorbereitet;
in dieser Offline-Phase wurden keine Firmware-Downloads oder Kameratests begonnen.
