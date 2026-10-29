# E120: Modusauswahl und Grenzen der Profilerweiterung

Die [Current-Record-Fortsetzung](CURRENT-SETTINGS.md) führt inzwischen die
skalaren Getter/Setter und Compound-Scratch-Verwaltung nativ auf aus Stockdaten
initialisierten Testrecords aus. Die frühere Probe unten modelliert die zwei
skalaren Werte noch ausdrücklich und bleibt als getrennte Stufe erhalten.

[Probe](settings_schema.py), [native Ergebnisse](evidence/settings-schema.json).
Keine Kamera, Änderung gespeicherter Einstellungen oder Firmwareausgabe.

## Native Registry

Der originale Initialisierer `0x602a55bb` baut 128 Hashketten aus 753
Deskriptoren bei `0x6038ff24`. Alle Verknüpfungen werden geprüft. Es gibt
725 unterschiedliche Schlüssel, darunter 15 Schlüssel mit mehreren
Deskriptoren. Die geprüften einfachen Lookups wählen jeweils den ersten
passenden Eintrag. Weitere Auswahlregeln sind damit nicht vollständig erfasst.

Die Basis-Setting-Tabelle bei `0x603aa9e0` umfasst 1.028 IDs (0…1027).
Eine fehlende Typbeschreibung bedeutet nicht, dass eine ID unbenutzt wäre:
mehrere dieser IDs besitzen einen Record-Eintrag und benötigen keine solche
Konvertierung. Weder fehlende Deskriptoren noch nullgefüllte Felder werden als
freier Profilspeicher ausgewiesen.

## Zusammengesetzte Modusauswahl

Property 111 hat 23 öffentliche Auswahlwerte und 23 interne 64-Byte-Zeilen.
Alle 23 Umwandlungen werden nativ in beide Richtungen geprüft. Die Rohzeilen
sind keine frei verwendbaren Profile. Die separate Mitgliederliste bei
`0x6033a434` nennt genau die Einstellungen **111 und 897**, gefolgt vom
Terminator 2000. Der originale Getter `0x6029c442` liest diese beiden Werte
und setzt die übrigen 14 Wörter seiner Ausgabe auf null.

Die Probe führt diesen Getter mit ausdrücklich vorgegebenen skalaren
Einstellungswerten und einem Scratchbuffer aus; ein echter Settings-Store
wird dabei nicht ersetzt oder als gelesen behauptet.

| Skalare Testwerte (111, 897) | Zurückgerechneter öffentlicher Wert | Stock-Zeile vorhanden |
| --- | ---: | --- |
| 2, 0 | 1 | ja |
| 5, 1 | 3 | ja |
| 5, 0 | 27 | nein |

Die dritte Zeile zeigt einen nichtkanonischen Zustand, keinen zusätzlichen
Modus. Umgekehrt werden unbekannte öffentliche Werte wie 28 und die PEN-F-
Werte 54/55/56 still zur ersten Stock-Zeile (öffentlicher Wert 7) umgewandelt.
Diese beiden Fehlerfälle sind asymmetrisch. Ein zurückgegebener Wert allein
ist deshalb kein Nachweis einer korrekten Auswahl.

GUI-Bezeichnungen und Sichtbarkeit der einzelnen numerischen Werte werden
nicht aus dieser Typkonvertierung abgeleitet. Callback-Registry,
Abhängigkeitsregeln und die Weitergabe in einen Aufnahmeauftrag fehlen hier.

## Speicherbank-Grenze

Die anschließende [Bankprobe](SETTINGS-BANKS.md) erweitert diesen Stand um
native Record-Deklarationen sowie vollständige RAM-Kopien. Dauerhafte
Speicherung und die GUI-Bedeutung der Banken bleiben getrennte Nachweise.

E120-Code verwendet 1.028 Wörter je Teil und 2.056 Wörter je Bank; PEN-F nutzt
andere Zahlen. Drei native Anforderungsproben (Bankindex-Fixtures 0/1/2)
erreichen den skalaren Leser mit Record `0x85d4` und Startindizes 0/2056/4112.
Der Leser wird nicht ausgeführt. Bankanzahl, gespeicherte Inhalte, Lebensdauer,
Speicherlayoutänderung und dauerhafter Schreibweg sind dadurch nicht qualifiziert.

## Konsequenz für die drei zusätzlichen Profile

Eine Erweiterung muss öffentliche Auswahl, zusammengesetzte Daten,
Callbacks/Abhängigkeiten, getrennte Profildaten und Aufnahme-Snapshots gemeinsam
abbilden. Auch Reset, Save/Recall und Migration vorhandener Daten sind offen.
Die PEN-F-COLOR-IDs 910/912/931… und deren Verfügbarkeits-IDs lassen sich nicht
als kompatible E120-Profilschnittstelle übernehmen. Noch wurden keine neuen IDs,
Menüeinträge, Speicherbereiche oder Rezepte angelegt.

```sh
python3 -m e120_lab.settings_schema \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/settings-schema-new.json
```
