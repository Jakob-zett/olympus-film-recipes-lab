# E120: Entscheidung für einen schlankeren Untersuchungsweg

Stand: 1. November 2026. Kein Kamerazugriff, kein Firmwareexport.
Der bisherige große Prototyp bleibt auf `experiment/e120-offline-hsl` erhalten.
Die neue Untersuchung liegt auf `experiment/e120-native-preset-marker`.

**Arbeitsentscheidung:** Die bestehende native Speicher-/Commit-/Snapshot-Kette
zuerst nutzen, statt die eigene Preset-Runtime weiter auszubauen. Dafür gibt es
jetzt konkrete positive Bank-, Commit- und [Aufnahme-/Job-Transportnachweise](NATIVE-MARKER-CAPTURE.md).
Die [gemeinsame Verbraucher-Anbindung](NATIVE-MARKER-RECIPES.md) besteht jetzt
ebenfalls in begrenzter nativer Diagnosekomposition. Speicherbesitz, vollständiger
Auslöse-/Konverterweg und Start-/Kameraplatzierung fehlen; ein kleinerer
Firmware-Hack ist damit noch nicht fertig und auch nicht sicher zugesagt.

## Was der Upstream tatsächlich macht

Der live gelesene Hauptzweig ist weiterhin
`539fcf1fa9eda5fdef8ede4deeab94a4691d94c3`, also unser Ausgangsstand.
[Abgleich](evidence/upstream-reuse-status.json).

| Aufgabe | PEN-F-HSL-Ansatz | Konsequenz für E120 |
|---|---|---|
| H/L speichern | Markierte Werte in vorhandenen ACTIVE-Part-1-Zellen 931–966 | Native Banktransporte prüfen; Adressen und Zellbesitz nicht übernehmen |
| Myset-/Custom-Recall | Originale Save-/Recall-Funktionen tragen die Werte mit | Eigene zweite Zustandsverwaltung ist nicht automatisch nötig |
| Veröffentlichung | Boot-, Commit- und Context-0-Refresh-Hooks | An tatsächliche native Veröffentlichung anschließen, nicht an vermeintliche UI-Erfolgswerte |
| Bildisolation | Kleiner Snapshot je ursprünglichem Capture-/Compact-Besitzer, danach Job-Trailer | Eine kleine bildgebundene Erweiterung bleibt nötig; nicht zwingend eine weitere vollständige Rezeptkopie mit eigenen Owners |
| Verarbeitung | H/L nach dem originalen COLOR-Builder in den bildbezogenen Output schreiben | E120-Builder und zulässige Felder neu zuordnen; keine PEN-F-Offsets kopieren |
| Körnung | Im veröffentlichten HSL-Patch nicht geändert | E120-Grain-Pfad bleibt eigener Bestandteil, nicht weglassen |

Quellen im lokalen Upstream: `patches/hsl/pen-f/src/editor_storage/settings.s`,
`settings_lifecycle.s`, `image_transport.s` und
`patches/hsl/pen-f/src/image_parameters/image_parameters.s`.
Die vorhandenen COLOR1–3-Profile der PEN-F sind eine wesentliche Voraussetzung,
die für E120 nicht durch die gleichen Nummern ersetzt werden kann.

