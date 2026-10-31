# E120: Prüfung der Verweise auf die vorgeschlagene Erweiterungsseite

[Reproduzierbare Prüfung](bundle_references.py),
[Ergebnis](evidence/bundle-references.json).

Die [Platzierungsprobe](FIRMWARE-BUNDLE.md) findet 26 rohe 32-Bit-Muster in
allen drei dekodierten Firmwarekomponenten. Gesucht wurde nach Laufzeitadresse,
ungecachetem Alias, logischer Flashadresse und Flashalias der gesamten neuen
4096-Byte-Seite. Solche Muster dürfen nicht automatisch als echte Zeiger gelten.

## Einordnung

| Fälle | Befund | Grenze der Aussage |
| --- | --- | --- |
| 1 | Originaler exklusiver Abschnitts-Endwert | Tatsächlicher Adresswert; der Bundle-Vorschlag ändert ihn absichtlich. |
| 8 | MN103-Instruktionsbytes | Das vermeintliche Wort überlappt Registermasken, Displacements und Opcodes. |
| 9 | JPEG-Entropiedaten in sechs Bildern | Die vier Bytes liegen jeweils vollständig innerhalb komprimierter Bilddaten. |
| 1 | GIF-Bilddaten | Der ursprüngliche Selektor gibt Adresse und Länge des GIFs an. |
| 1 | Daten im CMIO-Tuningblock | Blockgrenzen belegt; genaue Semantik dieses Feldes noch offen. |
| 1 | Weiterer eingebetteter Main-Payload | Keine ausreichend belegte Format-/Ausführungszuordnung. |
| 5 | Ein gemeinsamer Ressourcen-Payload | Verzeichnisgrenzen belegt; inneres Format noch nicht ausreichend verstanden. |

Damit sind **18 Muster als Instruktions- oder komprimierte Bildbytes eingeordnet**,
ein weiterer Treffer ist der erwartete Abschnitts-Endwert. **Sieben bleiben offen.**
Es gibt in der vorausgehenden Rohinventur keine relativen Sprung-/Aufrufkandidaten
in diese Seite. Das schließt berechnete Zugriffe nicht aus.

## Stärkere Belege als eine Disassembler-Vermutung

Die acht MN103-Fälle werden nicht nur als Text disassembliert. Kleine Abschnitte
des Originalcodes laufen mit deklarierten Register-/Stackwerten. Der vorgeschlagene
Erweiterungsbereich ist dabei ungemappt. Bei den Verzweigungen werden beide
Flag-Zustände geprüft, bei den folgenden Moves die tatsächlich erzeugten
Registerwerte. Ein Fall überspannt eine echte Return-Maske/Framegröße und die
nächsten Moves. Diese lokalen Versuche sind keine vollständigen Anwendungspfade.

Die sechs JPEG-Dateien werden anhand ihrer Ressourcenverzeichnisse abgegrenzt.
Ein Markerparser lokalisiert die Entropie-Scans; zusätzlich werden die Bilder
vollständig mit Pillow dekodiert. Alle neun Treffer liegen innerhalb der
komprimierten Scans, nicht in Verzeichnis-, EXIF- oder sonstigen Zeigerfeldern.

Das GIF beginnt bei `0x60f3b0ee` und ist 12708 Bytes lang. Die native Sequenz
`0x60e2e2ad..0x60e2e2bc` setzt genau diese Größe und Adresse. GIF-Header,
Farbtabellen, Subblöcke und Trailer werden geparst; die Bilddaten werden ebenfalls
vollständig dekodiert. Der Treffer bei `0x60f3b8e9` liegt in einem komprimierten
Bildsubblock. Der umgebende Code bezeichnet die Auswahl als `title` und den
Inhaltstyp als `image/gif`; es wird kein Netzwerkaufruf ausgeführt.

## Die sieben offenen Fälle

- **Main `0x60044981`:** Das Umfeld ähnelt Code einer anderen Architektur.
  Eine alternative Dekodierung allein würde dessen tatsächlichen Verbraucher
  und Adressraum noch nicht belegen. Deshalb bleibt dieser Fall offen.
- **Main `0x601b50b7`:** Liegt im 103552-Byte-CMIO-Block ab `0x601ade40`.
  Die originale Funktion fordert die Kopie genau dieses Blocks an. Der Test
  hält vor der Kopierfunktion; er interpretiert das betroffene Tuningfeld nicht.
- **Fünf Treffer in Ressourcenpfad `[4, 1]`:** Der Payload umfasst
  `0xb007e0..0xc007e0` innerhalb der dekodierten Komponente `0x106`, insgesamt
  1048576 Bytes. Die Treffer sind Payloadbytes, keine Adressfelder des äußeren
  Ressourcenverzeichnisses. Ihre innere Semantik ist dennoch nicht freigegeben.
  Versuchsweise Visualisierungen werden nicht als Formatnachweis benutzt.

Die Prüfung gibt daher ausdrücklich `unused_memory_proven=false` und
`physical_placement_approved=false` zurück. Auch ein später vollständig
klassifizierter Rohscan würde berechnete Adressen, DMA und spätere RAM-Schreib-
vorgänge nicht automatisch ausschließen. Boot, Cachepflege, Wiederherstellung
und die Verbindung zu Menü/gespeicherten Presets bleiben getrennte Anforderungen.

```sh
python3 -m e120_lab.bundle_references \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --bundle-report e120_lab/evidence/firmware-bundle.json \
  --out generated/bundle-references-new.json
```

Kein Kamerazugriff, keine Firmwareänderung und kein Export einer Updatedatei.
