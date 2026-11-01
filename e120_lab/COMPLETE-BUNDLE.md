# Gemeinsames Modul und Startabsicherung

Der Kandidat verbindet die bisherigen eigenen Routinen für Bildbesitz,
Jobkopie, Farbe/Tonkurve/Korn, Auswahl, Rezeptbank und Dateiimport in einem
gemeinsam verlinkten Codebereich. **Kein ladbares Firmware-Release.**

Prüfberichte: [Laden/Start und 21 Gate-Fälle](evidence/complete-bundle.json),
[verbundener Funktionslauf](evidence/complete-bundle-functional.json).
Beide Läufe bestehen. Der Funktionslauf führt nach Umstellung auf den neuen
Code 1.213.145 native Instruktionen aus; alle fünf Importfehler erhalten die
aktive Auswahl unverändert.

Die Berichte qualifizieren ausschließlich die jeweils darin gehashten
Codeversionen. Der zusätzliche [Prepare-ID-0-Integrationslauf](evidence/preset-unbind.json)
für die jüngste Erweiterung besteht. Ebenso besteht die erneute
[Lade-/Gate-Regression](evidence/complete-bundle-unbind.json) mit dem 7644-Byte-
Code und den unveränderten 419 Gate-Bytes. Auch die bisherige vollständige
[Prepare-/Commit-/Fehlerfolge](evidence/preset-transaction-unbind-regression.json)
besteht erneut mit diesem Code (2.718.325 native Instruktionen).

Der zusätzliche [Drei-Preset-Lauf](evidence/complete-three-profiles.json)
führt 4.968.135 Instruktionen am neuen Ladeort aus. Er wählt und erfasst erst
alle drei Rezepte und verarbeitet danach die älteren Bilder: Kornwerte 256
und 768 sowie jeweils eigene WB-/Farb-/Tonwerte erreichen die drei Stufen;
das dritte Rezept verwendet den gewöhnlichen Weg ohne Korn. Wiederholtes
Prepare erhält die Bildkopie. Originale Freigaben hinterlassen nur die beiden
bewusst gehaltenen Autoren-Owner. 26 fehlerhafte Bankvarianten und zusätzliche
ungültige IDs, Koeffizientenüberlauf und belegte Arbeitszustände werden geprüft.
Die vollständige Run-Funktion endet weiterhin am echten Pufferfehler `0x9ec3`;
erfolgreiche Pixel-/JPEG-Verarbeitung wird nicht modelliert oder behauptet.

Die neutrale Grundlage entsteht inzwischen [direkt durch Firmware-Code](NATIVE-BASELINE.md).
Vier Format-/Farbraumfälle und 17 Eingangs-/ABI-Fälle sind zusätzlich geprüft.
Der Host schreibt den Basis-Payload in den verbundenen Läufen nicht mehr;
Auftragserzeugung und der tatsächliche Kamera-Taskanschluss bleiben offen.

Der [Start-/Stop-Lebenszyklus](PRESET-RUNTIME.md) ist jetzt im Modul enthalten
und nativ geprüft. Er schafft und zerstört beide Owner selbst; zwei erfasste
Bildrezepte bleiben nach ihrem Entfernen verarbeitbar. Der frühere Import- und
Drei-Preset-Bericht oben qualifiziert den jeweils dort gehashten Code; der
neue Runtime-Bericht und Ladebericht beziehen sich auf den aktuellen Stand.

Die [eigene RAM-Rezeptbank](OWNED-RECIPE-BANK.md) löst die Auswahl jetzt von
der Lebensdauer des Eingabepuffers. Der aktuelle Runtime-Bericht qualifiziert
Installation, Auswahl, Fehler und Freigabe mit dem neuen Code. Die Startprüfung
lässt zusätzlich alle späteren Firmwareabschnitte ungemappt.

Der [kombinierte Runtime-Import](RUNTIME-BANK-IMPORT.md) ist ebenfalls nativ
geprüft: Datei-Wrapper/Router, Prüfung, eigene Kopie, Auswahl und Verarbeitung
laufen ohne Host-Kopie zwischen Import und Installation. Der Dateidienst selbst
bleibt modelliert, der Kameraereignis-/Myset-Auslöser noch offen.

Der [vorbereitete Wechsel](PRESET-TRANSACTION.md) ergänzt Prepare, Commit und
Cancel vor dem geplanten Myset-Anschluss. Der neue Lauf prüft Abbruch, Leser-
und Schreibsperren, späten Fehler und Teardown. Die bisherige unmittelbare
Bankauswahl ist mit dem aktuellen Modul erneut für alle drei Rezepte geprüft.

