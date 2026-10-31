# E120: Körnung im gehaltenen Presetstand

Stand: 31.10.2026. [Maschinencode](asm/preset_grain_bind.s),
[Integration und native Tests](preset_grain_bind.py),
[Prüfbericht](evidence/preset-grain-bind.json).

**Nachfolgende Integrationsprüfung:** Der [echte äußere Klassifikator](CAPTURE-ORDER.md)
umgeht den hier getesteten inneren Routing-Hook bei normalen Bildmodi.
Die Baustein-/Mischerbelege unten bleiben gültig; die vorausgesetzte Reihenfolge
war aber keine belegte Aufnahmekette. Der korrigierte frühere Einstieg benötigt
weiterhin eine tatsächlich vorab gehaltene Presetbindung.

## Ergebnis und Grenze

Der Emulator-Prototyp verbindet jetzt den gehaltenen Farb-/Tonwert-/WB-Block
mit **Körnung aus bzw. einem eigenen rohen Kornmischer-Gain**. Bei eingeschalteter
Körnung wählt Originalcode die drei Grainy-Film-Verarbeitungseinträge. Die
Teilaufträge lesen die Körnungseinstellung über ihre native Besitzerverbindung
zum jeweiligen Bild, nicht aus einer globalen aktuellen Presetwahl.

Die Mischerparameter erhalten beide Farbkomponenten. Die früheren Stufen
verwenden eine definierte lineare Tonwerttabelle; erst die Schlussstufe wählt
die eigene Presetkurve. Dadurch wird unsere Presetkurve nicht in mehreren
untersuchten Stufen erneut ausgewählt. Eine separate numerische Gegenprobe mit
originaler Olympus-Mischerarithmetik bestätigt die Korngewichtung und den
Farberhalt für 240 skalare Eingaben.

**Das ist noch kein durchgerechnetes Kamera-JPEG und keine installierbare
Firmware.** Der vollständige Aufnahmeweg, reale Zwischenbilder, Texturskalierung,
Korngröße und optische Abstimmung sind weiterhin offen. Die Reihenfolge
„Preset erwerben → WB berechnen → Jobliste wählen“ wird im Test ausdrücklich
zusammengesetzt. Ob alle relevanten echten äußeren Caller genau diese Reihenfolge
und Besitzdauer herstellen, muss als nächster Integrationsschritt geprüft werden.

## Änderungen am Firmwareablauf

Die vorhandene [450-Byte-WB-Erweiterung](PRESET-BIND.md) bleibt unverändert.
Zusätzlich werden drei originale Funktionseinstiege im RAM-Abbild umgeleitet:

| Einstieg | Aufgabe der Erweiterung |
| --- | --- |
| `0x604892ee` | Bei gültigem, gehaltenem Preset und Gain >0 den gewöhnlichen internen Modus 3 auf den Grainy-Film-I-Verarbeitungsweg umstellen, dann die originale Jobliste erzeugen |
| `0x604acc37` | Nach originaler Mischer-Konfiguration Farbkomponenten erhalten und ausschließlich den Rauschtextur-Gain aus dem gebundenen Preset setzen |
| `0x604b500e` | Nach originaler Farbkonfiguration den erzwungenen Schwarzweiß-Wert ausschalten und die Tonkurve passend zur frühen/Misch-/Schlussstufe wählen |

Die verschobenen Originalinstruktionen werden in Trampolinen ausgeführt. Der
zusätzliche Block hat **1254 Bytes einschließlich einer 512-Byte-Tonwerttabelle**;
er liegt nur im expliziten Emulatorbereich. Die Aufruf-/Registerverträge werden
in den Tests kontrolliert. Es gibt keine qualifizierte Kameraplatzierung und
keinen Firmware-Export. Originaldateien bleiben unverändert.

