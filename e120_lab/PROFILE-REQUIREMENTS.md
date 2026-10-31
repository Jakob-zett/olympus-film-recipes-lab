# Zielvorgabe: zusätzliche Profile erst nach Erschließung der Regler

**Aktuelle Steuerung vom 31.10.2026:** Fokus auf dem Firmware-Hack und
kameraseitig anwendbaren Presets mit möglichst vollständigen Bildparametern.
Weitere Mac-Presetbearbeitung ist kein Arbeitsziel. Die Bausteine sollen jetzt
in einen gemeinsamen, bildgebundenen Datenweg integriert werden; der Umfang
verfügbarer Regler muss belegt bleiben. [Erster Integrationsnachweis](PRESET-TRANSPORT.md).
Die folgenden früheren Priorisierungen dokumentieren die Vorgeschichte; sie
begründen keinen erneuten Vorrang für Desktop-Lookarbeit.

Jakob-zett hat den Umfang am 25.10.2026 präzisiert: Gewünscht sind drei **zusätzliche**
Profile mit umfassender Feinabstimmung, einschließlich Körnung. Vorhandene
Olympus-Bildmodi sollen dafür nicht ersetzt werden. Die Zielrichtungen bleiben
Classic Chrome, Classic Negative und Acros; **Rezepte und zusätzliche Menüeinträge
sind noch nicht angelegt**.

Das frühere Ein-Parameter-Testpaket ist lediglich technischer Vorlauf. Es erfüllt
diese Zielvorgabe nicht und ist kein geeigneter Test für die drei gewünschten Looks.

**Präzisierung vom 30.10.2026:** Jakob-zett möchte den Ausbau nur bei ausreichend
naher Annäherung an die Fuji-Vorbilder. Zuerst einen zusätzlichen Profilplatz
zu bauen, erfüllt dieses Kriterium nicht. Die aktuelle Arbeit fokussiert die
notwendigen Farb-/Tonwertänderungen und ausdrücklich weiterhin Körnung.
Bildwirkung und Machbarkeit haben Vorrang vor der bloßen Vollständigkeit
einer Reglerliste. Alle Grenzen zwischen Transport, Pixelwirkung und visueller
Ähnlichkeit bleiben kenntlich.

**Weitere Präzisierung am 30.10.:** Sehr nah am Look genügt; eine 1:1-
Reproduktion ist ausdrücklich nicht erforderlich. Die verfügbaren
[Fuji-Referenzen](FUJI-REFERENCES.md) sollen die sichtbare Abstimmung unterstützen.
Eine abweichende, aber überzeugende Olympus-Kornstruktur ist möglich. Das
erlaubt keine unbelegten Aussagen über direkt auf der Kamera verfügbare Regler.

## Was „Zugriff auf die Parameter“ hier bedeutet

Ein lesbares Wort im Firmwareabbild ist noch kein nutzbarer Profilregler.
Für jeden Regler müssen wir Quelle, Format, gültige Werte, tatsächlichen
Verbraucher und Zusammenspiel mit anderen Stufen kennen. Für zusätzliche
Profile kommen Speicherung, Auswahl, Reset, Moduswechsel und ein stabiler
Schnappschuss pro Aufnahme hinzu. Ein im Emulator beschriebenes Register
beweist noch keine bestimmte Wirkung im JPEG.

Der Arbeitsumfang umfasst die für Bildlooks relevanten Kategorien:

- Farbsättigung und Farbton global bzw. nach Farbsektoren; HSL und Matrizen.
- Tonkurve, Kontrast, Schatten, Mitteltöne und Lichter.
- Weißabgleich und Farbverschiebung; Abhängigkeit von Belichtung/ISO.
- Schwarzweiß-Konvertierung, Farbfilter und Tonung.
- Körnung: Stärke, Struktur/Größe, Verteilung über Helligkeiten und ggf. ISO.
- Schärfung: Gain, Schwellen/Coring, Begrenzungen und räumliche Verarbeitung.
- Rauschfilter und Langzeit-Rauschminderung als getrennte Funktionen.
- Dynamik-/Highlight-Behandlung, Farbraum und kreative Abschattung.
- Getrennte neue Profilspeicher, Menüauswahl und konsistente Wirkung in den
  jeweils qualifizierten Aufnahme-, Vorschau- und RAW-Entwicklungspfaden.

Die Liste ist eine zu erschließende Oberfläche, **keine Liste bereits verfügbarer
Regler**. Falls eine Funktion nur als anderes Verfahren existiert oder eine
eigene Implementierung bräuchte, wird das ausdrücklich ausgewiesen.

## Fuji-Vorbilder und technische Grenze

Die drei Namen beschreiben die Zielästhetik. Sie sind weder eine belegte
Beliebtheitsrangliste noch portierte Fujifilm-Verfahren.

- [Classic Chrome](https://www.fujifilm-x.com/global/products/film-simulation/classic-chrome/):
  zurückhaltende Farben, reduzierte Magentawirkung und kühlere Schatten.
- [Classic Negative](https://www.fujifilm-x.com/global/products/film-simulation/classic-neg/):
  kräftigere Tonwerttrennung und unterschiedliche Farbtendenzen in hellen und dunklen Bereichen.
- [Acros](https://www.fujifilm-x.com/global/products/film-simulation/acros/):
  differenzierte Schwarzweiß-Töne und eine von Signal/Helligkeit abhängige Textur.

Fujifilm-Rezepte setzen auf bereits vorhandene Filmsimulationen auf. Deren
Sensorkennlinien, Pixelverarbeitung und Körnung werden durch dieselben
Sliderzahlen auf einer Olympus nicht automatisch reproduziert. Color Chrome,
Color Chrome FX Blue und Fuji-DR-Verfahren werden daher nicht als bereits
vorhandene Olympus-Schalter behauptet.

## Reihenfolge und Abnahme

1. Jede Kategorie erhält einen Evidenzstand im [Reglerinventar](CONTROL-SURFACE.md).
   Körnung, Tonwertsteuerung, Schärfung und Rauschfilter haben Priorität.
2. Ein Regler gilt erst nach nativer Transport-/Verbraucherprüfung als technisch
   angeschlossen. Wertebereiche, andere Modi und wiederverwendete Bildobjekte
   benötigen Gegenproben. Unbekannte Eingaben bleiben ungemappt.
3. Für Körnung muss insbesondere geklärt werden, ob Stärke und Größe getrennt
   steuerbar sind und wie der Effekt mit Schwarzweiß/Farbe sowie Rauschfilter
   und Schärfung zusammenspielt. Ein Combiner-Register allein genügt nicht.
4. Vor drei zusätzlichen Einträgen müssen E120-Registrierung, Speicherformat,
   Menüressourcen und Profil-IDs qualifiziert sein. Es werden keine freien IDs,
   RAM-Slots oder Speicherbereiche geraten.
5. Für die Machbarkeitsentscheidung beginnen konkrete Look-Anforderungen und
   nach Möglichkeit begrenzte Bildvergleiche bereits vor zusätzlichen Profilen.
   Ein frei gestalteter Desktop-Filter gilt nicht als Nachweis für die
   Umsetzung auf der E120. Die tatsächliche visuelle Abstimmung benötigt
   nachvollziehbare Referenzen und qualifizierte Pixelverarbeitung.

Das ist ein Ausbau des Forschungsprojekts. Vollständige Fuji-Parität wird
nicht zugesichert, solange diese Punkte nicht nachgewiesen sind. Die Kamera
wird in dieser Phase weder angesprochen noch aktualisiert.
