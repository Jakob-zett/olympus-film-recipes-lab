# E120-Reglerinventar

**Aktueller Integrationsstand, 1. November:** Der kleine
[Marker-/Verbraucherpfad](NATIVE-MARKER-RECIPES.md) verbindet zwei feste
HSL-/Ton-/WB-/Korn-Definitionen mit Aufnahme-Kennung, früher Konstruktorwahl
und nativen Konfigurationsverbrauchern. Wechsel und neutrale Gegenprobe
bestehen unter den dokumentierten Diagnosegrenzen. Die älteren Absätze unten
beschreiben Teilpfade und frühere Prototypen. Ein vollständiger Kamerapfad,
persistente freie Profilregler und sichtbare Fuji-Ähnlichkeit fehlen weiterhin.

**Integrationsgrenze:** Die [Prüfung des äußeren Aufrufwegs](CAPTURE-ORDER.md)
hat eine zu späte Körnungseinbindung nachgewiesen. Auswahlposition und normaler
WB-Einstieg sind korrigiert; die vollständige frühe Presetbindung mit allen
Freigabepfaden bleibt offen. Die Fähigkeiten unten sind Labor-/Teilpfadbelege,
keine bereits auf der Kamera verfügbaren Presetregler.
Der [Job-Lebenszyklus](JOB-LIFECYCLE.md) präzisiert die tatsächliche
Allokationsgröße und schafft eine ausdrücklich reservierte Speichergrundlage
für einen ganzen Bildauftrag. ART benötigt außerdem die originale
Hilfsressourcen-Vorbereitung. Die langfristige Bindung ist noch nicht aktiv.
Die [eigene Presetkopie](JOB-OWNED-PRESET.md) ergänzt inzwischen native
Capture-/Drop-Funktionen sowie Packer-/Destruktoradapter. Ihre automatische
Zuordnung zu tatsächlichen Aufnahmezyklen und die ART-Anbindung bleiben offen.

**Stand: unvollständig erschlossen.** Drei zusätzliche Profile und die gewünschten
Looks sind noch nicht angelegt. Seit dem 31.10. liegt der Schwerpunkt auf der
kameraseitigen Integration: [private Farb-/Tonwertblöcke und WB im Bildauftrag](PRESET-TRANSPORT.md).
Die [native Besitzer- und Umschaltprobe](PRESET-PUBLICATION.md) ergänzt
Arbeitsblockauswahl, Referenzen und wartende Veröffentlichung für zwei offene
Aufträge. Sie implementiert noch keine gemeinsame Menüauswahl sämtlicher Werte.
Der [WB-Bindungsprototyp](PRESET-BIND.md) verbindet jetzt relative WB-Shifts
per zusätzlichem Kamera-Maschinencode mit dem behaltenen Farb-/Tonwertblock.
Das gilt für einen Emulatorpfad, noch nicht für alle Aufnahmen, absolute
WB-Auswahl oder die Körnung.
Die anschließende [Korn-Anbindung](PRESET-GRAIN-BIND.md) verbindet einen eigenen
rohen Textur-Gain, Farberhalt und die Schlusskurve über native Operation-Records
mit dem gehaltenen Preset. Ihre Aufnahme-Reihenfolge ist bislang eine explizite
Testkomposition, kein vollständig ausgeführter Kamerapfad.
Das folgende Raster unterscheidet vorhandene Kamerafunktionen, native Befunde
und tatsächlich qualifizierte neue Profilregler.

Die [Desktop-Pixelproben](WORKSPACE-PIXELS.md) ergänzen den Firmwarestand:
E120-Tabellendaten laufen im originalen skalaren Desktop-Farbbaustein; ein
originaler Desktop-Kornfilter rendert Teststreifen mit exakt gleichem Kornasset.
Automatische E120-RAW-Zuordnung, physische ISP-Gleichheit und Fuji-Ähnlichkeit
bleiben offen. Die Source-Maske aktiviert sieben der zwölf untersuchten Records;
H/S/L-Felder sind nicht automatisch visuell unabhängig. Der geprüfte
Desktop-Kornfilter erzwingt Schwarzweiß.