Der zuvor untersuchte globale Austausch beider Grainy-Film-Selektoren wird
hier **nicht** verwendet. Die neuen Änderungen greifen nur für erkannte eigene
Presetblöcke und geprüfte Bildstufen. Bestehende normale, monochrome und
Grainy-Film-Modi bleiben in den Gegenproben unverändert.

## Eigener Körnungsteil des Presets

Unmittelbar hinter dem privaten WB-Header stehen bei Block +44 zwölf eigene
Bytes: Kennung `E1GR`, Version 1, Länge 12, ein unsigned Gain 0…1024 und eine
reservierte Null. Diese Struktur gehört dem Laborcompiler; sie ist kein Fund
freier Stock-Metadaten oder dauerhafter Benutzerprofilplätze.

- **0:** Ein frisch gebundener gewöhnlicher Job bleibt im normalen Ein-Job-Weg.
- **>0:** Der Original-Selektor erzeugt die drei Einträge
  `0x60488920`, `0x6048c10a` mit Callback `0x6048c091` und `0x6048c483`.
- Im aktiven Kornmischer bleiben Source-0-Y/Cb/Cr-Gains bei 1024/1024/1024;
  Source-1-Y erhält den Presetwert, Source-1-Cb/Cr bleiben null.
- Die anderen Mischerparameter bleiben unverändert. Die Skala ist ein roher
  Multiplikator, noch kein fotografisch abgestimmtes „Schwach/Stark“.

Die Zusatzdaten werden nur aus einem der drei nativen Arbeitsblöcke gelesen,
auf den das Bild bereits eine Referenz hält. Diese Arbeitsblöcke sind weiterhin
keine drei gespeicherten Benutzerpresets.

## Teilaufträge bleiben beim richtigen Preset

Die Lookup-Routine prüft die Verbindung:

`Request → Operation-Record → Bildjob → gehaltener Presetblock`.

Sie kontrolliert den nativen Callback, die passende Rückverbindung vom Record
zum Request, die Lage in einem der 16 Operation-Records des Jobs, einen
gehaltenen Besitzer und beide privaten Header. Alle 16 zulässigen Operation-
Record-Positionen werden mit dem originalen Allokator/Linker getestet.

Geprüft sind Kind 0 mit Formaten `0x0100/0x0200` sowie Kind 3 mit
`0x0302/0x0400` an den zugelassenen Stufen. Die maskenbezogenen Formate
`0x0304/0x03a4` und die Texturvorbereitung `0xf002` werden nicht farbig geöffnet.
Ein ausdrücklicher alter Tonkurven-Override bleibt ebenfalls unangetastet.

Die Stage-Wörter werden durch die originalen Callbacks gesetzt. Die dafür
benötigten Zwischenbild-/Texturbeschreibungen sind explizite Testdaten; ihre
Pixeladressen bleiben ungemappt. Kein Bildauftrag wird künstlich als erfolgreich
abgeschlossen. Die früheren Textur-/Speicherproben sind noch nicht zu einem
vollständigen echten Capture zusammengesetzt.

## Tonwerte nicht doppelt auswählen

In der frühen Bild- und in der Mischstufe wird eine explizite lineare Tabelle
mit 256 Werten zwischen 0 und 1023 verwendet. Die Schlussstufe erhält die
256-Werte-Kurve des gehaltenen Presets. Dass eine numerisch lineare Tabelle auf
der physischen Kamera in allen Eingangsräumen optisch neutral ist, ist damit
nicht bewiesen. Auch andere vorgelagerte Tonwertfunktionen sind nicht entfernt.

Acht native Übertragungen in beide modellierten LUT-Bänke prüfen alle 256 Werte
exakt. Diese Prüfungen verwenden bewusst kalte Caches/Update-Flags und die
bereits separat geprüften Modelle der zwei Ressourcen-Sperraufrufe. Die echte
Cache-Aktualisierung bei Aufnahmen bleibt offen.

## Prüfungsergebnisse

