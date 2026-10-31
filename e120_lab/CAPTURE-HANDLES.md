# E120: Lebensdauer der Bild-Handles und Metadaten

[Implementierung](capture_handles.py), [nativer Prüfbericht](evidence/capture-handles.json),
[175 Werkzeug-/Unit-Tests](evidence/checks-capture-handles.json).
Die Probe untersucht den nativen
Speicherlebenszyklus als Voraussetzung für die bildgebundene Presetauswahl.
Sie legt keine Presets oder neuen Menüeinträge an.

Der gespeicherte Lauf besteht mit 656.779 ausgeführten Firmware-Instruktionen.
Vergabe, Getter und beide Aufräumfunktionen kehren über ihre ursprünglichen
Rücksprünge zurück; die Moduserfassung bleibt auf die zwei unten beschriebenen
Ausschnitte begrenzt. Die 175 allgemeinen Tests sind davon getrennte
Werkzeug-/Unit-Tests und kein zusätzlicher Kamera- oder Pixelnachweis.

## Ursprüngliche Verwaltung

Die Tabelle bei `0x618471a8` enthält 29 Zeilen mit jeweils 20 Bytes. Die
ursprüngliche Initialisierung `0x6022df5d` löscht deren Gültigkeitsfelder.
Index 0 ist reserviert; die Vergabe und der Metadaten-Getter akzeptieren
Bild-Handles 1 bis 28. Diese Zahlen sind **keine Profilplätze**.

| Feld einer Zeile | Im untersuchten Code belegte Verwendung |
| --- | --- |
| +0, 16 Bit | Zustandsbits; Bitwert 4 kennzeichnet vorhandene Metadaten |
| +12, 32 Bit | Zeiger auf Metadaten |
| +16, 16 Bit | Ressourcenkennung des Metadatenblocks |
| +18, 16 Bit | zusätzlicher Zustand; Wert 1 führt vor Freigabe zu einer Diagnose |

Die originalen Abschnitt-3-Initialisierer richten für Klasse `0x1500` einen
Pool mit 28 Blöcken zu `0xa400` Bytes ab `0xbdb753c0` ein. Der Deskriptor liegt
bei `0xa1c29020`. Die Probe führt diese Initialisierer aus. Sie setzt keine
erfundenen Erfolgswerte für Allokation oder Ressourcenauflösung ein.

Die Vergabe `0x6022df9d` sucht einen freien Tabellenplatz und ruft den originalen
Ressourcenmanager auf. Erst nachdem dieser einen Block ausgewählt und dessen
Zeiger in der Tabelle abgelegt hat, stellt der Host die zugehörigen Speicherbytes
bereit. Die Firmware setzt anschließend das Metadatenfeld +19764 auf null und
aktiviert Bitwert 4. Der vollständige Getter `0x6022e4a7` liefert den Zeiger.

## Verbindung zur erfassten Moduswahl

Der Test wählt die bestehenden öffentlichen Modi 1 und 12 über deren originalen
Setter. Am Eingang des Metadatenproducers `0x60237ce2..0x60237cf1` wird der
Bild-Handle aus dem Argument geladen, durch den vollständigen Getter aufgelöst
und der Metadatenzeiger auf dem Stack abgelegt. Der separate Schreibabschnitt
`0x60237db8..0x60237de7` übernimmt anschließend Rohwert 2 beziehungsweise 104
nach Metadatenbyte +18475. Es sind **zwei getrennte Ausschnitte**: Der dazwischen
liegende Producer wird ausdrücklich nicht ausgeführt.

Damit wird die Zuordnung nicht allein durch einen vom Host geratenen
Metadatenzeiger hergestellt. Die beiden tatsächlich vergebenen Bildobjekte
erhalten getrennte Moduswerte; die spätere aktuelle Auswahl darf den Wert des
ersten Objekts nicht verändern. Das ist noch kein Aufnahmeauslöser und kein
privater Rezeptproducer.

## Warum ein Zeigervergleich allein nicht reicht

