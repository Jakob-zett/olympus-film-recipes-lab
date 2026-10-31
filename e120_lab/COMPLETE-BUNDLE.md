# Gemeinsames Modul und Startabsicherung

Der Kandidat verbindet die bisherigen eigenen Routinen für Bildbesitz,
Jobkopie, Farbe/Tonkurve/Korn, Auswahl, Rezeptbank und Dateiimport in einem
gemeinsam verlinkten Codebereich. **Kein ladbares Firmware-Release.**

Prüfberichte: [Laden/Start und 20 Gate-Fälle](evidence/complete-bundle.json),
[verbundener Funktionslauf](evidence/complete-bundle-functional.json).
Beide Läufe bestehen. Der Funktionslauf führt nach Umstellung auf den neuen
Code 1.197.280 native Instruktionen aus; alle fünf Importfehler erhalten die
aktive Auswahl unverändert. Dies qualifiziert die erste Farbstufe, noch nicht
die gesamte Körnungs-/JPEG-Verarbeitung am neuen Ladeort.

## Aufbau

- Eigener Code: 5672 Bytes ab `0x60662000`.
- Eigene veränderliche Registry: 480 Bytes ab `0x60663e00`.
- Vorgeschlagenes Ende des dritten Ladeabschnitts: `0x60664000`, also 8192
  Bytes mehr als ursprünglich. Der nächste Abschnitt bleibt unverändert.
- Vier Bereitschaftsprüfungen: zusammen 342 Bytes ab `0x603d7b10` im zweiten
  Abschnitt. Sie liegen bei ihren Aufrufern und verwenden den originalen
  Bereitschaftsgetter `0x60041f97` aus Abschnitt 1.
- Originale Liste der elf Abschnitt-3-Konstruktoren bleibt erhalten. Ein
  zwölfter Eintrag initialisiert ausschließlich die eigene Registry.

Die Buildfunktion prüft den exakten Originalfirmware-Hash, ursprüngliche
Eingriffsbytes, Bereichsgrenzen und feste Codehashes. Ein erfolgreicher Build
ist keine Bestätigung, dass der vorgeschlagene Speicher physisch frei ist.

## Native Startprüfung

[`complete_bundle.py`](complete_bundle.py) führt die originale Ladeanforderung
bis zum Speicherdienst aus. Der angeforderte Umfang wächst von `0x272000` auf
`0x274000`. Nur der eigentliche Transfer wird durch eine exakte Kopie modelliert.
Danach läuft der originale Abschnitt nach dem Warten auf den Transfer:
Alle elf originalen Konstruktoren sowie der neue Konstruktor werden in ihrer
Reihenfolge ausgeführt. Erst danach setzt Originalcode das Ready-Bit 4.
Der neue Konstruktor verändert nur die vier Magic-Bytes der eigenen Registry;
die übrigen geladenen Code-/Datenbytes bleiben unverändert.

Für jeden der vier frühen Eingriffspunkte werden die Flags `0`, `1`, `2` und
`0xfb` mit vollständig fehlendem Abschnitt 3 geprüft. Register, Aufruferstack
und Metadaten am ursprünglichen Fortsetzungspunkt entsprechen dem Original.
Mit gesetztem Ready-Bit, aber fehlendem Abschnitt, muss die Ausführung exakt
am verlinkten Erweiterungsziel fehlschlagen; kein verdeckter Ersatzcode.

Die Prüfung entdeckte und korrigierte zwei Fehler des ersten Entwurfs:
Numerische Sprungziele wurden als relative Versätze assembliert; benannte
Linkersymbole lösen sie jetzt korrekt auf. Der Bereitschaftsaufruf veränderte
außerdem MDR; die Gates sichern und restaurieren dieses Register ausdrücklich.

## Verbundene Funktionsprüfung

[`complete_bundle_functional.py`](complete_bundle_functional.py) verwendet die
bestehenden ausdrücklich modellierten Owner-, Heap-, Dateidienst- und
Cache-Fixtures. Danach entfernt es alle neun bisherigen separat platzierten
Codeblöcke. Import, Auswahl, Bildzuordnung, Prepare und Farbkonfiguration
müssen ausschließlich mit dem neuen verlinkten Code laufen. Die Registry
wird für diesen Lauf separat initialisiert; dies ist kein vollständiger Boot.
Der Test übernimmt auch die Importfehler und prüft unveränderte aktive Auswahl.

## Reproduktion

Im Repository mit der vorhandenen Python-Laufzeit und MN103-Toolchain:

```sh
PYTHONPATH=. python3 -m e120_lab.complete_bundle \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-complete-bundle
PYTHONPATH=. python3 -m e120_lab.complete_bundle_functional \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-complete-functional
```

Die Ausgabeordner müssen neu sein. Es entstehen eigene Codeblöcke und
Prüfberichte; ein modifiziertes Firmware-Containerfile wird nicht exportiert.

## Noch nicht qualifiziert

Die Rohsuche findet mehrere mögliche Adressreferenzen in den vorgeschlagenen
Bereichen. Solche Bytefolgen können auch innerhalb anderer Instruktionen oder
Daten liegen. Ihre Einordnung und die Prüfung tatsächlicher freier RAM- und
Speicherbereiche bleiben offen. Ebenso fehlen Cache-/MPU-/DMA-Nachweise,
Reload-Verhalten, vollständiger Boot, Start der Preset-Owner, Medienbereitschaft,
Menüeinträge und dauerhafte Auswahl/Speicherung. Der Konstruktor öffnet keine
Datei und legt keine Owner an. Die durchgehende JPEG-Ausgabe sowie abgestimmte
Fuji-Looks und die physische Lade-/Recovery-Freigabe sind nicht nachgewiesen.
