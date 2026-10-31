# Bildgebundenes Rezept am ursprünglichen Prepare-Aufruf

[Implementierung](image_job_bridge.py), [Zusatzcode](asm/image_job_bridge.s).
[Aktueller nativer Prüfbericht mit ursprünglichem Variantenproducer](evidence/image-job-native-variant.json),
[179 Werkzeug-/Unit-Tests](evidence/checks-prepare-variant.json).
Der [vorherige Bericht](evidence/image-job-bridge.json) enthält noch die erklärte Varianten-Null-Fixture.
Dieser Anschluss führt die [Bildkopie mit Leserreferenzen](CAPTURE-RECIPE.md)
und die [Jobkopie](JOB-OWNED-PRESET.md) in einem gemeinsamen Emulatorzustand
zusammen. Die Rezeptwahl ist weiterhin ein ausdrücklicher Laboraufruf;
zusätzliche Menüeinträge und permanente Speicherung sind nicht implementiert.

Der nachfolgende [Auswahl-/Capture-Anschluss](PRESET-SELECTION.md) erfasst die
gewählte Quelle inzwischen am originalen Producer-Eingang. Dafür erkennt der
aktuelle Jobadapter auch markierte Capture-Fehler ohne Rezeptzeiger und weist
sie vor Prepare ab. Sein Code wächst dabei von 500 auf 575 Bytes. Der frühere
Verbundbericht unten beschreibt weiterhin den damaligen 500-Byte-Stand; der
neue gemeinsame Nachweis steht im Auswahl-/Capture-Bericht.

Der gespeicherte Lauf besteht mit zwei Rezepten, jeweils drei nativen
Konfigurationsstufen, beiden Fehlerfällen und bytegleichem ungebundenem
Legacy-Job. Der zusätzliche Prepare-Adapter umfasst 500 Bytes; die
Bildverwaltung mit Leserreferenzen umfasst separat 869 Bytes. Beide liegen
weiterhin an ausdrücklich deklarierten Laboradressen und sind noch nicht in
das physische Firmware-Bundle eingebaut.

```mermaid
flowchart LR
  A[Rezeptquelle im Labor] --> B[Eigene Kopie am Bild]
  B -->|gezählte Leserreferenz| C[Eigene Kopie am Job]
  C --> D[Original Prepare]
  D --> E[Farb- und Körnungskonfiguration]
```

## Auswahl über das konkrete Bild

Der Adapter ersetzt nur das Prepare-Aufrufziel bei `0x604f2db5`, wie bereits
die vorherige automatische Jobbindung. Er liest den Bildkontext aus dem
ursprünglichen Caller-Stack und prüft dessen Jobzeiger +192. Über den
Metadatenzeiger +188 sucht er eine eindeutige eigene Bildzuordnung. Er nimmt
nicht pauschal an, dass Kontextfeld +184 in allen Aufrufern ein Bild-Handle ist.

Die Suche und das Erwerben der Leserreferenz verwenden eine kurze gemeinsame
Interruptsperre im geprüften Ein-Kern-Modell. Doppelte Metadatenzuordnungen,
ungültige Zustände oder unpassende native Bilddaten führen zu einem Fehler.
Ohne eigene Bildzuordnung bleibt der bisherige Prepare-Weg erhalten.

Die Leserreferenz hält die Bildkopie während der längeren Kopierarbeit am Leben.
Danach wird sie abgegeben. Die Jobkopie besitzt ihre eigene Allokation und
benötigt den Bildspeicher nicht mehr. Eine Freigabe und Wiederverwendung des
ursprünglichen Bildplatzes während der Kopierarbeit ist eine absichtliche
Gegenprobe im Test, keine Behauptung über tatsächlich beobachtetes RTOS-Timing.

## Unveränderte ursprüngliche Quellenbesitzstruktur

Bei einer privaten Bildkopie verlangt dieser Anschluss Job-Quellenzeiger +5228
gleich null. Das ist der deklarierte geprüfte gewöhnliche/Grainy-Film-Pfad.
Der Adapter erzeugt keinen zusätzlichen SourceOwner für den Job und hängt
nicht die zuletzt global veröffentlichte Quelle an ihn. Die vorhandenen
SourceOwner-Pfade anderer Aufnahmearten werden damit noch nicht qualifiziert.

