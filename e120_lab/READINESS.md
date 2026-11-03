# E120: Stand bis zum separat freizugebenden Kameratest

Stand: 3. November 2026. **Noch nicht ladebereit.**
Der aktuelle Code und die vollständige Paketidentität bleiben unverändert.
Der [Review](../generated/E120-OEM-Review-fb6b2320ee2e-converter-wb-final/README.md)
baut den Kandidaten unabhängig neu und bindet die folgenden Nachweise.

| Anforderung | Derzeitige Evidenz | Noch offen |
|---|---|---|
| Zwei bildgebundene Testdefinitionen mit HSL, Ton, WB und Korn | Native A/B-Verbraucher, Wiederholung, Cache-Rückkehr, Owner-Freigabe und unveränderliche Definitionen bestehen. [Cache](evidence/oem-cache.json) | Vollständige Aufnahme mit gültigem Quellkontext und tatsächliche Pixelwirkung |
| Vollständiger Konverter/Prepare und Rezept-WB | Der Originalempfänger erzeugt den per-Handle-Kontrolldatensatz. Beide A/B-Konverter kehren mit0 zurück; WB-Gains und Wiederherstellung der Quellverschiebung bestehen. [Qualifikation](evidence/oem-converter-qualified.json) | Auf Command22/Labor-Records begrenzt. Vollständiger Payload-/Queue-Aufbau und andere tatsächliche Aufnahmebefehle bleiben offen |
| Konverter und alle Konfigurationsverbraucher auf demselben Job | Beide A/B-Jobs laufen vom Header bis zum Converter-Return. [Verbundene Probe](evidence/oem-connected-recipes.json) | Der anschließende kind0-Konfigurationslauf stoppt für beide bei Opcode `0x60134383`. Seine E120-Numerik/ABI ist nicht qualifiziert; die einzelnen früheren Verbrauchertests ersetzen diesen Gesamtpfad nicht |
| Myset-Auswahl und kompletter Abruf | Native Bankspeicherung und zusammengesetzter Recall bestehen. Snapshot-Clear-Szenario und Originaldefaults für den bereits unregistrierten Softwarefall wurden angeschlossen; Registrierung bleibt0. [Neueste UI-Grenze](evidence/myset-object-defaults.json) | Core stoppt bei Read `0x618a8028`, Current raw2, ACTIVE raw0, Semaphore26 gehalten. Kein vollständiger Bank-/UI-Abschluss und keine Queue-Zustellung |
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

1. Die genaue numerische E120-Instruktionssemantik/ABI bei `0x60134383`
   belegen. Alternative AM33-2-Disassembly allein rechtfertigt weder einen
   Architekturschalter noch erfundene FPU-/Konvertierungswerte.
2. Den Produzenten des nächsten fehlenden UI-Parameters bei `0x618a8028`
   feststellen. Der vorherige Fallback bleibt ein unregistrierter Softwarefall;
   reale registrierte Objekte dürfen nicht durch Defaults ersetzt werden.
3. Für Speicherbesitz und Kandidatentransport konkrete E120-Evidenz beschaffen.
   Weitere zufällige Disassembly-Rohwortdeutungen ersetzen diese Verträge nicht.

Je Hypothese weiterhin höchstens zwei gezielte Probes. Keine Kameraaktion
ergibt sich aus diesem Dokument; das Gesamtziel bleibt offen.
