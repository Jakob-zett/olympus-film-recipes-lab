# Startprüfung für die E120-Rezepte

**Aktuell: beide A/B-Konverter kehren zurück.** [Konverter-/WB-Qualifikation](evidence/oem-converter-qualified.json).
Der originale Command22-Empfängertail setzt den fehlenden Kontrollzeiger aus
dem tatsächlich allozierten Handle. Die falsche Request-Puffer-Deutung ist
korrigiert. Native Gain-Berechnung und Wiederherstellung des Quell-WB bestehen.
Der folgende verbundene Konfigurationslauf ist noch nicht bestanden: beide
Jobs stoppen bei einem nicht qualifizierten numerischen Opcode `0x60134383`.

Der [aktuelle Review](../generated/E120-OEM-Review-fb6b2320ee2e-converter-wb-final/README.md)
enthält die vollständigen Konverter-/WB-Nachweise und die ausdrücklich
unvollständigen Konfigurations-/UI-Fortsetzungen. Die UI stoppt inzwischen am
Read `0x618a8028`; ihre Exposure-Sperre bleibt gehalten. Kein Kameratest erfolgt.
Die nachfolgenden Absätze bleiben als frühere Zwischenstände erhalten.

**Aktueller Stand vom 3. November:** [Anforderungsabgleich](READINESS.md).
Der originale Tabellen-Erzeuger schließt die letzte Parameterlücke vor Prepare
im geprüften Eingang. Sowohl Stock als auch Kandidat erreichen die reale
Prepare-Stelle und stoppen danach am gleichen fehlenden Callback-Kontext
`OUTER+4`. Die vollständige Aufnahme ist weiterhin offen.
Der verbundene UI-Core-Lauf hält seine Exposure-Sperre und stoppt vor dem
fehlenden Snapshot bei `0x618a9e4a`; es gibt keinen vollständigen Core-Rücklauf.

Der aktuelle [Review](../generated/E120-OEM-Review-fb6b2320ee2e-prepare-boundary/README.md)
verifiziert den unabhängigen Neuaufbau, zehn bestandene Teilnachweise, zehn
Grenzberichte und den gesonderten Kamera-Testplan. Der Firmwarekandidat bleibt
bytegleich. Die folgenden Absätze dokumentieren auch frühere Zwischenstände;
sie werden durch diesen aktuellen Absatz ergänzt.

**Korrigierter Testaufbau.** Der native Parameter-Accessor liefert Job +36.
Der bisherige Konverter-Ausschnitttest hatte hier die Jobbasis eingesetzt.
Die Nullsetzung bei `0x604f2d2d` trifft tatsächlich Job +5740, während der
WB-Quellshift bei Job +5704 erhalten bleibt. Die neu ausgeführten Speicherweg-
und Cacheproben prüfen beide Stellen getrennt, die temporären Rezept-Shifts,
deren Wiederherstellung und den neutralen Kontrollfall. Beide bestehen.
Der Firmwarekandidat bleibt bytegleich; geändert wurden Test und Nachweise.

**Vollständiger Konverter: Grenze jetzt reproduziert.** Die originale Header-
Vorbereitung und der Job-Konstruktor kehren unter den deklarierten Eingängen
zurück. Der Konverter stoppt bei einem nicht unterstützten Prozessorbefehl
`0x6013424a`, vor Prepare. Unvorbereitete Metadaten behalten teilweise `0xa5`.
Das ist ein offener Nachweis mit unvollständigen Eingängen, kein beobachteter
Kamerafehler. Eine zusätzliche Kontrolle mit dem originalen Reset-Fragment für
Metadaten +18598 umgeht diesen Befehl und erzeugt native WB-Basiswerte und Matrix.
Sie stoppte zunächst beim Scratch-Schreibzugriff auf `0x61892ed8`.
Sechs native Adress-/Löschfälle bestätigen jetzt die 102-Byte-Zeilen und ihre
Randmarkierungen. Die einmalige Fortsetzung mit der ausgewählten Zeile erreicht
einen weiteren Task-ID-Getter-Aufrufer bei `0x60509b6c`; dafür wird kein Ergebnis
erfunden. Prepare bleibt unerreicht. [Details und Reproduktion](OEM-CONVERTER-FRONT.md).
Die inzwischen nativ ausgeführten Task-Abfragen bestehen auf deklarierten
CPU0-/Task-Eingängen und zeigen zwei korrekte Kontext-Ablehnungen. Kandidat und
bytegenaue Originalfirmware erreichen anschließend dieselbe Diagnosegrenze
`0x08010004` vor Prepare. Das ist keine vollständige Aufnahmeäquivalenz.
Der bekannte Diagnoseaufruf kehrt inzwischen mit Originalcode unter expliziter
Ausgabeunterdrückung zurück; der ursprüngliche Status4 bleibt erhalten. Der
Konverter stoppt anschließend am noch fehlenden Laufzeitwert `0xa1c18188`.
Prepare und der vollständige Rücklauf bleiben unerreicht.
Der aktuelle [Review](../generated/E120-OEM-Review-fb6b2320ee2e-logger-getter/README.md)
trennt neun bestandene Reports von sechs Grenzberichten. Der Generator prüft
ihre Quellbindungen und baut den Kandidaten unabhängig erneut.

