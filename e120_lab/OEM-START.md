# Startprüfung für die E120-Rezepte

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