Der [Producer-Schutz während Transaktionen](TRANSACTION-CAPTURE.md) ist am
originalen Einstieg angeschlossen. Die bisherigen Presets bestehen erneut;
neu erfasste Bilder werden in den Übergangszuständen ausdrücklich abgewiesen,
bereits gebundene Bilder bleiben erhalten.

## Aufbau

- Eigener Code einschließlich Prepare-ID-0-Erweiterung: 7644 Bytes ab `0x60662000`;
  36 Bytes Abstand zur Registry. Das ist eine Bereichsprüfung, keine physische Freigabe.
- Eigene veränderliche Registry: 480 Bytes ab `0x60663e00`.
- Eigener Laufzeitzustand: 32 Bytes ab `0x60663fe0`, vom Kandidaten ausdrücklich mit null initialisiert.
- Vorgeschlagenes Ende des dritten Ladeabschnitts: `0x60664000`, also 8192
  Bytes mehr als ursprünglich. Der nächste Abschnitt bleibt unverändert.
- Vier Bereitschaftsprüfungen: zusammen 419 Bytes ab `0x603d7b10` im zweiten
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
Mit `--three-profiles` verwendet derselbe Installationsweg die Drei-Rezept-
Bankprüfung; hierbei werden acht alte Codeblöcke entfernt, da kein Dateiimport-
Adapter zur ursprünglichen Fixture gehört.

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

## Erweiterte Speicherprüfung

[`complete_bundle_space.py`](complete_bundle_space.py) scannt beide neuen
Bereiche in allen drei Firmwarekomponenten, jeweils als Laufzeitadresse,
ungecacheten Alias, logische Flashadresse und Flashalias, an jedem Byteoffset.
Relative Sprung-/Aufrufmuster werden außerdem in Main und im bekannten
relokierten Hilfscode gesucht. [Aktueller Bericht](evidence/complete-bundle-space-unbind.json).

47 Rohmuster ergeben 17 lokale MN103-Instruktionsfälle, 14 JPEG-Entropiefälle,
einen GIF-Bilddatenfall und den originalen exklusiven Abschnitts-Endwert.
Die 33 klassifizierten Fälle sind keine Belegung dieser Speicherbereiche.
14 Fälle bleiben offen: vier Main-Payloadstellen (davon drei inzwischen als
eingebetteter Programmpayload eingegrenzt), acht Ressourcen-Payloadstellen,
ein Feld im CMIO-Tuningblock und ein Treffer in Komponente `0x101`.
Es gibt keine rohen relativen Sprung-/Aufrufkandidaten in den zwei Bereichen.

Drei der Main-Treffer sind inzwischen einem [eingebetteten Programm](SUBPROGRAM-PAYLOAD.md)
zugeordnet: Originalauswahl und Prüfsummenbildung sowie lokale GNU-H8-Decodierung
sind belegt. Sie bleiben mangels vollständiger Verbraucher-/Kontrollflussprüfung
als Platzierungsreferenzen offen; die Anzahl 14 wird dadurch nicht reduziert.

Vorhandene lokale Einordnungen werden ausdrücklich als ältere Belege mit
identischem Firmware-Hash und festgehaltenem Berichtshash verwendet. Neue
Instruktionsfälle laufen als begrenzte native Ausschnitte, während beide
Kandidatenbereiche ungemappt sind. Ressourcen werden anhand ihrer Verzeichnisse
abgegrenzt und JPEGs vollständig dekodiert; offene Payloads werden nicht durch
plausibel wirkende Disassemblierung freigegeben.

```sh
PYTHONPATH=. python3 -m e120_lab.complete_bundle_functional --three-profiles \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-complete-three-profiles
PYTHONPATH=. python3 -m e120_lab.complete_bundle_space \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-complete-space.json
```

## Noch nicht qualifiziert

Die Rohsuche findet mehrere mögliche Adressreferenzen in den vorgeschlagenen
Bereichen. Solche Bytefolgen können auch innerhalb anderer Instruktionen oder
Daten liegen. Ihre Einordnung und die Prüfung tatsächlicher freier RAM- und
Speicherbereiche bleiben offen. Ebenso fehlen Cache-/MPU-/DMA-Nachweise,
Reload-Verhalten, vollständiger Boot, Start der Preset-Owner, Medienbereitschaft,
Menüeinträge und dauerhafte Auswahl/Speicherung. Der Konstruktor öffnet keine
Datei und legt keine Owner an. Die neue Basis-API wird bislang ausdrücklich
aus dem Labor aufgerufen und liefert noch keinen automatischen Startanschluss. Die durchgehende JPEG-Ausgabe sowie abgestimmte
Fuji-Looks und die physische Lade-/Recovery-Freigabe sind nicht nachgewiesen.