Der [Myset-Nachrichtenvertrag](MYSET-MESSAGE-CONTRACT.md) besteht für sechs
deklarierte Quellfälle: originale Paketbytes, Heap-Ränder, Queue-Envelope und
Handlerprefix. Zwei Pakete erreichen inzwischen auch den initialisierten
Belichtungszustand; der anschließende originale Getter kehrt zurück. Die Probe
betritt keine Live-Belichtungssperre. Queue-Zustellung, vollständiger Handler
und der Myset-Core-Rücklauf bleiben ausdrücklich unvollständig.

Der Platzierungsreview erklärt jetzt einen weiteren Rohworttreffer als
Überlappung eines MOV-Opcodes. Der tatsächliche Operand `0x60606647` zeigt auf
die vorhandene Diagnosezeichenfolge `aulDstAEOut[0]`. Unter den 23 gezielt
nachgeprüften Treffern sind damit vier lokal erklärt; **19 bleiben offen**.
Das ist keine physische Besitzfreigabe. [Bericht](evidence/oem-space-review.json)

**Aktueller Prüfstand.** Der nachgelagerte Kennungsentwurf konnte die erste Aufnahme noch mit dem ursprünglichen Look verarbeiten. Die direkte Neuberechnung beseitigt diese Abhängigkeit im geprüften Ablauf. Der aktuelle Link umfasst 1926 Codebytes. Die Rezeptdaten liegen unveränderlich bei `0x60662a00` und `0x60663a58`. Der originale Kaltstart erreicht mit seinen elf Konstruktoren den Bereitschaftszustand. [Prüfbericht](evidence/oem-cache.json)

Die unterstützten Kind-0-/Kind-3-Anfragen der nativen Grainy-Film-Schlüssel I/II erhalten eine vollständige Konfigurations-Neuberechnung. Damit werden auch A/B-Wechsel ohne vorherige Kennungsinitialisierung wirksam. Die getestete Rückkehr von A zur originalen Grainy-Film-Konfiguration im selben Companion stimmt mit einer frisch berechneten Originalkonfiguration überein. Die ursprünglichen Grainy-Film-Modi werden ebenfalls neu konfiguriert. Geschwindigkeit, vollständige reale Aufnahme und weitere Eingangsvarianten bleiben zu prüfen.

Die Probe mit alleinigen RGB-/Ton-/HSL-Refreshbits ließ bei der Rückkehr noch private Cachewerte zurück. Der vollständige Refresh hat diese Gegenprobe bestanden. Die reale Capture-Reihenfolge vor den getesteten Einstiegspunkten gehört weiterhin zur Hardware- und Integrationsprüfung.

Der aktuelle Main-Hash lautet `fb6b2320ee2efe2c85ae71d5b6d6a410a5247602b7e737abdbca3475dceebede`. Der vollständige Paket-Hash lautet `96ecf0fd58daa4f67cce9188542401c07f9ac33a60bf360be31eaa4b9a7cec0d`. Das vollständige Paket besteht die originale E120-Prüfung im Validierungsmodus. Eine veraltete Prüfsumme wird mit `0x3211` abgewiesen. Beide Läufe fordern null Speicher-Schreibvorgänge an. [Paketprüfung](evidence/oem-cache-preflight.json)

