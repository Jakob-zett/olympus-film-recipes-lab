# E120 / E-M10 Mark II – experimenteller Testbuild für Firmware 1.4

**Status: Offline qualifiziertes Review-Paket. Noch kein bestätigter Kamera-Test.**
Vor einem Laden muss die Kamera als E-M10 Mark II mit bereits installierter
Originalfirmware **1.4** bestätigt sein. Jakob-zetts aktueller Firmwarestand ist
noch unbekannt. Das Paket enthält nur die Hauptkomponente; andere Firmware-
Komponenten werden vorausgesetzt und sind nicht enthalten.

## Dateien

- `candidate-E120-1400-main.REVIEW.bin`: modifizierte Hauptkomponente.
- `stock-E120-1400-main.REVIEW.bin`: bytegenaue Hauptkomponente aus der
  offiziell bezogenen E120-1.4-Datei, als Gegenstück für eine Rückkehr.
- `manifest.json`: exakte Identitäten, Änderungen, Umfang und Evidenzbindung.
- `SHA256SUMS.txt`: Prüfsummen für beide Binärdateien.

Die Review-Dateien liegen weder unter einem Kamera-Installationsnamen noch in
einem `DCOLYMP`-Installationsordner. Es gibt keinen automatischen Installer.
Diese Arbeit hat keine Speicherkarte oder Kamera beschrieben.

## Was der Build verändert

Ein einzelner vorhandener Lightness-Koeffizient einer generischen Farbtabelle
wird von **−64 auf −39** geändert. Dazu ändern sich ein dekodiertes Datenbyte
und bei der Verpackung ein Prüfsummenbyte. Code, Tabellenlängen, Firmware-
Versionsfelder und Komponentenmetadaten bleiben unverändert.

Der belegte Verbraucher ist interner Modus 3, Variante 0, ohne den geprüften
alternativen Tabellen-Override. „Muted“ ist eine naheliegende Menüzuordnung:
die Firmware kennt den Diagnosebegriff `COLORTONE_FLAT`, das offizielle
[Handbuch, Seite 68](https://download.omsystem.com/pages/inst/em10m2/manual_em10m2_ENU.pdf)
beschreibt den Modus Muted als flachere Tonwiedergabe. Diese Verbindung ist
eine **Schlussfolgerung**, noch keine kameraseitig bestätigte Zuordnung.

Dies ist ein kleiner technischer Firmware-Hack zum Nachweis einer Farbänderung.
Er enthält keinen neuen HSL-Editor, keine Auswahl mehrerer Filmrezepte und
keine neue Einstellungsoberfläche. Die Versionsanzeige bleibt 1.4 und kann eine
erfolgreiche Installation daher nicht allein nachweisen.

## Was vor dem Packen geprüft wurde

- Vollständige Originalidentität, native Startdaten und exakte Verpackung.
- 20 vollständige Farbkonfigurationen mit allen Dirty-Flags.
- 40 vollständige Koeffizienten-/LUT-Uploads über beide Bänke, jeweils mit
  kaltem und warmem Cache; keine LUT-Unterschiede durch diesen Kandidaten.
- 448 Kombinationen der 56 nativen Tabellen-Auswahlschlüssel.
- 22 Prüfungen für wiederverwendete Ausgaben und Gain-Eingaben.
- Native Annahme der echten modifizierten und ursprünglichen Hauptkomponente;
  Validierungsmodus, falsche Prüfsumme, falsches Modell und Backend-Fehler.

Alle nativen Schreibanforderungen wurden im Emulator vor dem Speicher-Backend
abgefangen. Es wurden weder echte NAND-Zellen programmiert noch Bildpixel
simuliert. Der frühere Record-0-PoC wurde verworfen, weil sein Datenbyte in
einem benachbarten LUT-Upload mitgelesen wurde. Dieses Paket verwendet Record 2
außerhalb dieses Bereichs.

## Vor einem kontrollierten Kameratest

1. Den Eintrag **Firmware** im Setup-Menü der Kamera ablesen; siehe
   [Handbuch, Seite 98](https://download.omsystem.com/pages/inst/em10m2/manual_em10m2_ENU.pdf).
   Bei einem anderen oder unbekannten Stand dieses Main-only-Paket nicht laden.
2. Ausgangsbilder mit unveränderten Einstellungen aufbewahren: feste Belichtung,
   fester Weißabgleich, dasselbe farbige Motiv und die gewöhnlichen Bildmodi.
   So kann der tatsächliche Modus und die Wirkung später untersucht werden.
3. Installations- und Rückkehrweg für genau diese Kamera getrennt durchgehen.
   Die tatsächliche Kameraaktion war bisher nicht beauftragt und wurde nicht begonnen.

**Die Originaldatei ist keine garantierte Rettung nach jedem Fehler.** Sie kann
nur helfen, wenn der benötigte Update-Pfad noch erreichbar ist. Die native
Update-Routine funktioniert im isolierten Test auch mit ausgeblendeter
Farbtabelle; der physische Einstieg nach einem fehlgeschlagenen Start und ein
unabhängiger Rettungs-Bootloader sind damit nicht bewiesen.

Ein Update schreibt trotz der Ein-Byte-Änderung die ganze Hauptkomponente von
21.364.736 Bytes. Emulator-Ergebnisse garantieren weder fehlerfreie physische
Programmierung noch Bootfähigkeit oder Bildwirkung. Ein erster Hardwaretest
bleibt ein Experiment mit einem realen Risiko einer unbenutzbaren Kamera.

Quellen und ausführliche Prüfreports liegen im begleitenden `olympus-e120-lab`.
Die neue Werkzeugentwicklung ist MIT-lizenziert; die enthaltene Hersteller-
Firmware und das ursprüngliche Analyseprojekt erhalten dadurch keine neue Lizenz.