Der Freigabeweg `0x6022e1af` ruft den Metadatenabbau `0x6022e754` auf. Dieser
gibt gegebenenfalls die verschachtelte Ressource aus Metadaten +19764 frei,
danach die Ressource aus Tabellenfeld +16 und löscht Bitwert 4. Er löscht
**nicht** die gespeicherten Zeiger und Ressourcenkennungen. Der Getter prüft
die Gültigkeit vor dem Lesen des Zeigers.

Die reproduzierbare Probe vergibt zwei Bilder, gibt das erste frei und fordert
einen neuen Platz an. Sie verlangt als Gegenprobe dieselbe Bildnummer, Adresse
und Ressourcenkennung sowie weiterhin vorhandene alte Nutzdaten. Getrennte
Markierungen in beiden Blöcken prüfen, dass die Freigabe und Wiederverwendung
das noch gültige zweite Bild nicht verändern. Die Markierungen erklären keine
Metadatenbytes zum freien Presetspeicher.

Nach allen Freigaben muss der gesamte geprüfte Pooldeskriptor bytegleich zum
Initialzustand sein und jede Tabellenzeile ungültig. Beim Getter für einen
freigegebenen Platz wird vor dem ursprünglichen Diagnosepfad angehalten;
dieser wird weder erfolgreich simuliert noch als ausgeführt ausgewiesen.

## Konsequenz für die Preset-Erweiterung

Eine zusätzliche Zuordnung muss am Lebenszyklus des Bildes hängen. Ein globaler
aktueller Look oder allein `(Handle, Metadatenzeiger, Ressourcenkennung)` ist
keine dauerhafte Bildidentität: Alle drei Werte können wiederverwendet werden.
Die Erweiterung benötigt eigene, ausdrücklich reservierte Verwaltungsdaten und
eine Freigabe beziehungsweise Generationserkennung. Unbekannte Tabellenfelder
oder scheinbar unbenutzte Metadatenbereiche sind dafür nicht freigegeben.

Der andere Weg `0x6022e23d` muss getrennt behandelt werden: Die Disassemblierung
zeigt, dass er andere Bildressourcen und gegebenenfalls die verschachtelte
Ressource freigibt, den Metadatenblock und Bitwert 4 aber beibehält. Ein pauschaler
Reset der Presetzuordnung an jedem vermeintlichen „Freigabeaufruf“ wäre deshalb
falsch. Die erweiterte Probe führt diesen vollständigen alternativen Ablauf für
das zweite Bild aus: Bitwert 4, Zeiger, Ressourcenkennung, sämtliche
Metadatenbytes und der Pooldeskriptor müssen erhalten bleiben. Der Getter muss
weiter funktionieren. Die verschachtelte Ressource ist in diesem Szenario null;
deren tatsächliche Freigabe ist damit nicht geprüft.

## Reproduktion und Grenzen

```sh
python3 -m e120_lab.capture_handles \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/capture-handles-new.json
python3 -m unittest e120_lab.test_capture_handles -v
```

Die Semaphore-25-Aufrufe sind auf die drei Vergabe-/Aufräum-Aufrufpaare beschränkt;
unerwartete Aufrufer, IDs, Rücksprungrahmen, Wiedereintritt und unpaarige Freigaben
werden abgewiesen. Die bestehenden eng begrenzten Semaphore-100- und
Speicherausschlussmodelle bleiben aktiv. Physische Nebenläufigkeit wird nicht
simuliert. Ein deaktiviertes Allokationsprotokoll ist ausdrücklich vorgegeben;
der native Aktivitätssetter stellt das geprüfte Leerlaufszenario her.

Nur Vergabeargument 0 mit den geladenen Original-Standardwerten wird ausgeführt.
Tabellenfeld +18 behält in dieser Probe das Initialisierungsmuster; aktive oder
eingereihte Bilder, Speichermangel, weitere Vergabevarianten und ein kompletter
Aufnahmeablauf sind damit nicht qualifiziert. Es entstehen keine Pixel, kein
vollständiges JPEG, keine permanente Speicherung und keine Kamera-Verbindung.