Die Kamera steht laut aktueller Menüablesung auf Firmware 1.2. Der Entwicklungsstand basiert auf 1.4. Die offizielle Herstellerliste führt 1.4 für die E-M10 II. Vor einem Kameraexperiment sind die Firmwarebasis, Spender-Modi und Verwendung in Myset 4 sowie die offenen Speicher- und Recovery-Fragen zu klären. Der vorhandene Mac läuft mit macOS 27.0.1, die Hersteller-Systemanforderungen nennen derzeit macOS 13–15 und 26. [Erfasster Kamerastand](evidence/camera-test-context.json)

Reproduktion:

```sh
PYTHONPATH=. python3 -m e120_lab.oem_cache_probe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/fresh-oem-cache \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json
PYTHONPATH=. python3 -m e120_lab.oem_review \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/fresh-oem-review
```

## Vorheriger Kennungsentwurf

Die nachfolgenden Ergebnisse beschreiben den zuvor geprüften Kandidaten `e5085beab6fb…` und erklären den Vergleich mit der aktuellen Variante.

Stand: 2. November 2026. Der aktuelle Entwurf reserviert die Rezeptkennungen innerhalb der bereits gehaltenen Olympus-Verarbeitungssperre. Der native Ladeablauf führt seine elf Original-Konstruktoren aus und setzt sein Ready-Bit, während die zusätzlichen Bildverarbeitungssperren und Zähler im Kaltstarttest ungemappt sind. Bis zur vollständigen Kennungsvergabe bleiben die ursprünglichen Spender-Modi aktiv. [Prüfbericht](evidence/oem-reserve.json)

Die drei reservierten Kanäle betreffen RGB, Ton und HSL. Die erste reguläre Kennungsvergabe reserviert je zwei zusätzliche, von null verschiedene Werte. Der jeweilige Originalaufrufer erhält seine ursprüngliche Kennung. Die geprüften Register und sein Descriptor stimmen mit dem Stock-Vergleich überein. Wiederholte Aufrufe behalten die Rezeptkennungen. Zählerüberlauf und eine neue Übertragung mit weiterlaufenden Zählern bestehen ebenfalls.

Code und Daten sind für Abschnitt 3 gelinkt. Der Code umfasst 2127 Bytes. Die Rezeptdaten beginnen bei `0x60662a00` und `0x60663a58`. Beide Rezepte und der neutrale Modus erreichen die nativen Verbraucher auch an diesen Adressen. Der Versuch setzt die eigentliche Bildverarbeitung weiterhin aus definierten Eingangsgrenzen zusammen. Die Einordnung der ursprünglichen Erzeugeraufrufe vor dem ersten angeforderten Rezept bleibt ein offener Integrationsschritt.

Das vollständige E120-Paket mit drei Komponenten wurde im Speicher neu verpackt, geparst und bytegenau auf das Original zurückgeführt. Die unabhängige Review-Erzeugung baut Code und Tabellen erneut und vergleicht sowohl den Main-Hash als auch den vollständigen Paket-Hash. Das Review-Verzeichnis enthält Änderungsliste, Quellbindungen, Prüfergebnisse und die ausstehenden Kameratest-Voraussetzungen. [Review-Erzeugung](oem_review.py)

Die Main-Kennung lautet `e5085beab6fbad931d3aab60f5d0d4340ed02f67e611c5ef4b5993fd512e2dff`. Der vollständige Paket-Hash lautet `7a0fc50da974f22d9c399408a8ef6fc275e336fe450d2cb901c0e533af519fbe`.

Die originale E120-Updateprüfung akzeptiert das vollständige Kandidatenpaket im Validierungsmodus. Die absichtlich veraltete Main-Prüfsumme wird mit `0x3211` abgewiesen. In beiden Läufen bleibt die Liste der angeforderten Speicher-Schreibvorgänge leer. [Native Paketprüfung](evidence/oem-package-preflight.json)

Der abschließende Review-Generator prüft die Evidenz- und Quellhashes und baut den Kandidaten unabhängig erneut. Seine Ausgabe enthält vier Prüfreports, die vollständigen Änderungsspannen, die Paketidentitäten und neun ausstehende Freigabeanforderungen. [Review-Werkzeug](oem_review.py)

