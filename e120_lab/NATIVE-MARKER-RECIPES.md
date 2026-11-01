# E120: vier Parametergruppen aus derselben Aufnahme-Kennung

Stand: 1. November 2026. Kein Kamerazugriff, kein Firmwareexport, kein fertiges
Filmrezept. [Verbundene native Probe](native_marker_recipe_probe.py),
[Ergebnis](evidence/native-marker-recipes.json).

Zwei feste Testdefinitionen erreichen über den kleinen Markerpfad gemeinsam
die nativen HSL-, Ton-, Weißabgleichs- und Korn-Verbraucher. Die Definitionen
bleiben nach einmaliger Initialisierung unverändert. Der Bildauftrag benötigt
keinen SourceOwner und keine eigene Heapkopie der Rezeptwerte.

## Frühe Kornentscheidung

Der [separate Routentest](evidence/native-marker-route.json) greift am originalen
Header-Konverter `0x604f777c` ein. Der Originalkonverter läuft vollständig zuerst.
Nur sein gewöhnlicher Schlüssel 3 wird bei gültiger erfasster Kennung A/B und
Korn-Gain 1…1024 in `0x01010068` überführt. Maßgeblich ist die Kennung der
Aufnahme, nicht die später global veröffentlichte Auswahl.

Der originale Konstruktor erzeugt dadurch selbst die Auftragsliste
`0x60488920`, `0x6048c10a`, `0x6048c483` und erwirbt seine native Texturreferenz.
Prepare und Destroy laufen ebenfalls original; die Referenz kehrt am Ende
auf den vorgegebenen Wert des anderen Clients zurück. Neutral, Gain 0,
ungültiger Gain 1025 und ein anderer vorhandener Bildmodus behalten ihren
originalen Schlüssel. Metadaten und Rückgaberegister des Konverters bleiben
identisch; geändert werden höchstens seine vier Ausgabe-Headerbytes.

Der erste Routentest scheiterte an einem Testeingang: frisch allokierte,
**noch nicht erfasste** Metadaten enthielten Poison statt eines normalen
Bildmodus. Die korrigierte Neutralprobe erfasst den Modus über den originalen
Producer-Ausschnitt. Kein erfolgreicher Konverterausgang wurde vorgegeben.

## Gemeinsame Verbraucher

[Neue Adapter](asm/native_marker_consumers.s) verbinden den Marker mit den
bereits vorhandenen [Korn-Konfigurationsadaptern](asm/job_owned_grain.s).
Letztere werden gegen den neuen Descriptor-Getter gelinkt; die frühere
Snapshot-/SourceOwner-Verwaltung wird nicht mitgeladen.

| Bereich | Testdefinition A | Testdefinition B | Nativer Nachweis |
|---|---|---|---|
| HSL | Record 2 S +17, Record 4 L −17 | Vorzeichen vertauscht | Werte im nativen Farbausgabeblock und Koeffiziententransfer |
| Ton | Eigene monotone 256-Werte-Kurve | Andere monotone Kurve | Schlusskurve in derselben LUT-Ausgabebank, frühe Stufen linear |
| WB-Shift | −2 / +3 | +1 / −1 | Original-Prepare berechnet Hauptbild- und Thumbnail-Gains |
| Korn | Roher Gain 256 | Roher Gain 768 | Native Mischerkonfiguration; Source-0-Farbgains 1024/1024/1024 |

Das sind absichtlich unterschiedliche Transportwerte, keine fotografisch
kalibrierten Stärken oder bereits abgestimmte Chrome-/Fuji-Looks.

- Der WB-Adapter setzt die Rezept-Shifts nur für den originalen Prepare-Aufruf
  und stellt danach die ursprünglichen Quell-Shifts wieder her. Wiederholte
  Vorbereitung addiert keine weiteren Verschiebungen. Die aufgelösten Gains
  bleiben als Verarbeitungsergebnis erhalten.
- Der originale Kind-0-Packer läuft zuerst. Danach bekommt sein Request bei
  +960 den festen Descriptor der Aufnahme. Job +13332 bleibt unverändert null;
  die originale Besitzer-Freigabe erhält somit keinen Zeiger auf unsere Daten.
- RGB-/Ton-/HSL-Generationswerte werden einmal durch die drei originalen
  Generatoren vergeben. Es gibt keinen eigenen Zähler. Die komplette
  Definition wird im Test danach schreibgeschützt.
