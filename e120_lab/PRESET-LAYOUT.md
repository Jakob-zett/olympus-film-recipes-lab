# E120: private Presetstruktur v2

Stand: 31.10.2026. [Compiler und Gegenprobe](preset_layout.py),
[nativer Snapshot](asm/job_owned_preset.s).

## Behobene Überschneidung

Die bisherige Struktur benutzte Descriptor +32 für `E1PR` und +44 für
`E1GR`. Der Originalselektor `0x604b4b24` gibt bei nichtnull Request +960
jedoch **Descriptor +29** zurück. Der Verbraucher `0x604b4d25` liest von
dort eine zusätzliche native Parametertabelle. Die zwei Gruppen des
Kopierpfads `0x604b4e42..0x604b4ed6` greifen auf 99 Bytes zu, also den
Descriptorbereich **+29 bis einschließlich +127**.

Damit gehörten die privaten WB- und Körnungsinformationen zu Daten, die eine
andere Konfigurationsstufe als ihre eigenen Parameter interpretierte. Die
früheren Farbkonfigurationstests führten diesen zusätzlichen Verbraucher
nicht aus. Die Überlappung ist ein Fehler des Prototyps und kein Kamerabefund.

## Neue Aufteilung

| Bereich im 4184-Byte-Block | Inhalt |
| --- | --- |
| 0–28 | nativer Farb-/Ton-Descriptor mit drei Generationskennungen |
| 29–127 | vollständige native zusätzliche Parametertabelle, 99 Bytes |
| 128–139 | `E2PR`, Version 2, Länge 12, zwei WB-Shifts und Reserve |
| 140–151 | `E2GR`, Version 2, Länge 12, Korn-Gain und Reserve |
| 152–255 | nullinitialisierte Reserve des privaten Formats |
| 256–3343 | vollständige private HSL-Tabelle einschließlich Transferenden |
| 3344–3359 | nullinitialisierte Ausrichtungslücke |
| 3360–3871 | private Schluss-Tonkurve, 256 Halbwerte |
| 3872–4183 | nullinitialisierte Reserve des privaten Formats |

Die 99 Bytes werden **nicht erraten oder mit null gefüllt**: Der Compiler
führt den unveränderten Selektor mit dem ursprünglichen Request aus, wobei
der private Descriptorzeiger null ist. Er übernimmt die gewählte Tabelle
aus der exakt geprüften E120-1.4-Firmware und protokolliert Adresse und Hash.
Aktuell sind gewöhnliche Kind-0-Requests mit Quellformat `0x0100/0x0200`
zugelassen. Das ist keine allgemeine Zulassung beliebiger ART- oder Videoformate.

Der gesamte Arbeitsblock wird vor der nativen Veröffentlichung initialisiert.
Die eigenen HSL-/Tonzeiger bleiben relativ zur gewählten Allokation aufgebaut.
Beim Snapshot werden sie wie bisher auf die eigene Kopie umgesetzt. Die
v2-Prüfung akzeptiert nur Version/Länge/Reserve und Werte in den geprüften
Grenzen. Der alte `E1PR`-Marker bei +32 wird ausdrücklich abgewiesen; ein
anderer, unmarkierter Originalblock bleibt im bisherigen Originalweg.

## Native Prüfung

Der [Cache-Lauf mit v2](evidence/preset-cache-layout-v2.json) wiederholt den
normalen A/B-Wechsel mit derselben Allokationsadresse, unverändertem A,
absichtlich alten Kennungen und beiden Ausgabebänken. Anschließend wird
`0x604b4d25` mit dem nativ gebundenen und konfigurierten Begleitobjekt ausgeführt:

1. Originaler Request ohne privaten Descriptor als Vergleich.
2. Privater v2-Block mit der nativ ausgewählten 99-Byte-Tabelle.
3. Derselbe Block mit anderen WB-Zusatzdaten.
4. Derselbe Block mit anderem Korn-Gain im Zusatzheader.
5. Negative Kontrolle: der alte Header wird absichtlich wieder bei +32 eingesetzt.

Die ersten vier Fälle müssen dieselbe zusätzliche Konfiguration erzeugen.
Der fünfte muss Unterschiede erzeugen, sonst würde die Probe den ursprünglichen
Fehler nicht erkennen. Die Daten werden nach der Probe vollständig zurückgesetzt.
Die zusätzlichen Vergleichsflags sind hier ausdrücklich vollständig gesetzt;
die zuvor laufende Cache-Wechselprüfung benutzt weiter native Vergleichsflags.

Der [Snapshot-Lauf mit v2](evidence/job-owned-layout-v2.json) prüft außerdem
Kopie/Quelllease, WB, Freigabe, Speicherwiederverwendung und Abweisung der alten
Struktur sowie ungültiger neuer Header. Der Unterbrechungspunkt liegt jetzt
nach 160 kopierten Bytes, also hinter beiden neuen Headern und vor den Farben.

## Noch nicht daraus ableitbar

Die Übereinstimmung betrifft die untersuchte native Zusatzkonfiguration,
keine sichtbare Rauschminderung oder Schärfe im JPEG. Die Semantik ihrer
99 Bytes ist noch nicht vollständig in benannte Rezeptregler übersetzt.
Weitere unbekannte Verbraucher müssen beim vollständigen Vorbereitungsweg
weiterhin geprüft werden. Es gibt keinen Nachweis, dass jede Firmwarefunktion
mit beliebigen privaten Erweiterungen kompatibel wäre.

Die älteren WB-/Grain-Einzelprototypen verwenden weiterhin ihre historische
v1-Struktur. Sie sind **nicht** mit dem neuen Snapshot zusammen ladbar und
dürfen nicht als bereits integrierte Erweiterung ausgegeben werden. Die [neue Körnungskonfiguration](JOB-OWNED-GRAIN.md) verwendet inzwischen die
eigene v2-Kopie innerhalb des originalen ART-Jobtyps. Ihr automatischer
Aufnahmezyklus bleibt noch anzubinden. Menü, Speicherung, Codeplatzierung und Wiederherstellung
bleiben offen. Kein Kamerazugriff, Firmware-Export oder Ladebeleg.
