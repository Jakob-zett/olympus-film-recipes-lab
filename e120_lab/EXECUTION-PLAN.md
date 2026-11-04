# E120: aktueller Weg zum separat freizugebenden Kameratest

Stand: 4. November 2026. **Offline blockiert; nicht ladebereit.** Die vollständige Zielsetzung
bleibt erhalten: Myset-Auswahl mit Farbe/HSL, Tonkurve, Weißabgleich und
Körnung; qualifizierter Start-/Speicher-/Ladeweg und reproduzierbarer Review.
Keine Kamera, USB-/SD-Geräteoperation oder Firmwareinstallation. Original-
Downloads sind erlaubt; Kameraaktionen benötigen später eine getrennte Freigabe.

## Verbindliche Architektur

Aktueller Zweig: `experiment/e120-oem-mode-reuse`. Kandidat Main
`fb6b2320ee2efe2c85ae71d5b6d6a410a5247602b7e737abdbca3475dceebede`,
vollständiger Container
`96ecf0fd58daa4f67cce9188542401c07f9ac33a60bf360be31eaa4b9a7cec0d`.
Labor: exakt E1201.4; Kamera zuletzt vom Nutzer mit1.2 angegeben.

Die zwei technischen Definitionen verwenden gültige originale Rohmodi2/4
(öffentliche Werte1/5). Originale Myset-Bänke speichern und laden diese Werte;
die originale Aufnahme erfasst sie in den Metadaten. Der OEM-Adapter liest
dort den Modus. **Kein privates Myset-Feld und kein zusätzlicher Save-/Recall-
Hook werden benötigt.** Die früheren Marker-/Zellarchitekturen sind archiviert.
[Aktueller Datenweg](OEM-MODE-RECIPES.md).

Die Spender-Modi wirken auch außerhalb von Mysets. Ihre endgültige Belegung
und Verwendung in Myset4 sind offen. A/B sind technische Testwerte, keine
abgestimmten Classic-Chrome-/Classic-Negative-/Acros-Looks. Ein Kameraeditor
für frei veränderliche eigene Parameter und vollständige Fuji-Parität sind
nicht als fertig markiert.

## Was besteht, was noch nicht

| Vertrag | Belegter Stand | Offene Grenze |
|---|---|---|
| Save/Recall/Selektor | Originaler kompletter Bank-Save; zusammengesetzte originale Load-/Filter-/Kopier-/Commit-Kette; bildgebundene Modusauswahl vor CREATE | Vollständiger ursprünglicher UI-Core und Queue-/Antwortablauf |
| Verarbeitung | A/B Command22-Konverter/Prepare kehren zurück; WB-Quellshift wird wiederhergestellt; vier isolierte Verbrauchergruppen bestehen | Gekoppelte kind0-Konfiguration stoppt bei `0x60134383`; Stock ebenso. Keine vollständige Pixel-/JPEG-Kette |
| Native Numerik | Originaler Caller/Registerfluss und alternative Opcode-Decodings sind belegt | SoC-spezifische Bedeutung von UDF14/Operand64; keine universelle Zuordnung im Primärhandbuch |
| Myset-Systemaufruf | Originaler Journal-/Task-ID-Schreiber; native CPU1/2-Binder und bedingte Inbox-Schreiber; Klon mit ausschließlich vier nativ erzeugten CPU1-Zeigerbytes; 270 Wait-Instruktionen | Laufender Peer-Inboxinhalt bei `0xa1c64b70`; danach noch Objekt-/Zähler-/Queue-/Peervertrag. Kein vollständiger Taskstart oder Wait-/Core-Return |
| Start/Container | Elf Original-Konstruktoren, Loader-Callback mit exakten Bytes, unabhängig reproduzierter Container; Originalprüfer akzeptiert Kandidat im Validierungsmodus ohne Schreibanforderung | Physischer Start, Cache/MPU/DMA, Eigentum/Lebensdauer des erweiterten Abschnitts und tatsächliche Zustellung |
| Speicher | Erweiterter Abschnitt3 bis `0x60665000`; logische Bytezählung stimmt | 18 lokale Referenzen offen; Abstand zum nächsten Abschnitt ist kein Freiraum-/Ownership-Beweis |
| SD-Software | Originale Main-DATA-Anforderung verbindet das Array mit E120/G120/H120/W120 | Physischer Einstieg, Updateannahme und fehlgeschlagener Boot-/Recoveryfall |

