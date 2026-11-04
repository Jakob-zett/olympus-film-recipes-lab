# E120: Stand bis zum separat freizugebenden Kameratest

Stand: 4. November 2026. **Noch nicht ladebereit.**
Der aktuelle Code und die vollständige Paketidentität bleiben unverändert.
Der [Review](../generated/E120-OEM-Review-fb6b2320ee2e-parallel-final/README.md)
baut den Kandidaten unabhängig neu und bindet die folgenden Nachweise.
Format8 enthält 38 geprüfte Dateien und 97 aktuelle Quellbindungen; acht
Review-Regressionstests bestehen. Die Kamerafreigabe bleibt `pending` mit elf
offenen Anforderungen. Der Kandidaten-Code wurde in dieser Runde nicht geändert.

| Anforderung | Derzeitige Evidenz | Noch offen |
|---|---|---|
| Zwei bildgebundene Testdefinitionen mit HSL, Ton, WB und Korn | Native A/B-Verbraucher, Wiederholung, Cache-Rückkehr, Owner-Freigabe und unveränderliche Definitionen bestehen. [Cache](evidence/oem-cache.json) | Vollständige Aufnahme mit gültigem Quellkontext und tatsächliche Pixelwirkung |
| Vollständiger Konverter/Prepare und Rezept-WB | Der Originalempfänger erzeugt den per-Handle-Kontrolldatensatz. Beide A/B-Konverter kehren mit0 zurück; WB-Gains und Wiederherstellung der Quellverschiebung bestehen. [Qualifikation](evidence/oem-converter-qualified.json) | Auf Command22/Labor-Records begrenzt. Vollständiger Payload-/Queue-Aufbau und andere tatsächliche Aufnahmebefehle bleiben offen |
| Konverter und alle Konfigurationsverbraucher auf demselben Job | Beide A/B-Jobs laufen vom Header bis zum Converter-Return. Auch die [bytegenaue Stock-Gegenprobe](evidence/oem-stock-configuration.json) stoppt anschließend bei `0x60134383`; ihre Main-Bytes bleiben unverändert. [Nativ erfasste Rezeptparameter](evidence/oem-recipe-metadata.json) ändern diese Grenze für A/B ebenfalls nicht. | E120-Numerik/ABI dieses Befehls ist unqualifiziert. Der gemeinsame Stock-Stopp belegt keinen Patchfehler und ersetzt keinen Gesamtpfadnachweis. Die acht Rezeptgruppenfelder sind als alleinige Ursache ausgeschlossen; andere Quellfelder bleiben offen |
| Myset-Auswahl und kompletter Abruf | Originaler Slot-Initialisierer, Diagnose-Reset und fünf originale Belichtungsaufrufe laufen mit nur einer Nachrichteninjektion. 15 Ausgabekopien kehren zurück; beide Sperren sind gelöst. [Neueste UI-Fortsetzung](evidence/myset-repeated-exposure.json) | Core stoppt bei `0x602ca76e`, Write `0x618717fa` im Display-RPC-Journal; Current raw2, ACTIVE raw0. Echter Queue-/Empfänger-/Antwortvertrag, vollständiger Bank-/UI-Abschluss und Queue-Zustellung fehlen |
| Softwarestart und Verpackung | Elf Original-Konstruktoren, Loader-Callback mit exakten Dateibytes, vollständiger Container-Neuaufbau und originale Prüfannahme im Validierungsmodus bestehen. | Physischer Start, Cache-Sichtbarkeit, Lebensdauer und Eigentum des erweiterten Bereichs |
| Speicherplatzierung | Ein zusätzlicher Treffer ist durch den Original-Getter und seine 255-Einträge-Grenze als Pointerzellen-Überlappung erklärt. [Reproduzierbare Prüfung](evidence/rom-pointer-anchor.json). 18 Treffer bleiben offen: 6 Main, 11 Ressourcen, 1 Component101. | Keine physische Freiraumfreigabe; numerische Lücke zum nächsten Abschnitt und lokale Trefferklassifikation sind kein Ownership-Beweis |
| Kamerabasis | Body laut Nutzer 1.2, Entwicklung exakt E120 1.4. | Verifizierte 1.4-Basis oder gesonderter 1.2-Port; noch kein Update ausgeführt |
| Laden des modifizierten Pakets | Native Softwarevalidierung kennt die exakten Kandidatenbytes. Die bestehende Provenienz enthält historische E1201.4-Modifikationen; originale Firmware enthält `E120????BIN` und einen Updater-Client. [Modellspezifische Evidenz](E120-DELIVERY-EVIDENCE.md) | Vollständige Bindung der Laufzeit-Patternarrays, physischer Einstieg und Zustellung dieses Kandidaten bleiben unbewiesen. Historische Dateinamen und der offizielle Stock-Updater allein belegen diesen Weg nicht |
| Rückkehr/Wiederherstellung | Stock-Datei und Hash sind vorhanden; [Testplan](E120-CAMERA-TEST-PLAN.md) beschreibt Vorabbedingungen und Abbruchpunkte. | Physisch erreichbarer E120-Recovery-/Update-Einstieg; PEN-F-Dokumentation ist kein E120-Rettungsbeweis |
| Bedienbelegung | Vorläufige native Rohmodi2/4 können A/B auswählen und in ursprünglichen Bankdaten gespeichert werden. | Endgültige Spender-Modi und deren Verwendung in Myset4. Der Austausch wirkt auch bei direkter Auswahl außerhalb von Myset |