Der neue Job bekommt eine vollständige Kopie der bisherigen v2-Rezeptdaten.
Die beiden internen Zeiger werden versetzt; die drei nativen Generatoren
erzeugen frische RGB-, Tonkurven- und HSL-Kennungen. Der Test vergleicht alle
übrigen Rezeptbytes exakt mit der Bildkopie. Die erwarteten neuen Kennungen
werden vom tatsächlichen Zählerstand unmittelbar vor der Übernahme abgeleitet,
nicht von einem früheren Initialwert des Laboraufbaus.
Alle drei Kennungen werden ausdrücklich gespeichert und geprüft: Sie bestimmen,
ob der originale Cache die geänderten Tabellen tatsächlich übernimmt.

Die bereits geprüften Packer-, Körnungs- und Destruktoradapter verwenden danach
die Jobkopie. Weitere interne Prepare-Aufrufe behalten diesen Stand. Am
ursprünglichen Kontextabbau `0x604f322c` werden Begleitobjekt, Jobkopie und Job
freigegeben; die getrennte Rezeptquelle und gegebenenfalls weitere Bilder
bleiben erhalten.

## Der Basismodus muss vorher stimmen

Der Job wird zuerst vom Originalcode konstruiert. Sein Schlüssel muss zur
Bildkopie passen: 3 beim gewöhnlichen Weg beziehungsweise `0x01010068` beim
geprüften Grainy-Film-I-Weg. Der Adapter lehnt einen falschen Schlüssel ab,
bevor er die eigene Jobkopie anlegt oder das originale Prepare aufruft.
Er schaltet einen bereits falsch konstruierten Job nicht nachträglich um.

Im Test führt der öffentliche Originalsetter die bestehende Moduswahl 12 aus;
die zwei bereits geprüften Ausschnitte des Metadatenproducers schreiben 104 in das echte, nativ vergebene
Metadatenobjekt. Der vollständige Schlüsselkonverter `0x604f777c` erzeugt
daraus den Konstruktor-Schlüssel. Die [ART-Variante](ART-VARIANT.md) wird jetzt
über Property 362 ausdrücklich auf 1 gestellt und über ihren eigenen
ursprünglichen Producer übernommen. Szene-Code 3, übriger Header und
Größen-Selektor 1 bleiben die erklärten Laborbedingungen.
Der zwischen den beiden Producer-Ausschnitten liegende Ablauf wird wie in der
Handle-Probe nicht ausgeführt.

## Prüfverfahren und Grenzen

Der Ablauf verwendet zwei unterschiedliche Bildrezepte und dieselben
wiederverwendeten Bild-/Jobadressen. Während der ersten Jobkopie wird das Bild
freigegeben, seine Adresse neu vergeben und dort Rezept B gespeichert. Die
erste Jobkopie muss dennoch A enthalten. Danach werden vollständiges Prepare,
die drei nativen Konfigurationsstufen, Tabellen-/Koeffizientenschreiber und
originale Bereinigung ausgeführt. Der zweite Job muss B verwenden.

Weitere Fälle prüfen Allokationsfehler der Jobkopie, einen absichtlich falschen
Konstruktor-Schlüssel und bytegleiche vollständige Jobs ohne private
Bildzuordnung gegenüber dem ursprünglichen Prepare-Aufrufziel.

Die vollständig ausgeführte Run-Strecke endet weiterhin am originalen
Zwischenpufferfehler `0x9ec3`. Die Konfigurationsstufen sind Diagnosegrenzen:
Texturcache und Zwischenbildbeschreibungen sind deklarierte Fixtures,
Pixeladressen bleiben ungemappt. Quellen-Gains, Format und Matrix nach dem
Metadatenkonverter sind ebenfalls explizite Eingaben; der gesamte Konverter
und alle sieben Clients werden nicht ausgeführt.

Es gibt keinen vollständigen JPEG-/ISP-Erfolgsnachweis, keine freie Korngröße,
keine visuelle Fuji-Abstimmung, keine physische Code-/RAM-Platzierungsfreigabe
und keinen Updatecontainer. Physische Mehrkern-Nebenläufigkeit und weitere
Aufnahmearten bleiben offen.

```sh
python3 -m e120_lab.image_job_bridge \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/image-job-bridge-new
python3 -m unittest e120_lab.test_image_job_bridge -v
```
