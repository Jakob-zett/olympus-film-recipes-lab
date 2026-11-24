# E120: Stand bis zum separat freizugebenden Kameratest

Die [Tonwertprobe vom 22. November](TONE-ONLY-PROBE.md) verfolgt eine
einzelne Tabellenänderung durch den Emulator und dokumentiert die
Voraussetzungen für den späteren JPEG-Vergleich. Die
[USB-Basisprüfung](USB-BASELINE.md) bestätigt die Geräteverbindung.

Stand: 4. November 2026. **Offline an externen Nachweisen blockiert; nicht ladebereit.**
Der aktuelle Code und die vollständige Paketidentität bleiben unverändert.
Der [Review](../generated/E120-OEM-Review-fb6b2320ee2e-debug-register-review/README.md)
baut den Kandidaten unabhängig neu und bindet die folgenden Nachweise.
Format11 enthält 53 geprüfte Dateien mit 132 aktuellen Quellbindungen; acht
Review-Regressionstests bestehen. Die Kamerafreigabe bleibt `pending` mit elf
offenen Anforderungen. Der Kandidaten-Code wurde in dieser Runde nicht geändert.
[Blockerprüfung und Voraussetzung für Wiederaufnahme](OFFLINE-BLOCKER-AUDIT.md).

| Anforderung | Derzeitige Evidenz | Noch offen |
|---|---|---|
| Zwei bildgebundene Testdefinitionen mit HSL, Ton, WB und Korn | Native A/B-Verbraucher, Wiederholung, Cache-Rückkehr, Owner-Freigabe und unveränderliche Definitionen bestehen. [Cache](evidence/oem-cache.json) | Vollständige Aufnahme mit gültigem Quellkontext und tatsächliche Pixelwirkung |
| Vollständiger Konverter/Prepare und Rezept-WB | Der Originalempfänger erzeugt den per-Handle-Kontrolldatensatz. Beide A/B-Konverter kehren mit0 zurück; WB-Gains und Wiederherstellung der Quellverschiebung bestehen. [Qualifikation](evidence/oem-converter-qualified.json) | Auf Command22/Labor-Records begrenzt. Vollständiger Payload-/Queue-Aufbau und andere tatsächliche Aufnahmebefehle bleiben offen |
| Konverter und alle Konfigurationsverbraucher auf demselben Job | Beide A/B-Jobs laufen vom Header bis zum Converter-Return. [Bytegenaue Stock-Kontrolle](evidence/oem-stock-configuration.json) und [native Rezeptparameter](evidence/oem-recipe-metadata.json) erreichen dieselbe Grenze `0x60134383`. Der [Registerfluss](NUMERIC-ABI-DATAFLOW.md) ist jetzt am Originalcaller belegt. | Numerische Bedeutung des Befehls und der zurückgegebenen 32-Bit-Wörter bleiben unbekannt. Kein geratenes IEEE-/FPU-Modell. Die acht Rezeptgruppenfelder sind als alleinige Ursache ausgeschlossen; andere Quellfelder bleiben offen |
| Myset-Auswahl und kompletter Abruf | Originaler Journalschreiber und per-Record-Task-ID-Schreiber sind angeschlossen. Vier [native CPU1/2-Fälle](evidence/foreign-cpu-startup.json) qualifizieren verschiedene Konfigurationsbinder und bedingte Inbox-Schreiber. Der [Wait-Klon](evidence/myset-foreign-binding.json) übernimmt nur vier CPU1-Zeigerbytes und läuft 270 Instruktionen; keine Inboxbytes/Zähler/Antworten ergänzt, Originalzustand unverändert. | Stopp `0x60031f71`, Read32 `0xa1c64b70`: tatsächlich benötigter fremder Inboxinhalt. Kaltstart-FF-Ausgabe beweist keinen leeren laufenden Peer. Hier ohne Lifecycle-/Gatevertrag stoppen; kein allgemeiner RTOS-Nachbau. Kein Wait-/Core-/Myset-Return |
| Softwarestart und Verpackung | Elf Original-Konstruktoren, Loader-Callback, Container-Neuaufbau und Validierungsannahme bestehen. Der [Register-Writer](evidence/loader-register-writer.json) schreibt nativ `0x60673000` nach `0x99700058`, `0x61104000` nach `0x9970005c`. Die [SDK-Bezeichnung](evidence/range-controller-source.json) lautet `per_dbg_sup_setting`. | Strikter voller Einstieg hält am ersten Read `0x99700000`. Debug-Support-Name/Encoding beweisen keinen Cache-/MPU-Vertrag, keine physische Sichtbarkeit oder Bereichs-Ownership. Kein Controllerzustand ergänzt |
| Speicherplatzierung | Ein zusätzlicher Treffer ist durch den Original-Getter und seine 255-Einträge-Grenze als Pointerzellen-Überlappung erklärt. [Reproduzierbare Prüfung](evidence/rom-pointer-anchor.json). 18 Treffer bleiben offen: 6 Main, 11 Ressourcen, 1 Component101. | Keine physische Freiraumfreigabe; numerische Lücke zum nächsten Abschnitt und lokale Trefferklassifikation sind kein Ownership-Beweis |
| Kamerabasis | Body laut Nutzer am 22.11.2026 offiziell auf 1.4 aktualisiert (zuvor 1.2); Entwicklung exakt E120 1.4. | Bestätigung über eine neue ORF (Software-Tag) oder Setup-Menü > Firmware noch nicht im Repo festgehalten |
| Laden des modifizierten Pakets | Native Validierung kennt die Kandidatenbytes. Die Main-DATA-Anforderung verbindet das SD-Array mit E120/G120/H120/W120. Der [SD-Eintrag](evidence/sd-entry-contract.json) ist CPU0-Task95/ID`0x5f`; die frühere Service60-Deutung ist verworfen. | Tatsächlicher Taskstart, physischer Trigger, Unabhängigkeit von geänderter Bildpipeline und Zustellung dieses Kandidaten bleiben unbewiesen. Keine sichere Installation aus Dateimustern oder Registrierung ableiten |
| Rückkehr/Wiederherstellung | Stock-Datei und Hash sind vorhanden; [Testplan](E120-CAMERA-TEST-PLAN.md) beschreibt Vorabbedingungen und Abbruchpunkte. | Physisch erreichbarer E120-Recovery-/Update-Einstieg; PEN-F-Dokumentation ist kein E120-Rettungsbeweis |
| Bedienbelegung | Vorläufige native Rohmodi2/4 können A/B auswählen und in ursprünglichen Bankdaten gespeichert werden. | Endgültige Spender-Modi und deren Verwendung in Myset4. Der Austausch wirkt auch bei direkter Auswahl außerhalb von Myset |

