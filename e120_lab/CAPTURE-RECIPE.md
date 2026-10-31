# Eigene Rezeptkopie am ursprünglichen Bildobjekt

[Implementierung](capture_recipe.py), [Zusatzcode](asm/capture_recipe.s).
[Aktueller Prüfbericht mit Leserreferenzen](evidence/capture-recipe-leases.json),
[erster Prüfbericht ohne Leserreferenzen](evidence/capture-recipe.json),
[177 Werkzeug-/Unit-Tests](evidence/checks-capture-recipe.json),
[Assemblier-/Regressionsnachweis](evidence/capture-recipe-assembly.json).
Dieser Prototyp setzt die Ergebnisse aus [CAPTURE-HANDLES](CAPTURE-HANDLES.md)
in eigenen MN103-Maschinencode um. Die Zuordnung wird beim originalen Anlegen
und endgültigen Freigeben der Metadaten automatisch verwaltet. Das Übernehmen
des Rezepts ist zunächst eine ausdrückliche native API; Menüauswahl und
automatischer Rezeptproducer sind damit noch nicht verbunden.

Der spätere [Auswahl-/Capture-Adapter](PRESET-SELECTION.md) ruft diese API
inzwischen automatisch am ursprünglichen Producer-Eingang auf. Der hier
beschriebene Bausteintest behält seine ausdrücklichen API-Aufrufe und Grenzen.

Der aktuelle Lauf mit Leserreferenzen besteht mit 285.753 ausgeführten
Instruktionen im Emulator; der Zusatzcode umfasst jetzt 869 Bytes. Der erste
Lauf ohne Leserreferenzen hatte 264.841 Instruktionen und 646 Bytes Zusatzcode.
Die gemeinsame vorhandene
Erweiterung mit 2100 Bytes und die bestehende Snapshot-Implementierung mit
838 Bytes bleiben bytegenau unverändert; die Änderung dort exportiert nur den
bereits vorhandenen Prüfeinstieg als Linkersymbol. Der Einbau des neuen
Capture-Codes in das gemeinsame Firmware-Bundle steht noch aus.

## Zwei unterschiedliche Lebensdauern

Die bisherige [Jobkopie](JOB-OWNED-PRESET.md) entsteht erst am Verarbeitungsjob.
Der neue Bildspeicher hält die Auswahl bereits am vorher existierenden
Bild-Handle. Das ist nötig, damit spätere globale Einstellungen und mehrere
Verarbeitungen derselben Aufnahme nicht unbemerkt ein anderes Rezept liefern.
Der neue Speicher ersetzt die Jobkopie nicht. Der
[Anschluss am ursprünglichen Prepare-Aufruf](IMAGE-JOB-BRIDGE.md) übernimmt
jetzt eine Leserreferenz und erzeugt daraus die unabhängige Jobkopie. Der
geprüfte Jobpfad benötigt dabei keinen zusätzlichen SourceOwner.

## Ausdrücklich eigener Speicher

Ein separater 480-Byte-Bereich enthält einen 16-Byte-Header und 29 Zeilen zu
16 Bytes. Zeile 0 bleibt reserviert; Zeilen 1..28 entsprechen den nativen
Bild-Handles. Jede Zeile enthält Metadatenadresse, Rezeptzeiger, Generation
und einen vorbereiteten Rohmoduswert. Die tatsächlichen Rezeptbytes liegen in
einer eigenen Allokation von 4200 Bytes: 16 Bytes Verwaltungsheader und
4184 Bytes Rezept. Der Header enthält Signatur, Referenzzahl, Bildgeneration
und Rezeptgröße. Die Verwaltungsbereich-Signatur ist dafür jetzt `E2CR`.
Keine ursprüngliche Metadatenlücke,
Tabellenreserve oder unqualifizierte Property wird dafür verwendet.
Bei 28 gleichzeitig gebundenen Bildern wären das rechnerisch 118.080 Bytes
für Verwaltung und Kopien, ohne Heap-Verwaltung und weitere Jobkopien. Die
Verfügbarkeit dieses Speichers auf der Kamera ist noch nicht geprüft.
Bereits aus der Bildzuordnung entfernte Kopien können bis zum Ende ihrer
aktiven Leser zusätzlich weiterleben; ihre Anzahl ist nicht allein durch die
28 aktuellen Bild-Handles begrenzt.

Die Adressen `0x1c800000` für Code und `0x1c820000` für Verwaltung sind ausdrücklich
getrennte Emulatorregionen. Sie sind **keine freigegebenen Kameraadressen**.
Auch die Initialisierung des Bereichs ist ein ausdrücklicher Aufruf im Labor;
ihre Einbindung in den Bootablauf fehlt. Der Initialisierer verlangt einen
neuen Null-Header und löscht den übrigen Bereich selbst. Ein erneuter Aufruf
nach Initialisierung wird abgewiesen, damit keine aktiven Daten verschwinden.

## Native Eingriffe und API

| Einstieg | Verhalten |
| --- | --- |
| `0x6022e17a` | Nach nativer Ressourcenvergabe: neue Metadatenadresse erfassen, Generation erhöhen, alte eigene Zuordnung beseitigen, ursprüngliche Initialisierung fortsetzen. |
| `0x6022e754` | Vor dem ursprünglichen Metadatenabbau: Zuordnung entfernen und deren Besitzreferenz abgeben. Der letzte Nutzer gibt die Rezeptallokation frei. |
| `image_recipe_bind` | Ein gültiges v2-Rezept aus einem nativen SourceOwner übernehmen; bereits gebundene Bilder behalten ihre Kopie. |
| `image_recipe_get` | Kopie nur bei gültigem Bild und übereinstimmender Metadatenadresse zurückgeben. |
| `image_recipe_acquire` / `image_recipe_release` | Vor dem Kopieren eine gezählte Leserreferenz erwerben und danach abgeben; eine bereits erworbene Referenz überlebt die Bildfreigabe. |

