# E120: Stand bis zum separat freizugebenden Kameratest

Stand: 4. November 2026. **Noch nicht ladebereit.**
Der aktuelle Code und die vollständige Paketidentität bleiben unverändert.
Der [Review](../generated/E120-OEM-Review-fb6b2320ee2e-native-task-final/README.md)
baut den Kandidaten unabhängig neu und bindet die folgenden Nachweise.
Format9 enthält 45 geprüfte Dateien mit 114 aktuellen Quellbindungen; acht
Review-Regressionstests bestehen. Die Kamerafreigabe bleibt `pending` mit elf
offenen Anforderungen. Der Kandidaten-Code wurde in dieser Runde nicht geändert.

| Anforderung | Derzeitige Evidenz | Noch offen |
|---|---|---|
| Zwei bildgebundene Testdefinitionen mit HSL, Ton, WB und Korn | Native A/B-Verbraucher, Wiederholung, Cache-Rückkehr, Owner-Freigabe und unveränderliche Definitionen bestehen. [Cache](evidence/oem-cache.json) | Vollständige Aufnahme mit gültigem Quellkontext und tatsächliche Pixelwirkung |
| Vollständiger Konverter/Prepare und Rezept-WB | Der Originalempfänger erzeugt den per-Handle-Kontrolldatensatz. Beide A/B-Konverter kehren mit0 zurück; WB-Gains und Wiederherstellung der Quellverschiebung bestehen. [Qualifikation](evidence/oem-converter-qualified.json) | Auf Command22/Labor-Records begrenzt. Vollständiger Payload-/Queue-Aufbau und andere tatsächliche Aufnahmebefehle bleiben offen |
| Konverter und alle Konfigurationsverbraucher auf demselben Job | Beide A/B-Jobs laufen vom Header bis zum Converter-Return. [Bytegenaue Stock-Kontrolle](evidence/oem-stock-configuration.json) und [native Rezeptparameter](evidence/oem-recipe-metadata.json) erreichen dieselbe Grenze `0x60134383`. Der [Registerfluss](NUMERIC-ABI-DATAFLOW.md) ist jetzt am Originalcaller belegt. | Numerische Bedeutung des Befehls und der zurückgegebenen 32-Bit-Wörter bleiben unbekannt. Kein geratenes IEEE-/FPU-Modell. Die acht Rezeptgruppenfelder sind als alleinige Ursache ausgeschlossen; andere Quellfelder bleiben offen |
| Myset-Auswahl und kompletter Abruf | Originaler Journalschreiber erreicht Semaphore54. Der [native per-Record-Task-ID-Schreiber](evidence/task-header-id.json) ist mit zwei Füllwerten geprüft und an den [exakten Zustandsklon](evidence/myset-task-id-lookup.json) angeschlossen. Der Original-Wait läuft damit 268 Instruktionen weiter. Keine Objekt-/Zählwerte oder Rückgaben ergänzt; Originalzustand unverändert. | Neuer Stopp `0x60031f6b`, Read32 `0x8ff00008`: fremder CPU-Konfigurationsslot im Kernel-Gate-/Inboxpfad. Klon verändert Stack/Gatebytes und den nativen Task-ID-Ausgabebereich; kein vollständiger Taskstart oder Wait-/Core-/Myset-Return. Fremd-CPU-/Inbox-, danach Objekt-/Zähler-/Queue-/Antwortvertrag bleiben offen |
| Softwarestart und Verpackung | Elf Original-Konstruktoren, Loader-Callback mit exakten Dateibytes, vollständiger Container-Neuaufbau und originale Prüfannahme im Validierungsmodus bestehen. | Physischer Start, Cache-Sichtbarkeit, Lebensdauer und Eigentum des erweiterten Bereichs |
| Speicherplatzierung | Ein zusätzlicher Treffer ist durch den Original-Getter und seine 255-Einträge-Grenze als Pointerzellen-Überlappung erklärt. [Reproduzierbare Prüfung](evidence/rom-pointer-anchor.json). 18 Treffer bleiben offen: 6 Main, 11 Ressourcen, 1 Component101. | Keine physische Freiraumfreigabe; numerische Lücke zum nächsten Abschnitt und lokale Trefferklassifikation sind kein Ownership-Beweis |
| Kamerabasis | Body laut Nutzer 1.2, Entwicklung exakt E120 1.4. | Verifizierte 1.4-Basis oder gesonderter 1.2-Port; noch kein Update ausgeführt |
| Laden des modifizierten Pakets | Native Softwarevalidierung kennt die exakten Kandidatenbytes. Die [originale Main-DATA-Startanforderung](evidence/sd-pattern-owner.json) verbindet jetzt das SD-Client-Array mit E120/G120/H120/W120; Komponenten101-Annahme entfällt. Historische E1201.4-Modifikationen sind in der Provenienz erfasst. | Physischer Einstieg, Start-Erreichbarkeit und Zustellung dieses Kandidaten bleiben unbewiesen. Die native Anfrage verwendet repräsentierte Stock-Bytes; der Speicherdienst wurde nicht ausgeführt. Dateimuster allein beweisen keine sichere Installation |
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

1. Die genaue numerische E120-Instruktionssemantik bei `0x60134383`
   belegen. Alternative AM33-2-Disassembly allein rechtfertigt weder einen
   Architekturschalter noch erfundene FPU-/Konvertierungswerte.
2. Den fremden CPU-Konfigurationsslot `0x8ff00008` und den nachfolgenden
   Inboxvertrag aus den ursprünglichen Erzeugern ableiten. Keine angenommene
   leere Inbox, kein angenommener Zähler und kein Peer-Erfolg. Der spätere
   Display-Vertrag bleibt Queue `0x92`, Command `0x1b`, Payload2.
3. Für Speicherbesitz und Kandidatentransport konkrete E120-Evidenz beschaffen.
   Weitere zufällige Disassembly-Rohwortdeutungen ersetzen diese Verträge nicht.

Je Hypothese weiterhin höchstens zwei gezielte Probes. Keine Kameraaktion
ergibt sich aus diesem Dokument; das Gesamtziel bleibt offen.
