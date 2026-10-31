# E120: vollständiger Bildauftrag und ausdrücklich reservierter Presetspeicher

Stand: 31.10.2026. [Native Probe und begrenzter Kandidat](job_lifecycle.py),
[Allocator-Erweiterung](asm/job_snapshot_allocation.s),
[Ergebnisse](evidence/job-lifecycle.json).

## Warum diese Etappe erforderlich ist

Die [Prüfung des äußeren Aufnahmewegs](CAPTURE-ORDER.md) zeigte, dass eine
gehaltene Presetbindung schon vor der bisherigen Körnungsentscheidung benötigt
wird. Eine spätere normale Stufenbindung allein reicht nicht. Für einen festen
Einstellungssatz über den ganzen Bildauftrag braucht es einen nachweislich
zugehörigen Speicherbereich und passende Erzeugungs-/Freigabegrenzen.

Die neue Probe beginnt deshalb am echten vollständigen Konstruktor
`0x60485cf0`. Sie führt dessen Initialisierung, Klassifikation, die vollständige
Prepare-Funktion `0x604860e4` und den Destruktor `0x60486098` aus. Nur die
Malloc-/Free-Ergebnisse werden durch einen begrenzten Labor-Heap dargestellt.

## Tatsächliche Objektgrößen

Der Originalcode fordert **14888 Bytes (`0x3a28`)** für den Bildauftrag an.
Zusätzlich erzeugt er ein 5624-Byte-Begleitobjekt und speichert dessen Zeiger
bei Job +13328.

Viele frühere isolierte Proben stellten dagegen `0x3a40` Bytes für einen Job
bereit: **24 Bytes mehr als die echte native Anforderung.** Diese Reserve war
keine entdeckte freie Kamera-Speicherfläche. Sie darf nicht als Platz für neue
Parameter genutzt werden und bewies keine exakte Allokationsgrenze.

Hier sind die Regionen exakt so groß wie die angeforderten Objekte. Die
vollständigen normalen Constructor-/Prepare-/Destructor-Fälle funktionieren
auch ohne die zusätzliche Testreserve. Eine absichtlich um ein Byte verkürzte
Region löst den erwarteten nativen Schreibfehler aus; sie wird nicht nachträglich
vergrößert, um den Lauf fortzusetzen.

## Eigener Speicherbereich, noch ohne aktive Presetbindung

Der separate Kandidat erhöht genau diese Bildauftrag-Anforderung auf
**14920 Bytes**. Die zusätzlichen 32 Bytes werden von einer 57-Byte-
Maschinencode-Erweiterung unmittelbar nach erfolgreicher Allokation gelöscht,
also bevor der Konstruktor weitere Fehlerpfade erreichen kann.

Die normale Objektstruktur bleibt an denselben Offsets. Es werden keine
Padding-Bytes des alten Objekts als frei geraten und keine beliebigen neuen
Settings-IDs belegt. Der Zusatzbereich soll später z.B. Besitzer, gehaltenen
Presetstand und Wiederherstellungsinformationen aufnehmen.

**Aktuell ist dieser Bereich nur reserviert und initialisiert.** Die Probe
implementiert noch keine langlebige Presetbindung. Der neue Code liegt nur in
Emulatorspeicher; physische Kameraplatzierung und Heap-Verhalten sind nicht
qualifiziert. Es gibt keinen Firmware-Export.

## Originale Parameter stehen erst nach dem Konstruktor bereit

Der Konstruktor löscht die Jobparameter sowie Job +5228 und +13332. Das bestätigt,
dass die spätere Quell-/Presetbindung dort noch nicht vorhanden ist. Der Aufruf
klassifiziert trotzdem bereits anhand seines 32-Byte-Eingangsheaders.

Für den Prepare-Test werden danach ausdrücklich benannte Parameter als
Eingabefixture gesetzt: Basis-WB-Gains, Thumbnail-Gains und Shifts −2/+3. Die
**ganze** originale Prepare-Funktion berechnet anschließend die erwarteten
Gains. Die Quellwerte bleiben unverändert. Das ist eine bessere Eingrenzung
für die geplante Snapshot-Bindung als ein beliebiger späterer Teilauftrag.
Die reale Metadatenkonvertierung zwischen Create und Prepare ist weiterhin
separat zu qualifizieren.

## ART-Aufträge haben eine zusätzliche Erzeugungsabhängigkeit