Der alternative Originalweg `0x6022e23d` behält die Metadaten. Er durchläuft
deshalb den vollständigen Rezeptabbau nicht. Die Allokations-/Freigabehaken
setzen die überschriebenen Originalinstruktionen exakt fort. Es gibt keinen
Export eines Updatecontainers.

Die Bindung verwendet dieselbe v2-Prüfung wie die Jobkopie: interne Zeiger,
Header, WB-Bereich, Kornbereich sowie Bereich und Ausrichtung des nativen
Grundkurvenzeigers werden geprüft. Die
ursprüngliche SourceOwner-Referenz wird nur während Prüfung und Kopie gehalten.
Die 4184 Bytes umfassen die bisherigen HSL-/Farbtabellen, eigene Tonkurve,
WB-Verschiebungen, Korn-Gain und die 99 Bytes nativer Zusatzparameter. Die beiden
internen Zeiger werden auf die neue Kopie umgestellt. Dies erschließt noch
keine zusätzlichen Regler über den bisherigen v2-Umfang hinaus.
Die ursprünglichen Tabellen-Generationskennungen bleiben in dieser Bildkopie
erhalten. Der spätere Jobanschluss muss weiterhin die bereits geprüfte Vergabe
frischer Kennungen verwenden; die Bildkopie darf nicht ungeprüft als fertiger
Cache-Descriptor in einen Job eingehängt werden.

Allokation und längere Kopie benötigen den erklärten Taskkontext mit
freigegebenen Interrupts. Vor Veröffentlichung werden Bildgültigkeit,
Metadatenadresse, Generation und noch freie Zuordnung erneut geprüft.
Bei Fehlern wird keine neue Zuordnung veröffentlicht. Der Rohmoduswert 3
beziehungsweise 104 ist nur vorbereitete Information für die bestehenden
gewöhnlichen/Korn-Testpfade; er verändert noch keine Kamera-Modusauswahl.
Der spätere Capture-Anschluss muss die Fehlerrückgabe auswerten und darf sie
nicht als Moduswert weiterreichen. Diese Fehlerbehandlung ist noch kein
Bestandteil eines automatischen Capture-Hooks.

Der Test verwendet zwei unterschiedliche v2-Blöcke mit verschiedenen Farben,
Tonkurven, WB-Verschiebungen und Korn-Gains. Er prüft Wiederbindung,
teilweises Aufräumen, endgültige Freigabe, Wiederverwendung derselben Bild-
und Heapadressen, Allokationsfehler, ungültige Werte, ausgeschaltete Interrupts
und einen vollen Quellen-Referenzzähler. Eine weitere kontrollierte
Zwischenschaltung gibt das Bild nach 160 kopierten Bytes frei und vergibt es
neu: Die angefangene Kopie muss nach dem Generationenvergleich verworfen und
freigegeben werden. Diese Gegenprobe ersetzt keinen realen RTOS- oder
Mehrkerntest.

## Reproduktion und verbleibende Anschlüsse

```sh
python3 -m e120_lab.capture_recipe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/capture-recipe-new
python3 -m unittest e120_lab.test_capture_recipe -v
```

SourceOwner-Konstruktion, Auswahl, Veröffentlichung, Referenzzählung,
Metadatenverwaltung und eigener Zusatzcode laufen nativ. Für den SourceOwner
und die eigenen Rezeptkopien liefert das Labor begrenzte Heap-Allokationen;
Freigaben entfernen deren Speicher sofort. Der originale Metadaten-Pool läuft
weiter mit seinen eigenen Vergabeentscheidungen. RTOS-Sperren bleiben die
bereits dokumentierten konfliktfreien Modelle.
Wie in der Handle-Probe handelt es sich um noch nicht eingereihte Testbilder;
das ursprüngliche Tabellenfeld +18 behält das Initialisierungsmuster. Ein
kompletter Aufnahmeauslöser oder ein aktiver Aufnahme-/Vorschauzyklus wird
nicht ausgeführt.

Der einfache Getter liefert weiterhin nur einen geliehenen Zeiger. Für den
Verarbeitungsanschluss wird die neue Acquire/Release-API verwendet: Die
Bildzuordnung hält eine Referenz, jeder aktive Leser eine weitere. Die
Bildfreigabe entfernt sofort die Zuordnung, lässt eine noch gelesene Kopie aber
am Leben. Ein neues Bild am selben Handle erhält eine getrennte Allokation.
Erst der letzte Leser gibt die alte Allokation frei. Falsche Metadaten und ein
voller Leserzähler werden ohne Zähleränderung abgewiesen.

Der Aufrufer muss das ursprüngliche Bild **bis zum Erwerb** der Leserreferenz
besitzen. Wiederverwendete nackte Handles sind keine dauerhaften Bildidentitäten.
Die geprüften Zwischenabläufe ersetzen keinen physischen Mehrkern-/RTOS-Test;
wiederholte RAW-Entwicklung und weitere Aufnahmewege bleiben offen.

Offen bleiben die automatische Rezeptwahl am Capture-Producer, weitere
Capture-/Verarbeitungswege, zusätzliche Menüeinträge, permanente
Profilspeicher, physischer Speicher-/Bootnachweis und erfolgreiche vollständige
Pixelverarbeitung. Der Prototyp ist kein installierbares Kamerapreset und keine
visuell abgestimmte Fuji-Simulation.
