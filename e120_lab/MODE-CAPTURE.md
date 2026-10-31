# E120: öffentliche Modusauswahl bis zum erfassten Verarbeitungsschlüssel

[Implementierung](mode_capture.py), [Prüfbericht](evidence/mode-capture.json).

Diese Probe verbindet den vollständigen öffentlichen Setter für Property 111
mit einem ursprünglichen Metadaten-Schreibabschnitt und dem vollständigen
Schlüsselkonverter `0x604f777c`. Sie fügt keine Menüeinträge oder Preset-IDs hinzu.

## Geprüfte Zuordnung

| Öffentlicher Auswahlwert | Current-Rohwert 111 | Erfasstes Metadatum +18475 | Nativer Verarbeitungsschlüssel |
| --- | --- | --- | --- |
| 1 | 2 | 2 | `0x00000002` |
| 12 | 104 | 104 | `0x01010068` |

Der zweite Schlüssel ist der bereits untersuchte Grainy-Film-I-Verarbeitungsweg.
Damit ist die numerische Verbindung zwischen bestehender öffentlicher Auswahl
und diesem Backend belegt. Ein bestimmtes sichtbares GUI-Label wird nicht aus
der Zahl allein abgeleitet. Der Test verwendet ausdrücklich Szene-Code 3,
ART-Variantenbyte 0 und die erklärten Kontextwerte. Der originale Konverter
enthält weitere Überschreib-/Sonderpfade für andere Kontexte.

## Öffentlicher Setter und zusätzlich benötigte Initialisierung

Die Folge 1 → 12 → 1 läuft über `0x6029c270` und wird über den ursprünglichen
öffentlichen Getter zurückgelesen. Der Kornmodus benötigt dabei mehr
Speicherverwaltungszustand als die früher geprüften gewöhnlichen Modi.

Die neue Probe führt deshalb vor den Edits die elf ursprünglichen Abschnitt-3-
Initialisierer auf ihren begrenzten Arenen aus und setzt die Memory-Lock-Flags
mit `0x6050c09e` nativ zurück. Der vollständige Ablauf verwendet weiterhin die
bereits eng geprüften Modelle für Semaphore 100 und die Memory-Manager-
Exclusion-Aufrufpaare. Es werden keine Allokations- oder Pixelergebnisse als
erfolgreich vorgegeben. Die Annahme konfliktfreier Sperren bleibt explizit;
physische Nebenläufigkeit und eine laufende GUI werden nicht behauptet.

Eine breite Arena wird vor ihren schmalen Kontrollbereichen eingerichtet.
Die Probe vergrößert keinen bereits benutzten Puffer über andere Objekte hinweg,
um einen fehlgeschlagenen Zugriff zu verstecken.

## Was beim Erfassen erhalten bleibt – und was verloren geht

Der Abschnitt `0x60237db8..0x60237de7` liest Record `0x9481`, also den Rohwert
von Property 111, und schreibt ihn nach Metadatenbyte +18475. Für Rohwert 6
hat der Originalcode einen zusätzlichen Zweig: Er ersetzt ihn durch Record
`0x9d11` (Property 211), den Basismodus des Custom-Zweigs. Dieser Sonderzweig
wird hier identifiziert, aber noch nicht als vollständig getestet ausgewiesen.

Eine Änderung der aktuellen Auswahl verändert den bereits erfassten
Metadatenpuffer nicht. Der vollständige Schlüsselkonverter erzeugt deshalb
weiter dessen alten Schlüssel. Erst die erneute native Erfassung übernimmt
den neuen Modus. Das ist eine Puffer-/Verbraucherprüfung, kein Beweis der
vollständigen Lebensdauer des Metadatenobjekts auf der Kamera.

Die zweite Komponente der öffentlichen Moduswahl, Property 897/Record `0x84b1`,
wird von diesem Producer nicht gelesen. Zwei absichtliche rohe Änderungen
zwischen 0 und 1 lassen das erfasste Modusbyte und den resultierenden Schlüssel
gleich. Diese Gegenprobe umgeht die öffentliche Transaktion und wird danach
zurückgenommen. Sie ist **keine Freigabe, Property 897 als neuen Profilspeicher
zu verwenden**; nichtkanonische Paare können an anderen Stellen falsch
zurückkonvertiert werden.

Gespeicherte und ACTIVE-Bankdaten müssen während aller Fälle bytegleich bleiben.

## Konsequenz für die neue Presetauswahl

Eine zusätzliche Profilnummer muss zusammen mit den aufgenommenen Bilddaten
erfasst und bis zur privaten Rezeptkopie weitergegeben werden. Nur zusätzliche
Zeilen in einer Auswahltabelle oder ein globaler „aktuell gewählt“-Wert reichen
für diesen Datenweg nicht aus. Die Kennung darf nicht in eine bestehende
Property, ein unbekanntes Metadatenbyte oder einen unqualifizierten freien
Record geschrieben werden.

Die konkrete neue Kennung, ihre Speicherstruktur, die Menüregistrierung und
der originale Metadaten-Lebenszyklus bleiben offen. Diese Probe belegt den
benötigten Anschluss für bestehende Modi und die Informationsgrenze des
aktuellen Producers; sie implementiert noch keine drei neuen Kamerapresets.

```sh
python3 -m e120_lab.mode_capture \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/mode-capture-new.json
```

Kein Kamerazugriff, nichtflüchtiger Schreibvorgang oder Firmwareexport.