Der vollständige ART-Konstruktor ruft bereits die Vorbereitung seiner
Hilfsressourcen auf. Für Grainy Film führt der echte Weg über den Korncache
zu `0x6049ce75`. Es genügt deshalb nicht, irgendwann nach der normalen
Konstruktion nur die Jobliste auf Grainy Film umzuschreiben.

Zwei Zustände werden sauber getrennt:

- **Bereits vorbereitete, gemeinsam genutzte Textur:** Ein expliziter Cache-
  Eingangsstand hat Referenzzahl 1 und Status 2. Der Schlüssel wird mit der
  originalen Routine gebildet. Die 88 Descriptorbytes sind im Test bewusst
  **nicht lesbar**. Constructor, Prepare und Destructor müssen ohne erfundene
  Textur-/Pixeldaten auskommen. Die Referenzzahl steigt nativ auf 2 und fällt
  nach Zerstörung wieder auf 1; der andere Nutzer bleibt erhalten.
- **Leerer Cache:** Native Auswahl und Reservierung laufen bis zum echten
  Textur-Builder. Die Probe stoppt vor dessen Ausführung. Status 1 und eine
  Referenz sind nachgewiesen; fertig gerenderte Textur und erfolgreicher
  ART-Konstruktor werden in diesem Fall nicht behauptet.

Die vier Software-Lockbytes werden durch `0x604bc28a` nativ initialisiert.
Für die originalen `bset`-/`bclr`-Instruktionen liegt ein ausdrücklich freies
Hardware-Gate als Testregister vor. Diese MMIO-Fixture belegt keine echte
Mehrkern-Arbitrierung. Es werden keine Lock-Funktionen als Erfolg übersprungen.

## Ergebnisse

Acht vollständige Lebenszyklen vergleichen normale und ART-Eingaben, jeweils
Stock und erweiterte Allokation, unter den Anfangsmustern `0xa5` und `0x5a`.
Für ART gilt dabei der deklarierte vorbereitete Cache-Eingangsstand.

- Alle originalen 14888 Jobbytes, alle 5624 Begleitobjektbytes und das komplette
  Ergebnis der Prepare-Funktion stimmen zwischen Stock und Erweiterung exakt
  überein. Kein Feld wird aus dem Vergleich entfernt.
- Die zusätzlichen 32 Bytes sind null und werden von der originalen
  Prepare-Funktion nicht verändert.
- Der native Destruktor gibt zuerst das Begleitobjekt, dann den Job frei.
  Die Regionen werden im Labor unmittelbar entfernt; spätere Zugriffe könnten
  dadurch nicht durch noch lesbaren alten Speicher verdeckt werden.
- Sechs Fehlerfälle prüfen fehlgeschlagene erste/zweite Allokation sowie eine
  nicht unterstützte Eingangsgruppe. Die ursprünglichen Statuswerte
  `0x9ec3`, `0x9ec4` und `0x9ec2` bleiben erhalten. Jede zuvor erfolgreiche
  Allokation wird in diesen Fällen wieder freigegeben.
- Zwei verkürzte Allokationsregionen scheitern an realen Schreibgrenzen.
- Zwei kalte ART-Fälle halten am tatsächlichen Textur-Builder an.

Die erfolgreiche Allokation selbst ist ein Host-Modell mit geprüfter Größe
und Rücksprungstelle, kein Beleg für den physischen Heap. Ebenso werden weder
Sensorbilder noch fertige JPEGs erzeugt.

## Konsequenz für den nächsten Integrationsschritt

Der geplante feste Presetstand muss bei vollständigen Bildparametern entstehen.
Eine Neuauswahl des Grainy-Film-Wegs muss zusätzlich die originale Hilfsressourcen-
Vorbereitung berücksichtigen. Danach muss die Referenz passend zum tatsächlichen
Jobende freigegeben werden; bloß jeder erfolgreiche Rücklauf aus einer Teil-
Finish-Funktion reicht dafür nicht.

Der 32-Byte-Bereich ist nun eine nachvollziehbar reservierte Grundlage dafür.
Vor seiner Nutzung bleiben alle relevanten Erzeuger, eventuelle Kopien und
Wiederverwendung sowie Abschluss-/Abbruchbedingungen zu prüfen. Menüauswahl,
Presetspeicher, Kameraplatzierung und Wiederherstellung sind weiterhin offen.
Das aktive Gesamtziel ist damit nicht erreicht.

```sh
python3 -m e120_lab.job_lifecycle \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --build-dir generated/job-lifecycle-new-build \
  --out generated/job-lifecycle-new.json
```