Der anschließende [Farbkorn-Prototyp](GRAIN-COLOR.md) geht über diesen
Desktopfilter hinaus: E120-Instruktionen erzeugen geänderte feste Chromaausgabe
und Source-0-Farbgains; unter einer ausdrücklich modellierten Parameterübersetzung
bestätigt originale Desktop-Mischerarithmetik den Farberhalt. Das ist weiterhin
kein physischer Kameratest, keine vollständige Aufnahme oder Profilintegration.

| Bereich | Aktueller Beleg | Noch offen für eigene Profile |
| --- | --- | --- |
| HSL-Farbsektoren | Alle 36 rohen H/S/L-Felder einzeln geprüft; 27 gemeinsam in Records 2…10, samt Registerkopien und Moduswechseln | Visuelle Sektoren/Skalierung; Records 0/1 wirken in fremde LUT-Transfers, Record 11 hat leere Geometrie; unabhängige neue Tabellen und Profilzuordnung |
| Sechsachsige Farbsteuerung | Eigenständiger E120-Builder `0x604b7aff`; unterschiedliche Stock-Vektoren nativ beobachtet | Achsensemantik, vollständiger Wertebereich und profilgebundene neue Vektoren |
| Sättigung | Stock-Parameter wird nativ vom Job in den Request transportiert und in der Konfiguration geprüft | Visuelle Wirkung, Grenzen und Wechselwirkung mit HSL, Schwarzweiß und NR |
| Kontrast | Stock-Parametertransport und Konfigurationsvariation geprüft | Eigene Kurven statt Stock-Stufen, Lichter-/Schatten-/Mitteltongates |
| Tonkurven | Stock-Auswahl und zusätzliche private 256-Werte-Kurven bis zum nativen LUT-Upload geprüft; eigene Schlusskurve im Korn-Prototyp | Tatsächlicher Aufnahmeweg, visuelle Kennlinie, Menü und Speicherung |
| Schärfung | 50 Stock-Reglerszenarien und 100 Registerkopien geprüft; interner Gain-Nullversuch in 15 Fällen wirksam | Profilisolierter Gain, getrenntes Coring/Limits und räumliche Struktur; Pixelwirkung |
| Schwarzweiß | 200 Filter-/Tonungskombinationen mit nichtleerer Testmatrix sowie 24 Wiederverwendungsfälle geprüft | GUI-Wertnamen, kalibrierte Matrix, Pixelwirkung, Kombination mit Körnung und Speicherung |
| Körnung / ART | Quelle/Puffer bis zum Pixelauftrag verfolgt; eigener Preset-Gain, Farberhalt und Schlusskurve in zusammengesetzten nativen Stufen geprüft; skalare Mixer-Gegenprobe | Sichtbare Stärke und Korngröße, wirkliche äußere Reihenfolge, vollständige Bild-/Masken-Lebensdauer, physische Pixelwirkung |
| PEN-F-MONO-Körnung | Exakter Vergleich mit PEN-F-Referenz möglich | E120 enthält keine bytegleichen Referenz-Gains/Maskentabelle; ein direkter Port ist nicht belegt |
| Weißabgleich / Shift | 75 native Shift-Berechnungen für Hauptbild/Thumbnail samt nachfolgendem Packen geprüft | AWB-/Preset-Ausgangsgains, weitere ART/Live-Guide-Pfade, Kanal-/Pixelwirkung und profilgebundene Speicherung |
| Rauschfilter / Langzeit-NR | `chNf` mit 48 nativen Transport-/Verbraucherfällen geprüft; Wert 1 verändert die frühe Konfiguration | Weitere Verbraucher, GUI-Zuordnung, Pixelwirkung und Interaktion mit Körnung; Langzeit-NR bleibt separat |
| Lichter/Schatten/Dynamik | Stock-Tonwertfunktionen; Teilpfade durch Konfiguration sichtbar | Exakte E120-Kurvenparameter; keine nachgewiesene Fuji-DR-Entsprechung |
| Farbraum / kreative Abschattung | `ucRGBColorSpace` als bisheriger Variant-Byte +1063 identifiziert; Abschattung nicht erschlossen | GUI-Wertzuordnung, Speicherbindung sowie Abschattungsjobs und Grenzen |
| Color Chrome / FX Blue | Keine direkte E120-Entsprechung nachgewiesen | Eigenes Verfahren oder begründete Annäherung erforderlich |
| Drei zusätzliche Profile | Sechs vollständige Setter-Rückläufe für bestehende Modi und 114 Parameter-Rücklesungen unter engem Semaphormodell; Registry-/Bank-/Save-/Reload-Verträge erschlossen | Native Nebenläufigkeit, weitere Modi/Callbacks, neue IDs/Kapazität, physische Speicherung, Menü, Migration, Aufnahmesnapshots und Reset offen |