- Vier verbundene Stufenfälle: zwei frühe Formate, Kornmischung, Schlussstufe.
- Sieben Kornwerte: 0, 1, 255, 256, 512, 1023 und 1024. Null erhält den normalen
  Jobweg; die übrigen wählen den Grainy-Film-Weg und übertragen den erwarteten Gain.
- 16 Operation-Record-Positionen lösen jeweils den richtigen Presetblock auf.
- Zwei native Mischer-Registerkopien und acht Tonwert-LUT-Kopien sind exakt;
  jeweils die andere Bank bleibt unverändert.
- Die Reihenfolge der zwei Konfigurations-Builder beeinflusst das Endergebnis
  in den vier untersuchten Fällen nicht.
- Ein ausstehender Wechsel von Gain 512 auf 256 wartet auf die Freigabe.
  Das alte Bild behält Gain und Schlusskurve; erst der neue Job bekommt 256.
- 14 Gegenproben decken ungültige Header, zu große Gains, fehlende Referenzen,
  fehlerhafte Besitzerlinks, ausdrückliche Ton-Overrides und geschützte
  Texturformate ab. Ihre gesamte Konfiguration entspricht der Ausgangsversion.
- Neun Konfigurations-Gegenproben für unmarkierte normale/monochrome und beide
  Grainy-Film-Varianten bleiben unverändert; ihre Joblisten ebenfalls.

## Mischerrechnung, ohne App-Bedienung oder Fotobearbeitung

[Skalarer Prüfer](preset_grain_pixels.py),
[Ergebnisse](evidence/preset-grain-pixels.json).

Die von der E120 erzeugten Mischerblöcke werden mit der bereits dokumentierten
8-zu-16-Bit-Parameterübersetzung an die gepinnten originalen Olympus-Desktop-
Mischerfunktionen übergeben. Für sechs nichtnull Gains und insgesamt 240
skalare Kombinationen gilt exakt:

`Y_out = min(65535, Y_in + floor(Textur × Gain / 1024))`.

Die beiden Farbkomponenten bleiben gleich. Die Prüfung startet weder die
OM-Workspace-Oberfläche noch verändert sie ein Foto. Sie prüft nur den
Mischermechanismus; sie behauptet keine Gleichheit mit der physischen ISP-
Rechnung, keine fertige Körnung auf einem Foto und keine Fuji-Kornkalibrierung.

## Nächster notwendiger Schritt

Vor weiteren Look-Reglern muss jetzt der **wirkliche äußere Aufnahmeablauf**
bis zu diesen Schritten verfolgt werden: Wann wird der Presetblock erworben,
wann wird die Jobliste gewählt, wie werden Zwischenbilder/Masken erzeugt und
wann endet die Besitzdauer? Ein erst nach der Jobauswahl erworbener Block würde
für die hier vorgeschlagene frühe Umleitung zu spät kommen. Dieser Punkt darf
nicht durch die erfolgreiche Testreihenfolge als erledigt gelten.

Erst mit diesem Nachweis folgen sichere Platzierung, zusätzliche Menüauswahl
und dauerhafte Speicherung. Kamera-Firmwarestand, physische Erprobung und
Wiederherstellung sind weiterhin nicht qualifiziert. Es wurde keine Kamera
angesprochen oder aktualisiert.

## Reproduktion

```sh
python3 -m e120_lab.preset_grain_bind \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --build-dir generated/grain-bind-new-build \
  --out generated/grain-bind-new.json
python3 -m e120_lab.preset_grain_pixels \
  --native-report generated/grain-bind-new.json \
  --frameworks '/path/to/OM Workspace.app/Contents/Frameworks' \
  --out generated/grain-pixels-new.json
```

Neue Ausgabepfade sind erforderlich. Der zweite Schritt benötigt die exakt
geprüfte ARM64-Desktopbibliothek. Eigene Quellen, Werkzeuge und Eingaben sind
gehasht; Firmwareabbilder, erzeugte Rohcodeblöcke und Benutzerfotos bleiben lokal.
