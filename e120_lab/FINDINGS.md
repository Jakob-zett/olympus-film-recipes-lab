# E120: technischer Befund und Arbeitsplan

Quellenstand: Upstream `539fcf1`, lokal gelesen am 25.10.2026.
Die erste Etappe verwendete nur das Repository. Nach ausdrücklicher Freigabe
wurden E120 1.4 und PEN-F 3101 offiziell bezogen und lokal vollständig geprüft.
Für E120 1.3 und historische modifizierte Dateien bleiben die Angaben reine
Upstream-Evidenz. Der aktuelle [native PoC](NATIVE-POC.md) ergänzt diese Befunde.
Die [Pipeline-Fortsetzung](PIPELINE.md) belegt zusätzlich den nativen Packer,
Besitzerverknüpfung, höhere Konfiguration und E120-Bankauswahl. Die RAM-Tabelle
`0x615dff78` wurde inzwischen aus dem nativen Start-Leseauftrag hergeleitet.
Aktuell ist der [überarbeitete Kandidat samt Paketprüfung](DELIVERY.md);
der vorherige Record-0-Edit ist wegen eines benachbarten LUT-Transfers verworfen.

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
Die direkte unsignierte URL lieferte HTTP 403. Der offizielle öffentliche
Katalog lieferte den vorgesehenen temporären Download-Link; darüber wurde
die Datei bezogen. Vollständiger Hash, Komponenten und Roundtrip stimmen.
Ein passender Dateiname allein reicht weiterhin nicht als Identitätsprüfung.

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
Die ursprünglichen Listings sind nicht enthalten. Inzwischen wurden eigene
begrenzte Listings des Bildpfads erzeugt; [Fenster und Hashes](evidence/address-map.json)
sind dokumentiert. Das ist keine Recovery-Zusage oder vollständige Ladeprüfung.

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
Binutils sowie Stock sind nötig. Der Release-Builder wurde hier **nicht ausgeführt**.
GNU-Emulator und Disassembler wurden lokal gebaut; native E120-Probes laufen
nun zusätzlich. Die 63 Standardtests benutzen synthetische Container,
Modellhilfen und einen simulierten Wi-Fi-Client; der optionale Loopbackserver
war nicht aktiviert. Hardwareabhängige Tests wurden nicht ausgeführt.

## Machbarer erster Firmware-PoC

Arbeitsannahme: Einen bereits existierenden Picture Mode auf E120 finden und
einen dort tatsächlich konsumierten Farbkoeffizienten ändern. Zunächst ein
einziger H- oder L-Halbwortwert in einer bestehenden Tabelle, ohne neue GUI,
neuen Code oder persistente Einstellung. Das begrenzt die Zahl unbekannter
Schnittstellen. Ein statischer Tabellenwert kann trotzdem mehrere Modi oder
Bildpfade beeinflussen; alle Verweise und Übergänge müssen untersucht werden.

Diese Annahme ist für den **isolierten internen Modus 3** inzwischen nativ
bestätigt: Ein Feld der generischen HSL-Tabelle wird im Request-Builder und
anschließend im nativen Registerkopierer verarbeitet. GUI-Bezeichnung und
sichtbare Farbauswirkung sind noch offen. PEN-F-Adressen oder Slider-Skalen
werden nicht als E120-Adressen bzw. nachgewiesene E120-Regler übernommen.

Der erste PoC war die überprüfbare Vorstufe: H/L-Konvertierung,
Sektorabbildung, gezielte binäre Änderung, vollständiger Differenznachweis,
Prüfsummenprüfung und Rücknahme an selbst erzeugten Daten. Er zeigt weder einen
Bildlook noch die Ausführung einer einzigen echten E120-Instruktion.
Die zweite Etappe führt dagegen echte E120-Instruktionen isoliert aus und
belegt einen gezielten Datenfluss; die Grenzen stehen im [nativen Befund](NATIVE-POC.md).

## Meilensteine mit Abnahmekriterien

| Schritt | Status | Konkretes Abschlusskriterium |
| --- | --- | --- |
| M0: Quellen und reproduzierbares Labor | Erledigt | Gepinnter Clone, separater Branch, Quellenbefunde, Tests, synthetischer H/L-PoC |
| M1: Exaktes E120-Stock lokal prüfen | Erledigt für 1.4 | Offizieller Bezug, SHA-256, sämtliche Komponenten und Roundtrip stimmen |
| M2: Bildpfad kartieren | Konfiguration/Upload geprüft | Native Requests, Besitzerverknüpfung, vollständige Dirty-Masken-Konfiguration, LUT-Upload und Start-Leseaufträge geprüft; kompletter Aufnahme-Lebenszyklus offen |
| M3: Nativer Offline-PoC | Record-2-Kandidat qualifiziert | Ein Byte ändert −64→−39; 20 Konfigurationen, 40 Uploads, 448 Selector-Kombinationen und 22 Stabilitätsszenarien bestehen |
| M4: Paketvorbereitung | Review-Paket, Kamera noch ungeprüft | Native Annahme mit abgefangenen Schreibaufrufen; Main-only erfordert bestätigte Originalversion 1.4; physischer Test und Recovery offen |

Ein vollständiger Editor ist ein erheblich größeres Reverse-Engineering-Projekt
als eine statische Tabellenänderung. Eine belastbare Aufwandsschätzung ist erst
nach vollständiger Pipeline-Kartierung möglich; weder ein schneller Editor-Port
noch ein erfolgreicher Hardware-Hack sind zugesichert. Weitere Pipeline-Arbeit kann offline stattfinden.
Hardwaretests wären ein eigener, später ausdrücklich zu beauftragender Schritt.

## Unbekannte Voraussetzungen und Risiken

- Installierter Firmwarestand der konkreten Kamera unbekannt; für diese Phase irrelevant,
  für spätere Hardwarearbeit zwingend zu bestimmen.
- E120 1.4 ist offiziell bezogen und lokal geprüft; eine separate digitale
  Herstellersignatur wurde nicht verifiziert. Prüfsummen sind keine Signatur.
- Eine generische E120-HSL-Tabelle und ihr begrenzter Verbraucher sind belegt;
  visuelle Wirkung, GUI-Zuordnung, Regler-Skalierung, Speicherstruktur,
  freie Codebereiche und sichere Recovery bleiben offen.
- MN103-CPU-Emulation bildet die ISP-Pixelrechnung nicht ab. Gute Prüfsummen und
  bestandene Tests beweisen weder sichtbare Bildwirkung noch Boot-/Flashsicherheit.
- Bereits Upstream dokumentiert einen PEN-F-Ausrichtungsfehler, den die Emulation
  nicht erkannte, und Grenzen der Wiederherstellung nach Startfehlern.
- Upstream-Lizenzumfang ist begrenzt. Die neue MIT-Lizenz gilt nur für unsere
  eigenen Ergänzungen; keine Firmware oder vorhandene Fremdquelle wird umlizenziert.

Nächster sinnvoller Schritt ist die Verbindung des geprüften internen Requests
mit E120-Aufnahme/Preview und dem tatsächlichen Menüeintrag. Anschließend wären
Loader-/Lebenszyklusprobes nötig. Kameratests und Firmware-Installation bleiben
ausgeschlossen und sind keine Voraussetzung für den erreichten Offline-PoC.