Der Platzierungsreview führt 20 ungeklärte Worttreffer. Vollständiger Myset-Abschluss, der vordere Parameterkonverter, physische Speicher- und Cache-Eigenschaften, die aktuelle Kameraversion und ein erreichbarer Wiederherstellungsweg gehören zu den verbleibenden Voraussetzungen. Die endgültige Spender-Moduswahl muss deren Verwendung in Myset 4 berücksichtigen. [Platzierungsreview](evidence/oem-space-review.json)

Reproduktion der aktuellen Variante:

```sh
PYTHONPATH=. python3 -m e120_lab.oem_reserve_probe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/fresh-oem-reserve \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json
PYTHONPATH=. python3 -m e120_lab.oem_review \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/fresh-oem-review
```

## Vorheriger Konstruktorversuch

Die folgenden Beobachtungen gehören zum früheren Link mit einem zwölften Konstruktor bei Commit `23124a5`. Sie dokumentieren den Anlass der Änderung.

Der gemeinsame Link belegt 1856 Bytes in Abschnitt 3 ab `0x60662000`. Die zwei Definitionen beginnen bei `0x60662800` und `0x60663858`. Der ursprüngliche Speicher-Callback teilt die angeforderten `0x275000` Bytes in drei Transfers. Der Emulator liefert die Bytes der geprüften lokalen Datei anstelle des NAND-Treibers. Zielinhalt und Randbytes stimmen nach der Rückkehr des Callbacks mit den Erwartungen überein.

Die ursprünglichen elf Konstruktoren und ein neuer zwölfter liefen im nativen Konstruktorlauf. Unter der Voraussetzung freier Software- und Hardware-Sperren und verfügbarer Zähler erzeugte der zwölfte Konstruktor genau sechs neue Kennungen. Der Test vergleicht den gesamten geladenen Abschnitt und prüft danach die Veröffentlichung des Ready-Bits. Ein erneuter normaler Ladeaufruf bei gesetztem Ready-Bit übersprang die Initialisierung. Eine getrennte Übertragung mit weiterlaufenden Zählern lieferte neue Kennungen. Eine echte Entladung mit laufenden Aufnahmen bleibt offen.

Die Verarbeitung verwendete eine bytegleiche Kopie dieses initialisierten Abschnitts. Die alten Laboradressen der Rezeptmodule und ihrer Tabellen waren unzugänglich. Beide Testrezepte erreichten ihre vorgesehenen HSL-, Ton-, WB- und Kornwerte. Der normale Kontrollmodus behielt seinen ursprünglichen Schlüssel. Der Einstieg im Capture-Test setzt weiterhin vorbereitete Metadaten und einen warmen Texturcache voraus. [Nativer Bericht](evidence/oem-linked-boot.json)

**Entscheidung für den nächsten Entwurf.** Der neue Konstruktor hängt den Kamerastart an die Bildverarbeitungssperre. Eine belegte Software-Sperre führte zur originalen RTOS-Wartefunktion. Bei einem belegten Hardware-Bit ging der Originalcode zurück in seine Warteschleife. Fehlende Sperren- und Zählerbereiche stoppten an ihren jeweiligen Lesezugriffen. Die einzige hier verifizierte direkte Aufrufstelle der Software-Sperreninitialisierung ist `0x60477efa` in Abschnitt 3. Der neue Konstruktor braucht damit eine zusätzliche Voraussetzung genau während des Ladens.

Der nächste begrenzte Versuch vergibt die beiden Rezeptkennungen je Kanal während einer regulären OEM-Kennungsvergabe unter deren bereits gehaltener Sperre. Bis alle sechs Kennungen vorliegen, sollen die Rezeptdefinitionen inaktiv bleiben. Damit kann der originale Startablauf seinen Bereitschaftszustand unabhängig von den Rezepten erreichen.

Der ergänzende Platzierungsreview ordnet drei weitere Worttreffer JPEG-Entropiedaten zu. Von 55 ursprünglichen Treffern verbleiben 20 ohne lokale Erklärung. Physische Speicherzuordnung, vollständiger Myset-Abruf, dauerhafte Speicherung, Kameraversion und ein Wiederherstellungsweg nach einem Startfehler gehören weiterhin zu den offenen Voraussetzungen. [Platzierungsreview](evidence/oem-space-review.json)

Reproduktion im bereits aufgebauten Labor:

```sh
PYTHONPATH=. python3 -m e120_lab.oem_linked_boot \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-oem-linked-boot \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json
```
