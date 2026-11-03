# E120: Stand bis zum separat freizugebenden Kameratest

Stand: 3. November 2026. **Noch nicht ladebereit.**
Der aktuelle Code und die vollständige Paketidentität bleiben unverändert.
Der [Review](../generated/E120-OEM-Review-fb6b2320ee2e-prepare-boundary/README.md)
baut den Kandidaten unabhängig neu und bindet die folgenden Nachweise.

| Anforderung | Derzeitige Evidenz | Noch offen |
|---|---|---|
| Zwei bildgebundene Testdefinitionen mit HSL, Ton, WB und Korn | Native A/B-Verbraucher, Wiederholung, Cache-Rückkehr, Owner-Freigabe und unveränderliche Definitionen bestehen. [Cache](evidence/oem-cache.json) | Vollständige Aufnahme mit gültigem Quellkontext und tatsächliche Pixelwirkung |
| Originaler Konverter bis zur Rezept-Übergabe | Originaler 368-Byte-Tabellen-Erzeuger aus 69 Records besteht unabhängige Q8-Prüfung. Stock und Kandidat erreichen die originale Prepare-Stelle. [Kandidat](evidence/oem-processing-tables.json), [Stock](evidence/oem-processing-stock.json) | Beide stoppen im Callback bei `0x604f3e2a`, weil `OUTER+4` keinen Quellzeiger enthält. Originalen vorgelagerten Context-Builder qualifizieren; kein erfundener Request |
| Myset-Auswahl und kompletter Abruf | Native Bankspeicherung und zusammengesetzter Recall bestehen. Der UI-Core `0x602991f1` erreicht die Belichtung mit erzeugtem Senderpaket und gehaltener Semaphore26. [Live-Grenze](evidence/myset-live-message.json) | Core kehrt nicht zurück: fehlender Snapshot-Read `0x618a9e4a`, Current raw2, ACTIVE raw0. Kein vollständiger Bank-/UI-Abschluss, keine Queue-Zustellung |
| Softwarestart und Verpackung | Elf Original-Konstruktoren, Loader-Callback mit exakten Dateibytes, vollständiger Container-Neuaufbau und originale Prüfannahme im Validierungsmodus bestehen. | Physischer Start, Cache-Sichtbarkeit, Lebensdauer und Eigentum des erweiterten Bereichs |
| Speicherplatzierung | 19 Rohworttreffer bleiben offen. Die sieben Main-Kontexte wurden erneut betrachtet, aber keine weiteren Grenzen oder Strukturen bewiesen. [Follow-up](evidence/oem-placement-followup.json) | Keine physische Freiraumfreigabe; numerische Lücke zum nächsten Abschnitt ist kein Ownership-Beweis |
| Kamerabasis | Body laut Nutzer 1.2, Entwicklung exakt E120 1.4. | Verifizierte 1.4-Basis oder gesonderter 1.2-Port; noch kein Update ausgeführt |
| Laden des modifizierten Pakets | Native Softwarevalidierung kennt die exakten Kandidatenbytes. | E120-spezifischer Transport für eine lokale Modifikation, einschließlich Modell-/Versionsprüfung. Der offizielle Stock-Updater allein belegt diesen Weg nicht |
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

1. Den ursprünglichen Produzenten von `OUTER+4` vor den Header-/Create-/
   Converter-Callern identifizieren. Die Rollen benachbarter Felder werden
   nicht aus einem anderen Cache-Layout übernommen.
2. Den bereits dokumentierten Original-Startup-Vertrag des fehlenden
   Exposure-Snapshots an den pausierten UI-Core anschließen, dessen Stack,
   Register und Sperren erhalten und am nächsten echten Ergebnis stoppen.
3. Für Speicherbesitz und Kandidatentransport konkrete E120-Evidenz beschaffen.
   Weitere zufällige Disassembly-Rohwortdeutungen ersetzen diese Verträge nicht.

Je Hypothese weiterhin höchstens zwei gezielte Probes. Keine Kameraaktion
ergibt sich aus diesem Dokument; das Gesamtziel bleibt offen.