## Was der erste Hardwaretest erst beobachten soll

Ein späterer freigegebener Test soll Boot, tatsächlichen Myset-/Moduswechsel,
JPEG/RAW-Erzeugung, A/B-Unterschiede, Rückkehr zum Originalzustand und Verhalten
nach Neustart prüfen. Diese Beobachtungen werden nicht als bereits erledigte
Vorabnachweise ausgegeben. Das Projekt hat keine Kamera angesprochen oder
beschrieben.

## Fotografisches Ziel und Bedienung aller Regler

Die aktuellen A/B-Daten sind technische Vergleichswerte. Classic Chrome,
Classic Negative und Acros sind noch nicht fotografisch abgestimmt. Ihre
Nähe zu den Vorbildern und die sichtbare Körnung sind nicht kameraseitig
validiert. Die vier geprüften Parametergruppen beweisen keine vollständige
Fuji-Parameterparität.

Die Definitionen liegen derzeit fest im Build. Ein neuer Kameraeditor zum
freien Bearbeiten sämtlicher eigenen Rezeptparameter ist noch nicht vorhanden.
Das bleibt vom ersten technischen Kameratest und der späteren Look-Abstimmung
zu unterscheiden; die ursprüngliche Anforderung wird nicht als erfüllt markiert.

## Nächste begrenzte Arbeit

1. Die genaue numerische E120-Instruktionssemantik/ABI bei `0x60134383`
   belegen. Alternative AM33-2-Disassembly allein rechtfertigt weder einen
   Architekturschalter noch erfundene FPU-/Konvertierungswerte.
2. Den konkreten Display-Vertrag an `0x618717fa` behandeln: API
   `api_disp_Set_Disp_Color_Mode`, Queue `0x92`, Command `0x1b`, Payload2,
   Semaphore54. Vorhandene Handler-/Antwortproben und ein modellierter Peer
   beweisen keine tatsächliche Queue-Zustellung; ein schreibbares Journalbyte
   allein wäre keine Lösung. Reale registrierte Objekte dürfen weiterhin
   nicht durch Defaults ersetzt werden.
3. Für Speicherbesitz und Kandidatentransport konkrete E120-Evidenz beschaffen.
   Weitere zufällige Disassembly-Rohwortdeutungen ersetzen diese Verträge nicht.

Je Hypothese weiterhin höchstens zwei gezielte Probes. Keine Kameraaktion
ergibt sich aus diesem Dokument; das Gesamtziel bleibt offen.