Aktuelle Einzelresultate, Einschränkungen und Review: [READINESS.md](READINESS.md).

## Nächste begrenzte Entscheidungen

Aktuelle Entscheidungsproben sind abgeschlossen. Der
[Blockeraudit](OFFLINE-BLOCKER-AUDIT.md) belegt die wiederkehrende fehlende
Plattform-/Peer-/Recovery-Voraussetzung. Ohne neue Primär- oder unabhängig
reproduzierbare Hardwareevidenz werden diese Pfade nicht weiter aufgefüllt.

1. **Fremde CPU-Schnittstelle – zwei Probes abgeschlossen:** Native Binder und
   bedingte Inbox-Schreiber sind in vier Füllwert-/CPU-Fällen geprüft. Nur der
   CPU1-Zeiger wurde angeschlossen; der Wait stoppt jetzt vor Read32
   `0xa1c64b70` bei `0x60031f71`. Die Laufzeit-Inbox bleibt unbekannt.
   Kaltstart-FF, Gate-Zulassung, Scheduler- oder Peererfolg werden nicht
   übertragen. Ohne neue Lifecycle-Primärevidenz endet die UI-Fortsetzung hier.
   Kein allgemeiner RTOS-Nachbau und keine weitere Probe mit denselben Inputs.
2. **Numerische Schnittstelle:** Nur neue implementierungsspezifische
   Primärevidenz kann `0x60134383` schließen. Keine geratenen IEEE-Werte,
   kein NOP und kein Architekturschalter auf Grundlage alternativer
   Disassembly. Stock- und Acht-Felder-Metadatenkontrollen sind abgeschlossen;
   sie werden ohne neue Eingänge nicht wiederholt.
3. **Loader/Recovery:** Den originalen Post-Read-/Cache-/MPU-Vertrag und den
   tatsächlichen Start des SD-Clients verfolgen. Nur belegte Quell-/Ziel-/
   Längen- und Kontrollverträge weiterprüfen. Keine geratenen Flush-Aufrufe
   oder zusätzliche Rawword-Klassifikation ohne Bezug zu Ownership.
   Ergebnis der aktuellen zwei Pfade: `per_dbg_sup_setting` und sein
   Register-Writer sind identifiziert, kein Cache-/MPU-Beweis. Strikter
   Controllerzugriff benötigt unbekannten Zustand von `0x99700000`; zwei
   Task95-Callerpfade liefern keinen tatsächlichen Boot-/Recoverytrigger.

Je Hypothese höchstens zwei gezielte Entscheidungsproben. Native Initialwerte
müssen aus Originalcode/ROM stammen; Ausgabebereiche bleiben bis zum echten
Writer-Return nur schreibbar. Reale laufende Zustände werden nicht durch
Startup-Defaults ersetzt. Kein neuer `skip_service`-Erfolg für Semaphore54,
Transport, Peer oder Reply. Verifizierte laufende Prozesse werden über denselben
Handle fortgesetzt, nicht wegen Beobachtungs-Timeouts neu gestartet.

## Vor einer späteren Freigabe

Firmwareidentität herstellen (bestätigte1.4 oder eigener1.2-Port), tatsächliche
Myset-/Aufnahmekette und Eingangsformate qualifizieren, Spenderwahl festlegen,
physische Platzierung/Kohärenz und E120-Zustellung/Rückweg belegen. Der erste
freigegebene Kameratest soll dann Boot, Auswahl, RAW/JPEG, A/B-Effekt,
Rückkehr und Neustartverhalten beobachten. Fotografische Abstimmung und der
freie Editor bleiben eigenständige unerledigte Anforderungen.

Der [Kamera-Testplan](E120-CAMERA-TEST-PLAN.md) enthält Vorbedingungen und
Abbruchpunkte; er ist keine Updatefreigabe. Acht Review-Regressionstests
ersetzen keinen Gesamtablauf. Das Ziel bleibt offen.

Ältere, teils widersprüchliche Zwischenstände sind unverändert in
[EXECUTION-PLAN-HISTORY.md](EXECUTION-PLAN-HISTORY.md) erhalten und dürfen
nicht als aktuelle Architekturentscheidung verwendet werden.