Ein zusätzlich gelesener, **geschlossener und nicht übernommener**
[PEN-F-Tone-PR #7](https://github.com/fishcu/oly_fw_analysis/pull/7)
zeigt ein weiteres kompaktes Muster: ein Zustandswort pro Profil, native
Bankspeicherung, bildgebundener Transport und Aufbau der Kurve im ursprünglichen
Ausgabebesitzer. Sein Head ist `b7dc58e3e7d7a8cdee6a678871b6d7f802532d5a`.
Er ist eine Designreferenz, kein E120-Patch und keine unabhängig geprüfte
Hardwarefreigabe. Seine Fünf-Punkt-Beschränkung wird nicht stillschweigend zum
Ersatz aller gewünschten Tonwertmöglichkeiten erklärt.

## Neue konkrete E120-Nachweise

[Probe](upstream_reuse_audit.py), [Bericht](evidence/upstream-reuse-audit.json).
Die Firmware bleibt unverändert. Originale Zugriffsfunktionen und Filter laufen
auf expliziten, mit Randmarkierungen geschützten ACTIVE/LIVE/Saved-Testdaten.
Es wird kein externer Service als erfolgreich beantwortet.

1. Alle **70 kompilierten Modusfilter** bei `0x6037ba84` wurden gelesen. Sie
   referenzieren 581 unterschiedliche Part-0-IDs und 225 Part-1-IDs.
2. **25 der 36 PEN-F-Zellen 931–966 werden im E120-Part 1 referenziert.**
   Konkrete Gegenprobe: Der gültige PEN-F-H1-Wert `0x4831fe01` in Zelle
   939/Part 1 wird durch den echten E120-Filter `(3,2)` nach LIVE[939] kopiert.
   ID 939 gehört im Current-Verzeichnis zu Record `0x9679`, Index 3, einer
   WB-Shift-Arrayposition. Der Versuch schreibt nicht den wirksamen Current-
   Record und beweist keine reale GUI-Erreichbarkeit dieses Moduspaares.
   Er widerlegt die Annahme, die PEN-F-Zellen seien hier einfach unbenutzt.
3. **931/Part 1 ist ein Transportkandidat.** Er wird in keinem der 70 geprüften
   Filter ausgewählt. Zwei unterschiedliche Marker überstehen originale
   ACTIVE-Schreib-/Leseaufrufe, LIVE→ACTIVE-Gather für `(3,0)` und `(3,2)`,
   Save nach Bank 0/1 und Reload beider Banken. Andere Banken und Record-Tails
   bleiben unverändert. Nur diese beiden Gather-/Apply-Paare wurden nativ
   ausgeführt, nicht sämtliche 70 Filter.
4. Der Kandidat wird durch diese Filter **nicht nach LIVE publiziert**.
   Speicherung allein aktiviert daher kein Rezept und ersetzt keinen
   Veröffentlichungs-/Aufnahme-Hook.

**931 ist nicht 939:** Current-ID 931 mappt auf `0x8fa1`, Index 0. Die
WB-Arrayzuordnung oben gehört zur Kollisionsgegenprobe 939. Auch eine fehlende
öffentliche Typbeschreibung ist kein Nachweis eines freien Speichers.

## Noch keine Besitzfreigabe für 931/Part 1

Die rohe Callsite-Suche findet 16 Call-Muster des ACTIVE-Readers `0x602cba56`,
14 des Writers `0x602cba7f` und sechs des Saved-Readers `0x602cba25`; keine
wörtlichen Funktionszeiger wurden gefunden. Das ist keine vollständige
indirekte Callgraph- oder Inline-Zugriffsanalyse.

- Konstante Read-Aufrufe im Myset-Pfad lesen 43, 109, 279, 280, 162 und 543
  aus Part 0. Sie belegen keine Nutzung des Kandidaten.
- Einige dynamische Leser liegen nach den Stringreferenzen in
  `mcon_if_debug.c` bzw. `api_debug.c`; `Set_CameraBankInfo` ist ein generischer
  Schreibpfad. Diese Schnittstellen können Rohzellen adressieren.
- Schleifen um `0x6029f074` und `0x602a450f` befüllen beide Teile für IDs
  0–1027 mit Werten aus `0x602a4cde`. Weitere tabellengesteuerte Schreibpfade
  müssen hinsichtlich Reset/Default/Import und Aufrufern eingeordnet werden.
- Direkte Record-Zugriffe, Reset, Migration, Backup und dauerhaftes Reload
  sind für einen Erweiterungsbesitz noch nicht vollständig qualifiziert.

Der Bericht setzt deshalb `candidate_ownership_proven=false` und
`nv_persistence_tested=false`. Es wird kein Kamera- oder Settings-File mit
beschriebenen Kandidatenzellen erzeugt.

## Kleinere Zielarchitektur als zu prüfende Alternative

Für den ersten Test sind feste Rezeptdefinitionen denkbar, wie sie auch im
bisherigen eingebetteten Testbank-Ansatz verwendet werden. Ein kleiner,
validierter Verweis wählt HSL-/Ton-/WB-/Korn-Daten aus. Eine spätere Bearbeitung
aller Werte bleibt im Produktziel; es gibt auch im bisherigen Kandidaten noch
keinen fertig angebundenen Kameraeditor für diese eigenen Daten.

Der zu prüfende Ablauf:

1. Vorhandene Myset-Banken tragen einen qualifizierten Marker. Eine alternative
   Zuweisung beim ursprünglichen Bank-Load muss Originalbank 0 als Rückkehrfall
   und Myset 4 als unveränderten Stock-Fall behandeln.
2. Der originale Commit veröffentlicht den wirksamen Verweis. Ein enger
   E120-Kandidat ist der F0/36-Tail bei `0x602cbfc1`, der wie der PEN-F-Tail den
   geänderten-ID-Zähler aus a2 zurückgibt. Der [80-Byte-Laboradapter](NATIVE-MARKER-COMMIT.md)
   besteht inzwischen den vollständigen nativen Routinevergleich gegen Stock.
   Speicherbesitz, übergeordneter Myset-Aufrufer und Kameraplatzierung bleiben offen.
3. Der Verweis wird beim originalen Bildbesitzer eingefroren und in den
   Verarbeitungskontext übertragen. Bereits erfasste Bilder dürfen nach
   Myset-Wechsel oder Objektwiederverwendung keinen neuen Verweis erhalten.
   Dieser Vertrag ist inzwischen für den erklärten nativen Ausschnittablauf
   bestanden; vollständiger Auslöser, weitere Besitzer und Nebenläufigkeit
   bleiben offen. Der originale Job speichert vier zusätzliche Verweisbytes.
4. Originale Builder bleiben für ihre Basis zuständig; zusätzliche Werte
   werden bildbezogen angewendet. Kornrouting, Farberhalt, Tonstufen und
   zulässige Formate bleiben eigene notwendige Abnahmen.

| Bisherige Eigenentwicklung | Entscheidung für den Vergleich |
|---|---|
| Eigene Bankkopie, Dateiimport und Installationsverwaltung | Für feste Definitionen nicht als Voraussetzung weiter ausbauen |
| Früher/später Myset-Adapter, Return-History und eigener Commit-Zustand | Auf Ersetzbarkeit durch den nativen Bank-/Commit-Ablauf prüfen |
| Zwei neue Authoring-Owner und vollständige Heap-Payloads je Bild | Auf Ersetzbarkeit durch Original-Builder plus kleinen Bildverweis prüfen |
| Bildisolation, ABI-, Format- und Wiederverwendungsprüfungen | Weiterhin erforderlich; vorhandene Erkenntnisse wiederverwenden |
| E120-HSL, WB, Tonkurve, Farbkorn-Verbraucher | Relevante Ergebnisse behalten; Kopplung an große Runtime nicht als zwingend voraussetzen |
| Speicherplatzierung, Laden und Recovery | Werden durch den kleineren Ansatz nicht automatisch bewiesen |

Keine OEM-Bildmodi werden dafür ungefragt überschrieben. Ein einfacher globaler
Koeffizientenpatch bleibt ein technischer Vorlauf und erfüllt das Presetziel
mit vier Parametergruppen nicht.

## Nächste begrenzte Entscheidung

Die verbleibenden semantischen Leser/Schreiber und Reset-/Reload-Regeln
für einen Marker bleiben vor Kameranutzung zu klären. Als nächste begrenzte
Implementierungsprobe sind nach dem bestandenen Bildverweis- und Verbraucher-
Transport die Auswahl-/Speicherquelle sowie der ausgelassene Parameterkonverter
zu entscheiden. Die Modulgrößen stehen für eine konkrete Start-/Platzierungs-
prüfung fest. Erst mit diesen Verträgen wird ein Kamerakandidat aufgebaut.
Wenn ein Vertrag scheitert, wird die
konkrete fehlende Voraussetzung benannt, statt erneut einen allgemeinen
Runtime-/RTOS-Nachbau zu beginnen.

```sh
PYTHONPATH=. python3 -m e120_lab.upstream_reuse_audit \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-upstream-reuse-audit
```
