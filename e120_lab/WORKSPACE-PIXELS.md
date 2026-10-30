# Originale Desktop-Pixelbausteine mit E120-Referenzen

Stand: 30.10.2026. Erstmals wurden originale Olympus-Desktopfunktionen auf
kontrollierten Farbwerten und einem synthetischen Bild ausgeführt. Das ist
mehr als ein Konfigurationsnachweis, aber weiterhin kein kompletter E120-
Renderer und kein kalibriertes Fuji-Rezept.

## Eingabe und Herkunft

Jakob-zett hat `OWSetup.dmg` heruntergeladen. Das Paket wurde schreibgeschützt
geöffnet und ins ignorierte Verzeichnis `om_workspace/` entpackt. Der Installer
und seine Skripte wurden nicht ausgeführt. Die Anwendungsversion ist **2.5.0.2**.
macOS bestätigte außerhalb der eingeschränkten Prüfumgebung die gültige
Signatur von OM Digital Solutions Corporation, Team `G7555NN639`, und die
Apple-Notarisierung. Die erste eingeschränkte Signaturabfrage hatte ein
unbestätigtes Ergebnis geliefert; maßgeblich ist die vollständige Prüfung.

Die offiziellen Seiten beschreiben [Workspace-Bildbearbeitung](https://software.omsystem.com/omworkspace/en/)
und den [seriennummerpflichtigen Download](https://download.omsystem.com/pages/owdownload/en/).
Die macOS-Dateien sind lokale proprietäre Eingaben und bleiben vom Git-Commit
ausgeschlossen. [Eingabeprotokoll](evidence/workspace-inputs.json).

## Datenvergleich

[Suchwerkzeug](workspace_match.py), [vier gezielt verglichene Bibliotheken](evidence/workspace-matches.json),
[erweiterte Suche über 131 Mach-O-Dateien](evidence/workspace-library-inventory.json).

- Die sechs gesuchten E120-Tonkurven kommen bytegleich in Pomegranate vor,
  einschließlich Grainy Film I/II. Weitere Kopien existieren in Peony.
- Die PEN-F-COLOR-Tabelle ist bytegleich in Acacia vorhanden und dient nur als
  Referenz, nicht als E120-Identitätsnachweis.
- Lilac enthält mehrere einzelne E120-Records; die komplette untersuchte
  E120-Tabelle wurde in diesen Bibliotheken nicht bytegleich gefunden.
- `OlyMuse_arm.framework/.../Resources/Noise.PNG` enthält drei identische
  RGB-Kanäle. Jeder Kanal stimmt in **allen 2.359.296 Bytes** mit dem originalen
  E120-Kornasset überein: 1536×1536 Werte, Bereich 0…63.

Fehlende Binärtreffer beweisen keine fehlende Funktion. Tabellen können aus
ORF-Metadaten, anderen Ressourcen oder Transformationen stammen. Genau die
automatische Modell-/RAW-Zuordnung ist noch offen.

## Native Farbreaktion

[Implementierung](workspace_color_probe.py), [Ergebnisse](evidence/workspace-color-probe.json).
Die ARM64-Bibliothek `OlyPomegranate_arm` ist durch ihren vollständigen Hash
gebunden. In einem eigenen Prozess werden nur die untersuchten Methoden
`CYC16Bit::SetNVTableParameters` und `CYC16Bit::ColorCorrect` aufgerufen.
Private Adressen werden relativ zum geladenen, verifizierten Modul aufgelöst.

Der Parameterblock enthält unsere originale 3028-Byte-E120-Tabelle bei +`0x4ae`.
Diese Struktur entspricht den direkten Tabellenlesezugriffen der originalen
Funktionen. Der reguläre Desktop-Pixelpfad ruft beide Sechsergruppen auf;
diese beiden Aufrufe werden hier auf internen H/S/Y-Testwerten wiederholt.
Ein echter E120-ORF wurde dabei **nicht** eingelesen.

2.560 Eingangspunkte decken 128 Farbwinkel, vier Sättigungen und fünf
Helligkeiten ab. Alle 36 H/S/L-Felder werden einzeln um den Rohwert +17 verändert.
Insgesamt laufen 204.800 originale skalare Korrekturaufrufe einschließlich
Kontrollen und Wiederherstellung. Quellparameter und Objektpuffer bleiben
unverändert; Randmarkierungen prüfen Überschreibungen.

Wesentliche Ergebnisse:

- Die Quellmaske `0x03c7` aktiviert Records **0, 1, 2, 6, 7, 8, 9**.
  Änderungen an den übrigen Records haben im getesteten Desktoppfad keine
  Wirkung. Elf nichtleere Geometrien bedeuten also nicht elf aktive Regler.
- Die Farbreaktion ist tatsächlich helligkeitsabhängig. Die Verläufe sind
  nicht pauschal als einfache Schatten-/Lichtergrenzen interpretierbar.
- H-Änderungen können neben dem Farbwinkel auch die Helligkeitskorrektur
  geringfügig verändern. Getrennte Koeffizienten garantieren keine vollständig
  unabhängige sichtbare Wirkung.
- Nullsetzen sämtlicher H/S/L-Amplituden sowie separat Nullsetzen der
  Bereichsmaske ergibt für das gesamte Raster exakt null Korrektur.
  Nach Wiederherstellung sind alle Originalantworten wieder identisch.

Farbnamen wie „Grün“ und „Haut“ sowie absolute Kamerasliderwerte fehlen noch.
Die Testwerte sind interne H/S/Y-Koordinaten, keine fotografisch kalibrierte
RGB-Palette. Auch die physische ISP-Rechnung ist damit nicht nachgebildet.

## Native Körnung auf einem Testbild

[Implementierung](workspace_grain_probe.py), [Ergebnisse](evidence/workspace-grain-probe.json).
Der unveränderte `COlyRawArt_GrainyFilmDC9`-Baustein aus `OlyMuse_arm` verarbeitet
ein 256×64-Testbild mit einem 16-Bit-Helligkeitsverlauf und absichtlich
nichtneutralen Farbkanälen. Ein Framework-Bundle wird ausschließlich im
Arbeitsprozess registriert, damit der native Ressourcenleser `Noise.PNG` findet.

Drei Desktop-Texturskalierungen (0,5 / 1 / 2) erzeugen Texturen von
768×768 / 1536×1536 / 3072×3072. Bei Skalierung 1 entspricht die native
16-Bit-Textur exakt dem E120-Asset multipliziert mit 257, mit einer separaten
nullgefüllten Zwischenlane. Der native Renderer liefert je 16.384 Pixel.

Für jedes Pixel stimmt eine separat formulierte Prüfung:

`Y_out = gamma[min(65535, Y_in + noise)]`

Gamma und skalierte Textur werden durch die originalen Desktopfunktionen
erzeugt. Es ist die Desktop-Standardkurve dieses Testobjekts, nicht eine
behauptete E120-/Acros-Abstimmung. Wiederholungen sind bytegleich, Quellen
bleiben unverändert und alle getesteten Pufferränder intakt.

**Der Filter setzt Cb und Cr auf konstante Neutralwerte.** Er ist damit kein
farberhaltender Korn-Overlay. Die Texturskalierung ist außerdem noch nicht
auf die Kamerageometrie oder die rohen Kameramischerwerte 0/512/1024 abgebildet.
Korngröße im Desktopversuch und kalibrierte Kornstärke auf der Kamera bleiben
unterschiedliche Nachweise.

Die [Teststreifen](../generated/workspace-pixel-preview/workspace-grain-swatches.png)
zeigen echte Ausgaben dieses Desktopbausteins. Sie sind keine Kameravorschau
und kein Fuji-Rezept. Die horizontale Vergrößerung dient nur der Darstellung.

## Nächster sinnvoller Schritt

1. An einem unveränderten E120-ORF den tatsächlich verwendeten Desktoppfad
   und die Herkunft seiner Farbparameter bestätigen.
2. Die Farbreaktion mit einer bekannten RGB-Eingabe und neutraler Kontroll-
   verarbeitung verbinden, um Farbsektoren und Helligkeitsabhängigkeit zuzuordnen.
3. Den Kornpfad von seiner erzwungenen Schwarzweiß-Ausgabe trennen und
   Kameramischer sowie Desktopmischung gegeneinander abgleichen.
4. Erst daraus einen ersten Classic-Chrome-Kandidaten und Vergleichsbilder
   ableiten. Eine überzeugende Ähnlichkeit wird hier noch nicht behauptet.

Die anschließende [echte RAW-Probe](DAYLIGHT-ORF.md) ergänzt inzwischen die
vollständige Desktopentwicklung einer E120-Aufnahme, den bytegenauen CMIO-T-
Abgleich und die Wirkung eines begrenzten CMIO-P-Edits mit identischer
unveränderter Kontrollentwicklung. Die genaue interne Modulwahl bleibt offen.

## Reproduktion

`--frameworks` bezeichnet das entpackte Verzeichnis `OM Workspace.app/Contents/Frameworks`.
Die nativen Probes benötigen macOS ARM64 und genau die geprüften Binärhashes.
Sie starten einen begrenzten Kindprozess mit lokalem Framework-Suchpfad.

```sh
python3 -m e120_lab.workspace_color_probe --stock ORIGINAL_E120_14.BIN \
  --frameworks '/path/to/OM Workspace.app/Contents/Frameworks' --out generated/color-new.json
python3 -m e120_lab.workspace_grain_probe --stock ORIGINAL_E120_14.BIN \
  --frameworks '/path/to/OM Workspace.app/Contents/Frameworks' --out generated/grain-new.json \
  --preview-dir generated/grain-preview-new
```