- Die Grain-Adapter prüfen weiterhin originale Request-/Operation-/Job-Links.
  Frühe Verarbeitung und Mischer behalten Farbe und verwenden eine lineare
  Zwischentonkurve; die Schlussstufe verwendet die eigene Tonkurve.

## Wiederverwendung und Originalvergleich

Ein einziger originaler Job samt Companion durchläuft A → A → B → A, jeweils
mit den drei Konfigurationsstufen. Die ältere Aufnahme A wird verarbeitet,
obwohl inzwischen B veröffentlicht wurde. Danach folgt B → B → A unmittelbar
in der Schlussstufe, ohne einen frühen Farbdurchlauf dazwischen und stets in
derselben zuvor mit A beschriebenen Ausgabebank. Die erwarteten LUT-Werte
werden direkt geprüft; ein richtiger Zeiger allein genügt nicht.

Alle 15 privaten Stufenausführungen bestehen. Zusätzlich bestehen zwei gepaarte
neutrale Konfigurationen: einmal mit allen Consumer-Hooks, einmal mit sämtlichen
Consumer-Hooks entfernt. Der normale Request, Farbblock, Mischerblock und die
WB-Gains sind dabei bytegleich. Dies ist eine Neutralprobe im gewöhnlichen
Modus 3, kein Beleg für sämtliche OEM-Modi oder alle Dateiformate.

Der erste verbundene Lauf bestand mit dem unveränderten Standardemulator.
Der endgültige Bericht benutzt den separat gebauten, gehashten
[MULQU-korrigierten Emulator](MULQU-QUALIFICATION.md). Sein Einsatz ist im
Bericht protokolliert; der Standardemulator wurde nicht verändert.

## Umfang und noch offene Gates

Die Module umfassen zusammen 2039 Codebytes: 80 Commit, 57 Allokation,
367 Aufnahme/Job, 163 frühe Auswahl und 1372 Verbraucher inklusive linearer
Zwischentonkurve. Zwei vollständige Definitionen belegen 8368 Laborbytes;
die Aufnahmezuordnung 116 Bytes, die Veröffentlichung vier Bytes und jeder
Job einen 32-Byte-Anhang. Diese Summe ist keine qualifizierte Kameraplatzierung.

**Nicht ausgeführt:** vollständiger Aufnahmetrigger, Mittelteil des Metadaten-
Produzenten, ganzer Parameterkonverter zwischen Konstruktor und Prepare sowie
erfolgreiche aufeinanderfolgende ISP-/JPEG-Bildstufen. Die positiven
Konfigurationsstufen werden an dokumentierten Diagnosegrenzen zusammengesetzt.
Der Texturcache gilt ausdrücklich als von einem anderen Client vorbereitet;
für die Kornstufe wird eine Geometrie-Fixture bereitgestellt, deren Pixelzeiger
ungemappt bleibt. Kalter Texturaufbau und sichtbares Farbkorn sind nicht bewiesen.

Die Tabellen stammen aus nativen Selektoren für die erklärte normale
Space-0-/Format-0x200-Fixture. Breitere Eingangsbedingungen, absolute WB-Wahl,
kalibrierte Korngröße, zusätzliche Profilregler und reale Look-Abstimmung bleiben
offen. Kennung 3 besitzt in dieser Probe noch keine Definition.

Vor einem Kamerakandidaten fehlen außerdem: semantische Freigabe des
Speicherkandidaten 931/Part 1 oder eine belegte Alternative, vollständiger
Myset-/Speicher-/Reload-Vertrag, automatische Startinitialisierung,
physische Code-/Datenplatzierung und Cache-/Inter-CPU-Verhalten sowie Version
und Recovery-Voraussetzungen der konkreten Kamera.

Die nächsten begrenzten Entscheidungen betreffen diese Integrationslücken.
Keine weitere private Bank-/History-Verwaltung und kein allgemeiner
RTOS-Nachbau sind durch den jetzigen Verbraucherstand gerechtfertigt.

```sh
PYTHONPATH=. python3 -m e120_lab.native_marker_recipe_probe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-native-marker-recipes \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json
```

Der Routentest lässt sich separat über `python3 -m e120_lab.native_marker_route`
mit denselben `--stock`-/`--out`-Argumenten reproduzieren. Der alleinige Aufruf
von `native_marker_consumers` ist dagegen ausdrücklich nur ein Build, kein
nativer Ausführungsnachweis.