## Körnung: drei Dinge auseinanderhalten

Das [E-M10-II-Handbuch](https://download.omsystem.com/pages/inst/em10m2/manual_em10m2_ENU.pdf)
führt Monotone und den ART-Filter „Grainy Film“ getrennt auf (Seiten 28, 68–70).
Das klassifiziert noch nicht die von Jakob-zett beobachteten Bilder: sichtbare
Schwarzweißtextur kann zusätzlich von ISO, Rauschfilter und Schärfung abhängen.

Die native Diagnose-Tabelle ordnet ART-Wert 104 der Bezeichnung
`ROUGH_MONOCHROME` zu. Im geprüften E120-Combiner-Selector `0x604bd9e9`
wählen die Schlüssel `0x01010068` / `0x01020068` bei Stufe `0x0100`
Combiner 1. Normaler Modus 5 und andere geprüfte Stufen wählen diesen
Combiner nicht. Das ist eine eng begrenzte Routing-Aussage, kein Beweis,
dass Monotone unter allen Bedingungen keinerlei Textur erzeugt.

Builder `0x604acc37` erzeugt einen 164-Byte-Block. Der native Dispatcher
schreibt dessen Werte über `0x604796e0` in die modellierten Bänke
`0x9e000800` / `0x9e004800`. Die Kopie lässt sich vollständig prüfen.
Einzelne Wörter dieses Blocks werden **noch nicht als Kornstärke oder
Korngröße benannt**; dafür fehlt die nachgewiesene Semantik des vollständigen
Bildjobs und der Pixelwirkung.

Auch die native [Job-Auswahl](evidence/grain-job-selection.json) unterscheidet
die Pfade: Im geprüften Standardszenario erzeugen normaler Farbmodus und
Monotone jeweils einen Job, ART-Grainy-Film I/II dagegen drei. Die Körnung ist
damit nicht als isolierter Schalter über einem ansonsten identischen Bildpfad
qualifiziert. Die Job-Liste wurde erzeugt, die Bildjobs wurden noch nicht ausgeführt.

Die Request-Fixtures halten die E120-Längen ein: 1.116 Bytes für Kind 0,
624 Bytes für den untersuchten Kind-3-Pfad. Das vermeidet die stillschweigende
Übernahme der längeren PEN-F-Strukturen.

Die ergänzende [Quellenprobe vom 29.10.2026](GRAIN-SOURCE.md) identifiziert
Ressource `0x8001/0`: 1536×1536 Bytes mit Werten 0…63. Native Verzeichnis-
und Größenabfragen verbinden sie mit Komponente `0x106`; drei Builder-Läufe
laden diese Quelle und erzeugen den ersten Vorbereitungsauftrag `0xf002`.
Sie stoppen vor der Pixelverarbeitung. Sechs Geometriefälle und zwölf isolierte
Callback-Fälle prüfen die Ausdehnung bzw. den Descriptortransport. Damit ist
die Quelle erschlossen, aber kein frei nutzbarer Größen-/Stärkeregler bewiesen.

Die anschließende Registerprobe erreicht unter einem ausdrücklich nullgefüllten
Pool die Grenze vor der Jobregistrierung. Drei Geometriefälle übertragen
Zeiger und Ausschnittgrößen in ausschließlich beschreibbare Registerpuffer.
Sechs Gegenproben belegen, dass beliebiger vorheriger Poolinhalt trotz erfolgreicher
Vorbereitung zu ungültigen Tabellenlesevorgängen führt. Native Initialisierung,
Lebensdauer und Pixelwirkung bleiben deshalb erforderliche Nachweise.

18 [Mischer-Gegenversuche](GRAIN-CONSTANT.md) verwerfen die globale Konstante
1024 als isolierten Kornregler: Sie speist drei Wörter im Grainy-Film-Block
und verändert auch andere aktive Mischerpfade. Die native Kopie in beide
Registerbänke ist geprüft; eine Kornstärke-Einheit oder „0 = aus“ ist nicht belegt.

Der separate PEN-F-Creative-MONO-Pfad verwendet u.a. Gains 110/300/600 und eine
spezifische 256-Werte-Maske. Für diese Referenzen wurden im E120-Main keine
exakten Treffer gefunden. Das schließt andere E120-Algorithmen nicht aus,
verhindert aber die Behauptung, die PEN-F-Regler seien bereits übernommen.

## Native Standardparameter

[Schwarzweiß-/Tonwertprobe](MONO-TONE.md) und [WB-Transport](WB-TRANSPORT.md)
erweitern den Verbraucherstand. Filter und Tonung ändern getrennte Bytes,
während der WB-Packer bereits berechnete Gain-Vektoren liest. Die ergänzende
WB-Shift-Probe erschließt deren normale Vorberechnung. AWB-Schätzung und
die tatsächliche Pixelwirkung der Shiftfelder bleiben ungeprüft.

Die ergänzende [Rauschfilterprobe](NOISE-FILTER.md) verfolgt `chNf` bis zu
konkreten Tabellen-/Konfigurationsentscheidungen. Die frühere reine
Transportzuordnung ist damit erweitert, aber noch kein frei kalibrierter
Rauschminderungsregler für zusätzliche Profile.

Die Erschließungsprobe prüft die originalen Parameter Sharpness, Contrast und
Saturation in den internen Modi 1…5, mit Stock-Stufen −2…+2 und zwei
Sensitivitäts-Szenarien. Sie erzeugt die Requests mit dem nativen E120-Packer,
prüft die übertragenen Bytes und führt die höhere Konfiguration aus.

Ein geänderter Konfigurationswert oder Tabellenzeiger belegt die Transport-
und Auswahlmechanik. Er ersetzt keinen Bildvergleich. Plateaus oder im
Schwarzweißpfad ignorierte Farbeinstellungen sind deshalb kein automatischer
Fehler der Probe. UI-Setter, Speicherung und vollständige Bild-Lebenszyklen
werden hier nicht ausgeführt.

Die 150 Konfigurationsfälle liefern für Kontrast und Sättigung jeweils
unterschiedliche Ausgaben. Beim Schärfen ist die Verarbeitungsstufe entscheidend:
Formatklasse `0x0200` überspringt den YC-Schärfungspfad. Die ergänzende
[Schärfungsprobe](evidence/sharpening-controls.json) prüft deshalb die frühere
Klasse `0x0100`: 50 Fälle variieren den Regler; 100 native Registerkopien
übertragen die resultierenden Werte. Drei Gegenproben bestätigen die
ausgeschaltete spätere Stufe. Das ist keine universelle Aussage über vollständige
RAW-/JPEG-/Preview-Abläufe.

Ein weiterer [reiner RAM-Versuch](evidence/sharpening-gain.json) setzt die elf
Werte der identifizierten Gain-Tabelle auf null. In 15 Szenarien ändert sich
genau der ausgewählte Schärfungs-Gain, während Coring, Limits und die übrige
Konfiguration gleich bleiben. Damit ist ein interner Eingriff jenseits des
Stock-Sliders gezeigt. Die Tabelle ist geteilt, nicht bereits profilisoliert;
„sämtliche Schärfung aus“ wird daraus nicht abgeleitet. Keine veränderte
Firmwaredatei wird gespeichert.

## Benannte Felder statt geratenen IDs

Die [Parameterzuordnung](evidence/named-parameters.json) verbindet acht
originale Diagnosebezeichnungen mit den tatsächlichen Lese-/Kopierinstruktionen
und dem nativen Request-Packer:

| Native Bezeichnung | Parameteroffset | Requestoffset |
| --- | ---: | ---: |
| `chSharp` | 5670 | 1058 |
| `chContrast` | 5671 | 1059 |
| `chTone` | 5672 | 1060 |
| `chSaturation` | 5673 | 1061 |
| `chNf` | 5674 | 1062 |
| `ucRGBColorSpace` | 5675 | 1063 |
| `ucMonoFilter` | 5676 | 1065 |
| `ucMonoColor` | 5677 | 1066 |

Damit ist insbesondere der bisher nur als „Variante 1063“ bezeichnete Wert
als Farbraumfeld identifiziert. Die GUI-Zuordnung seiner numerischen Werte
und die vollständigen Wertebereiche aller Felder bleiben gesondert zu prüfen.
Transportmarker sind keine Rezeptwerte und kein Nachweis für NR- oder Filter-Pixelwirkung.

## Reproduktion und nächste Beweise

Die [Modus-/Schemaanalyse](SETTINGS-SCHEMA.md) zeigt, dass unbekannte
Auswahlwerte still auf bestehende Einträge fallen können. Zusätzliche Profile
dürfen daher erst nach Prüfung der gesamten Auswahl-/Speicherkette als solche
bezeichnet werden. Es wurde noch kein neuer Profilplatz eingerichtet.

[Native Befunde](evidence/control-surface/report.json),
[Zielumfang und Abnahmekriterien](PROFILE-REQUIREMENTS.md).

```sh
python3 -m e120_lab.control_surface \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --reference firmware_files/penf-catalog/OLY_E_122_3101_0000_0000.BIN \
  --out generated/control-surface-new
```

Der Vorbereitungsauftrag `0xf002` ist inzwischen mit nativen Quell-/Zielpuffern
bis zur Pixelverarbeitungsgrenze verfolgt. Priorität hat jetzt die für den
Ziellook entscheidende Wirkung: [Farbzuordnung und Grenzen der H/S/L-Records](COLOR-AXES.md)
sowie Stärke-/Neutralpunkt-Semantik der Körnung. Die
[Trennung von Kornmischer und Tonkurve](GRAIN-TONE-INDEPENDENCE.md) ist auf
Konfigurationsebene belegt. Ein passendes Softwaregegenstück oder spätere
reale Bildmessungen müssen die Pixelwirkung zeigen. Keine der Proben erstellt
bereits ein kalibriertes Rezept oder eine neue Firmwaredatei.

Die [Modus-Rücklaufprobe](EDIT-ROUNDTRIP.md) prüft bestehende öffentliche Modi
1 → 3 → 1 bei beiden Query-Bit-Szenarien. Der Original-Setter und sein
Parameter-Refresh kehren zurück; ausschließlich geprüfte Semaphor-100-Paare
werden als konfliktfrei modelliert. Das ist noch keine Registrierung neuer
Profile und kein nativ reproduzierter Kamerastart.

Die [Parameterquellen-Probe](MODE-PARAMETERS.md) ergänzt die Rückläufe um
verschiedene gespeicherte Werte, aktive und inaktive Quell-Edits sowie
Wiederherstellung beim Moduswechsel. Sie belegt für bestehende Modi getrennte
Quellen; direkte Änderungen gemeinsamer Ausgabewerte werden beim nächsten
Wechsel aus diesen Quellen ersetzt. Zusätzliche Profilplätze entstehen dadurch
nicht.

Die [Settings-zu-Request-Probe](SETTINGS-REQUEST.md) verbindet bestehende
Modusquellen mit Schärfe (Property 7), Kontrast (8) und Sättigung (59) bis zu
den nativen Request-Bytes 1058, 1059 und 1061. Die Verbindung nutzt geprüfte
Producer-/Consumer-Ausschnitte mit expliziten Objekt-/Stack-Fixtures; ein
vollständiger Aufnahme-Snapshot und andere Überschreibpfade bleiben offen.

Die [Tonwert-/NR-/Mono-Anbindung](SETTINGS-TONE-MONO.md) verbindet weitere
öffentliche Edits mit Current-Records, Metadaten und Request-Feldern. Zwei
Consumer-Wege behandeln das Tonwertflag und Mono-Parameter unterschiedlich;
die Befunde gelten deshalb pfadbezogen. Die vollständige Pfadauswahl ist
noch nicht qualifiziert.

Die [WB-Settings-Anbindung](SETTINGS-WB.md) prüft 13 native Quellenzuordnungen
und verbindet ausgewählte gespeicherte Shiftpaare mit Hauptbild-/Thumbnail-
Gains im Request. Die Liste −7 bis +7 ist in der Firmware belegt. Die getesteten
Bildmoduswechsel wählen kein eigenes WB-Paar; zusätzliche Rezeptprofile
brauchen dafür eine explizite Zuordnung. Ausgangsgains bleiben synthetisch.

Die [Kontext-1-Probe](STAGED-SETTINGS.md) führt die nativen Arbeitskopien
vollständig aus und prüft alte gegenüber nachträglich geänderten Modus-/WB-
Werten samt 19-Werte-Vektoren. Die Kopiergrenzen, ein ausgelassener Bereich
und die Gegenrichtung der LIVE-Wiederherstellung sind belegt. Der umschließende
Übergang, Atomizität und der tatsächliche Aufnahmezeitpunkt bleiben offen.

Der [Grainy-Film-Variantenvergleich](GRAIN-VARIANTS.md) belegt unterschiedliche
Tonkurven in Stufe `0x0101`, während der geprüfte Kornmischer in Stufe `0x0100`
gleich bleibt. I/II ist daher kein nachgewiesener isolierter Kornstärke-/
Größenregler; tatsächliche Pixelmischung und Skalierung bleiben offen.

Die [Korn-Cache-Probe](GRAIN-CACHE.md) verbindet native Schlüsselbildung
und Geometrie mit Wiederverwendung, neuer Vorbereitung und Referenzgrenzen.
Sie belegt auch einen veralteten Cache-Treffer bei absichtlich inkonsistentem
abgeleitetem Schlüssel. Unabhängige Stärke-/Größensemantik und Pixelwirkung
bleiben offen; Cache-Einträge sind keine zusätzlichen Profilplätze.

Eine [34-Byte-Emulator-Injektion](GRAIN-ISOLATED.md) begrenzt die Variation
der Mischerwörter 68/112/152 auf Selektor 1. Andere geprüfte Pfade und
wiederverwendete Puffer bleiben korrekt; der verlegte Hilfsaufruf verändert
den MDR-Rücksprungwert wie dokumentiert. Kameracodeplatz, Profilbindung und
Kornstärke-/Pixelbedeutung sind damit nicht qualifiziert.

Die [18-Byte-Weiterentwicklung](GRAIN-DETOUR.md) belässt den ursprünglichen
Hilfsaufruf und erreicht in den geprüften Fällen vollständige Registergleichheit
einschließlich MDR. Builder und Writer sind zusätzlich ohne Register-Reset
zwischen den Aufrufen zusammengesetzt geprüft. Kameraplatzierung, Kornstärke-
Semantik und Profilintegration bleiben offen.

Die [Platzierungsprobe](GRAIN-PLACEMENT.md) untersucht einen 52-Byte-
Endbereich hinter der begrenzten Abschnitt-3-Initialisierungsliste. Der
18-Byte-Code funktioniert dort nach modelliertem Transfer der nativ
angeforderten Dateibytes. Andere indirekte Nutzer und physische Lade-/
Cacheeigenschaften bleiben unqualifiziert; es gibt keine Ladefreigabe.

Die [Abschnitt-3-Initialisierer](SECTION3-INITIALIZERS.md) laufen mit dem
platzierten Code vollständig und ohne modellierte Service-Ergebnisse durch.
Descriptor-Daten und Rücksprungregister entsprechen Stock. Verbleibende
Anfangsmuster, andere Laufzeitverbraucher und Hardwareeigenschaften verhindern
weiterhin eine allgemeine Speicher- oder Ladefreigabe.

Der [native Allokations-Client](GRAIN-ALLOCATION-CLIENT.md) reicht die
Quelltextur-Größe unverändert bis zum tatsächlichen Speicher-Backend durch.
Registrierung und fehlende/inaktive Callback-Metadaten sind geprüft. Die
Reservierung selbst stoppt noch vor der Exklusion und ist nicht als erfolgreich
modelliert.

Die [erste native Korn-Quellreservierung](GRAIN-NATIVE-RESERVATION.md)
liefert unter enger Exklusionsannahme ihren Zeiger selbst. Nur nativ gewählte
Headerbereiche werden bereitgestellt; Pixel bleiben ungemappt. Zielreservierung,
Freigabe, Wiederverwendung und echte Nebenläufigkeit sind noch offen.

Die [Quellpuffer-Lebensdauer](GRAIN-RESERVATION-LIFETIME.md) ist für zwei
serielle Clients geprüft: Freigabe erhält den anderen Descriptor, freie
Bereiche werden zusammengeführt und wiederverwendet. Ein fehlender Callback
leert zwar den Descriptor, gibt aber keine Blöcke zurück. Vollständige
Bildjobs, Zieltextur und echte Nebenläufigkeit bleiben offen.
