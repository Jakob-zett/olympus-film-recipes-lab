# E120: Grainy-Film-Varianten wählen unterschiedliche Schluss-Tonkurven

[Probe](grain_variants.py), [Ergebnisse](evidence/grain-variants.json).

Die beiden untersuchten Grainy-Film-Schlüssel `0x01010068` und `0x01020068`
verwenden im bereits geprüften Mischer bei Stufe `0x0100` denselben
164-Byte-Block. In einer **späteren Kind-3-Stufe `0x0101`** unterscheiden sich
jedoch ihre Tonkurventabellen. Ein Wechsel zwischen I/II ist damit nicht als
unabhängiger Kornstärke-/Korngrößenregler qualifiziert: Mindestens die
Tonwertverarbeitung wird mit verändert.

Das belegt nicht, dass die gesamte ART-Verarbeitung ausschließlich in dieser
Kurve voneinander abweicht. Andere Stufen und Pixelwirkungen bleiben offen.

## Native Stufenzuordnung

Der bereits identifizierte dritte Grainy-Film-Job `0x6048c483` bindet den
Callback `0x6048c4f4`. Dieser schreibt für Request-Kind 3 das Stufenwort
`0x0101`; für das geprüfte Kind 0 bleibt es unverändert.

Die neue Probe führt den gesamten Callback mit einem ausdrücklich leeren
Fortsetzungs-Slot aus und verifiziert, dass nur das Stufenwort geändert wird.
Die vorangegangenen Bildjobs, tatsächliche Completion-Ereignisse und
Speicherallokationen werden damit nicht als ausgeführt behauptet.

## Kurvenauswahl und Gegenkontrolle

Die originale Auswahlfunktion `0x604b9d29` liefert:

| Eingabe | Variante I | Variante II |
|---|---|---|
| Stufe `0x0101`, Request-Halbwort 576 = 0 | `0x605e1f4e` | `0x605e2f4e` |
| Stufe 0 oder `0x0100`, Halbwort 576 = 0 | kein Zeiger | kein Zeiger |
| Halbwort 576 = `0x0101` | `0x605e4d4e` | `0x605e4d4e` |

Die Bedeutung und reale Herkunft des zusätzlichen Halbworts werden nicht
als benannter Kameraregler ausgegeben. Es dient hier als kontrollierte
Eingabe der originalen Auswahlfunktion.

Zwölf Selektorfälle prüfen Varianten, Stufen und Override. Zusätzlich wird
der originale Konfigurationsdispatcher `0x604b500e` nach dem nativen Callback
für die expliziten Quellformat-Fixtures `0x0300`, `0x0304` und `0x0400`
ausgeführt, jeweils mit Anfangsfüllung 0 und `0xa5`, mit und ohne Override.
Das ergibt **zwölf Vergleichspaare bzw. 24 Konfigurationsläufe**.

Ohne Override unterscheidet sich innerhalb des geprüften 8192-Byte-
Konfigurationspuffers ausschließlich der Kurvenzeiger bei Offset 5180
(`0x20c + 0x1230`), konkret ein Byte. Mit Override sind die Konfigurationen
beider Varianten in jedem Vergleichspaar identisch. Diese Aussage gilt für
die beschriebenen Eingaben und ist keine vollständige ART-Gleichheitsanalyse.

## Rohdaten der beiden Tonkurven

Beide Tabellen enthalten 256 monotone Halbwerte im Bereich 0–1023;
**220 Tabellenpositionen unterscheiden sich**. Beispiele:

| Tabellenindex | Variante I | Variante II |
|---:|---:|---:|
| 0 | 0 | 0 |
| 32 | 0 | 0 |
| 64 | 22 | 60 |
| 128 | 429 | 446 |
| 192 | 965 | 870 |
| 224 | 1008 | 974 |
| 255 | 1023 | 1023 |

Das sind gespeicherte Tabellenwerte, keine simulierten JPEG-Helligkeiten.
Die vor- und nachgelagerten Verarbeitungsschritte, der physische ISP und
seine Pixelarithmetik werden nicht emuliert. Auch die gemeinsame Override-
Tabelle wird nur als Rohdatenstruktur mit Hash, Wertebereich und Samples
festgehalten; sie erhält keine erfundene fotografische Bedeutung.

## Konsequenz für die Kornregler

Zwei bisher naheliegende Abkürzungen sind damit abgegrenzt:

- Der [globale Mischer-Immediate](GRAIN-CONSTANT.md) ist nicht isoliert auf
  Körnung beschränkt.
- Der Variantenwechsel I/II verändert mindestens die Schluss-Tonkurve und
  ist deshalb kein nachgewiesener unabhängiger Kornstärke-/Größenparameter.

Für getrennte Kornregler müssen weiterhin Texturvorbereitung, beide
Mischereingaben und die tatsächliche Misch-/Skalierwirkung qualifiziert werden.
Die gefundenen Tonkurven können später ein eigenständiger Kontrollpfad sein;
sie werden hier weder verändert noch als Ersatz für Kornregler angeboten.
Es entstehen keine zusätzlichen Profile oder neue Firmwaredateien.

## Reproduktion und Grenzen

```sh
python3 -m e120_lab.grain_variants \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-variants-new.json
```

Request-Deskriptoren, Quellformate und Override sind explizite Test-Fixtures.
Quellpixel bleiben ungemappt. Reale Pfadauswahl, Pixelskalierung, Aufnahme-
Lebensdauer, Stärke-/Größeneinheiten und visuelle Abstimmung sind nicht belegt.
Kein Kamerazugriff, kein Patch, kein Firmwareexport und kein Flash-Vorgang.

Die [allgemeinen Offline-Tests](evidence/checks-grain-variants.json) werden
separat von Callback-, Selektor- und Konfigurationsfällen ausgewiesen.
