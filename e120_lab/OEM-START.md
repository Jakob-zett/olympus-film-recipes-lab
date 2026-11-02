# Startprüfung für die E120-Rezepte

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