## Was der erste Hardwaretest erst beobachten soll

Ein späterer freigegebener Test soll Boot, tatsächlichen Myset-/Moduswechsel,
JPEG/RAW-Erzeugung, A/B-Unterschiede, Rückkehr zum Originalzustand und Verhalten
nach Neustart prüfen. Diese Beobachtungen werden nicht als bereits erledigte
Vorabnachweise ausgegeben. Die bisherige Geräteabfrage über MTP hat
ausschließlich Geräteinformationen gelesen.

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

Die aktuellen begrenzten Probes sind abgeschlossen. Ohne die im
[Blockeraudit](OFFLINE-BLOCKER-AUDIT.md) benannte neue Plattform-/Hardwareevidenz
werden dieselben Inputs nicht erneut ausgeführt und keine Ersatz-Erfolge
eingebaut. Die folgenden Anforderungen bleiben offen:

1. Die genaue numerische E120-Instruktionssemantik bei `0x60134383`
   belegen. Alternative AM33-2-Disassembly allein rechtfertigt weder einen
   Architekturschalter noch erfundene FPU-/Konvertierungswerte.
2. Die Quellen für einen tatsächlichen Peer-/Inbox-Lifecycle prüfen, bevor der
   UI-Klon fortgesetzt wird. Die beiden vereinbarten Probes (native Erzeuger,
   Anschluss nur des Zeigers) sind abgeschlossen. Kein wiederholtes Auffüllen
   mit Startup-FF und kein angenommener Zähler/Peer-Erfolg. Der spätere
   Display-Vertrag bleibt Queue `0x92`, Command `0x1b`, Payload2.
3. Für Speicherbesitz und Kandidatentransport konkrete E120-Evidenz beschaffen.
   Weitere zufällige Disassembly-Rohwortdeutungen ersetzen diese Verträge nicht.

Je Hypothese weiterhin höchstens zwei gezielte Probes. Keine Kameraaktion
ergibt sich aus diesem Dokument; das Gesamtziel bleibt offen.
