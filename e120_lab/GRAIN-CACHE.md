# E120: Cache-Schlüssel und Lebensdauer der vorbereiteten Korntextur

[Probe](grain_cache.py), [Ergebnisse](evidence/grain-cache.json).

Die originale Cache-Akquisition `0x6049bab7` verwaltet vier Einträge zu je
100 Bytes bei `0xa1c21674`. Die Probe verfolgt ihre Schlüsselvergleiche,
Referenzzähler und Übergaben an Vorbereitung, Warten und Freigabe. **Bereits
vorbereitete Einträge sind ausdrücklich Test-Fixtures, keine erzeugten Pixel.**
Nur die Cache-Sperrwrapper werden als konfliktfrei modelliert; unbekannte
Bildverarbeitung oder Fertigstellung werden nicht durch Erfolg ersetzt.

## Native Schlüsselbildung

Der Originalabschnitt `0x6048a41d..0x6048a447` erzeugt einen sechs Byte langen
Schlüssel aus dem angegebenen Eingabeobjekt. Das Halbwort bei Offset 0 und
die Bytes 2, 3 und 5 werden übertragen; Byte 4 berechnet die originale
Hilfsfunktion `0x604881ae` anhand von Format und Byte 5.

Die Vergleichsfunktion `0x6049c5cb` vergleicht nicht pauschal alle sechs Bytes:

- Formathalbwort sowie Bytes 2 und 4 werden verglichen.
- Byte 3 wird abhängig von der nativen Formatklassifikation berücksichtigt.
- Byte 5 wird nicht unmittelbar verglichen; es beeinflusst unter anderem die
  Klassifikation und den zuvor abgeleiteten Wert in Byte 4.

Für Format 3 ignoriert der geprüfte Vergleich Änderungen von Byte 3 bzw. 5.
Die Geometrie bleibt in den dazu geprüften Fällen ebenfalls gleich.
Für Format `0x33` wird Byte 3 dagegen berücksichtigt.
Die Bytepositionen erhalten hier keine erfundenen Benutzerregler-Namen.

## Zusammenhang mit der Geometrie

Acht native Geometriefälle liefern unter anderem diese drei Halbwortwerte:

| Format | Feld 3 | Feld 5 | Native Geometrie |
|---|---:|---:|---|
| 2 | 0 | 0 | 640, 896, 480 |
| 3 | 0 | 0 | 1280, 1536, 720 |
| 4 | 0 | 0 | 1920, 2176, 1080 |
| 3 | 2 | 12 | 1280, 1536, 720 |
| `0x33` | 0 | 0 | 640, 896, 480 |
| `0x33` | 2 | 0 | 800, 1056, 600 |
| `0x33` | 0 | 12 | 640, 896, 360 |
| `0x33` | 2 | 12 | 800, 1056, 450 |

Das sind native Größen-/Layoutwerte. Sie belegen weder eine isolierte
Korngrößen-Skala noch die tatsächliche räumliche Wirkung des ISP.

Eine zusätzliche Gegenprobe zeigt, warum Schlüsselbildung und Geometrie
zusammengehören: Bei Format `0x33` führt Feld 5 gleich 12 zu einer anderen
Geometrie als Feld 5 gleich 0. Der **native** neue Schlüssel erhält dabei einen
anderen abgeleiteten Wert in Byte 4 und wird korrekt als verschieden erkannt.
Wird Byte 4 absichtlich auf dem alten Wert belassen, meldet der Vergleich einen
Treffer. Dieser inkonsistente Schlüssel ist eine Host-Gegenprobe; die originale
Schlüsselbildung erzeugt ihn nicht.

## Sechs Cache-/Freigabefälle

| Situation | Beobachtetes natives Verhalten |
|---|---|
| passender bereiter Eintrag | gleicher Eintragszeiger; Referenzzähler 1 → 2; Descriptor unverändert |
| anderer Schlüssel, freier nächster Eintrag | vorhandener Eintrag bleibt erhalten; neuer Eintrag wird geleert, Schlüssel kopiert, Referenz 1 und Status 1 gesetzt; Stopp vor `0x6049ce75` |
| vier belegte, nicht passende Einträge | Nullzeiger zurück; keine Verdrängung oder Änderung |
| passender Eintrag mit Status 1 | Referenz 1 → 2; Sperre wird gelöst; Stopp vor dem Warteaufruf mit Argument 3 |
| Freigabe bei Referenz 2 | Referenz 2 → 1; Eintrag bleibt erhalten |
| Freigabe der letzten Referenz | Stopp vor `0x60482b6f` mit dem Descriptor bei Eintrag + 8; Freigabe noch nicht ausgeführt |

Beim letzten Fall ist die Cache-Sperre am Haltepunkt noch gehalten. Die Probe
behauptet keinen vollständig zurückgekehrten Release-Aufruf. Beim Wartefall
werden weder Zeitfortschritt noch Pixel-Completion modelliert. Beim Miss wird
kein erfolgreicher Texture-Builder vorgetäuscht; die bereits separat geprüfte
[Vorbereitung](GRAIN-SOURCE.md) beginnt genau am erreichten Builder-Einstieg.

## Konsequenz für eigene Kornregler

Ein Parameter, der die vorbereitete Textur verändert, muss mit Cache-Identität,
Neuvorbereitung und Referenzlebensdauer verbunden werden. Ein einzelnes
Geometriefeld oder ein nachträglich veränderter Descriptor reicht nicht.
Die vier Cache-Einträge sind **keine vier freien Rezept- oder Profilplätze**.

Diese Probe erschließt die vorhandene Verwaltung, implementiert aber noch
keinen unabhängigen Stärke-/Größenregler. Pixelmischung, tatsächliche Skalierung,
Nebenläufigkeit, vollständige Freigabe und zusätzliche Profile bleiben offen.

## Reproduktion

```sh
python3 -m e120_lab.grain_cache \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-cache-new.json
```

Neun Schlüsselprüfungen, acht Geometriefälle und sechs Cache-/Release-Fälle
sind im nativen Bericht mit Hashes dokumentiert. Die
[allgemeinen Offline-Tests](evidence/checks-grain-cache.json) stehen separat.
Kein Kamerazugriff, Firmwareexport oder Flash-Vorgang.
