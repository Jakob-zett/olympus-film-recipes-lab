# E120: Tonwert-, NR- und Schwarzweißwerte über getrennte Consumer-Pfade

[Probe](settings_tone_mono.py), [Ergebnisse](evidence/settings-tone-mono.json).

Die Verbindung zwischen öffentlichen Edits, Current-Records, Metadaten und
Bildauftrag ist um Tonwertsteuerung, Rauschfilter, Schwarzweißfilter und
Tonung erweitert. Dabei werden **zwei unterschiedliche Originalcode-Wege
getrennt geprüft**, weil sie dieselben Metadaten nicht gleich behandeln.
Die umschließenden Aufnahmefunktionen und die tatsächliche Pfadauswahl bleiben
außerhalb der Probe.

## Öffentliche Werte und interne Darstellung

| Funktion | Geprüfte Quelle / gemeinsame Property | Current-Record | Metadaten | Request |
|---|---|---|---|---|
| Tonwert, Modus 3 | Quelle 316 → Property 105 und Flag 159 | `0x8eb9`, `0x9961` | 18448 (16 Bit), 18450 (Byte) | 1060 |
| Tonwert, Modus 1 | Quelle 313 → dieselben gemeinsamen Properties | dieselben Records | dieselben Felder | 1060 |
| Rauschfilter | Property 143 | `0x9719` | 18462 (Byte) | 1062 |
| Schwarzweißfilter | Quelle 128 → Property 130 | `0x9651` | 18476 (Byte) | 1065 |
| Schwarzweißtonung | Quelle 129 → Property 131 | `0x9661` | 18477 (Byte) | 1066 |

Die öffentlichen Tonwertwerte 0, 1, 2 und 3 ergeben nativ diese Paare:

| Öffentlicher Wert | Roher Tonwert | Zusätzliches Flag |
|---:|---:|---:|
| 0 | −1 | 0 |
| 1 | 0 | 0 |
| 2 | 1 | 0 |
| 3 | 0 | 1 |

Der vierte Wert ist folglich nicht einfach „roher Tonwert 3“. Die tatsächliche
Weiterverarbeitung des Flags hängt vom Consumer ab. Eine universelle GUI-
Bezeichnung oder Bildwirkung wird aus der Tabelle nicht abgeleitet.

Die native NR-Auswahltabelle enthält die vorzeichenbehafteten Werte
**−2, −1, 0, 1**. Das sind hier die Eingaben des öffentlichen Setters,
nicht die vermeintlichen Indizes 0 bis 3. Die beiden Mono-Tabellen enthalten
jeweils 0 bis 4. Die Probe verwendet nur Werte aus diesen gelesenen Tabellen;
sie erfindet keine Namen für Filterfarben oder Tonungen.

## Unterschiedliche native Consumer

### Flag-auswertender Weg aus `0x604e…`

Der Tonwertabschnitt `0x604e3151..0x604e316f` verwendet den rohen Tonwert,
solange das Flag null ist. Andernfalls schreibt er den Bytewert 2.
Die Abschnitte für den Rauschfilter und Mono-Felder aus demselben Weg
übernehmen NR, setzen aber **Filter und Tonung ausdrücklich auf null**.

### Direkter Weg aus `0x604f…`

`0x604f15de..0x604f15ea` übernimmt den rohen Tonwert direkt. Im geprüften
Abschnitt wird das zusätzliche Flag nicht ausgewertet. Die NR-Übernahme
ist ebenfalls direkt.

Der gesamte bedingte Mono-Abschnitt `0x604f160e..0x604f1698` wird mit seinen
originalen Hilfsfunktionen ausgeführt. Zwei explizite Objekt-Fixtures belegen:

- Ein neutraler Klassifikationsfall übernimmt Filter und Tonung aus den Metadaten.
- Ein anderer Fall führt über `0x604faa94` zu Klassifikatorwert 2 und löscht
  beide Mono-Felder. Dafür sind Format `0x1003`, Objekt-Kind 9, Unterart 1,
  Metadatum bei Offset 4288 gleich 8 und bei Offset 19965 gleich 0 vorgegeben.

Diese Werte beschreiben synthetische, eng abgegrenzte Eingaben des
Klassifikators. Sie sind **keine behaupteten Kameramenü-Einstellungen** und
kein Nachweis, wann eine reale Aufnahme diesen Weg auswählt. Die Klassifikator-
Antwort selbst wird nicht ersetzt; der Originalcode berechnet sie.

## Ausgeführte Prüfungen

Zwei Query-Bit-Szenarien enthalten je vier gemeinsame Eingabesätze. Daraus
entstehen **acht Control-Fälle und 24 gepackte Route-Fälle**. Geprüft werden:

- native öffentliche Edits samt Rücklesen der fünf gemeinsamen Current-Werte;
- originale Producer-Abschnitte mit unveränderten übrigen Metadatenbytes;
- jeder Consumer getrennt auf wiederverwendeten Job-Puffern, einschließlich
  Kopieren, Löschen und erneutem Kopieren von Mono-Werten;
- exakt die vier erwarteten Request-Bytes; andere Job-Bytes und die
  Quellmetadaten dürfen nicht verändert werden;
- vier zusätzliche Moduswechsel mit unterschiedlichen Tonwertquellen:
  Modus 1 stellt `(−1, 0)` wieder her, Modus 3 `(0, 1)` samt seinen
  Mono-Werten. Der zuletzt gesetzte NR-Wert 1 bleibt bei diesen Wechseln gleich.

Die vier gemeinsamen Eingabesätze sind keine vollständige Kombination aller
Reglerwerte. Die NR-Beobachtung gilt für die geprüften Moduswechsel und
beweist keine universelle Speicherzuordnung aller Aufnahmearten.

## Grenzen und Reproduktion

Wie zuvor bleiben das enge Semaphor-100-Modell, ROM-/Reset-Fixtures und
explizite lokale Zeiger/Stack-Slots Voraussetzungen. Der Job-Modus 5 sowie
zusätzliche Metadaten- und Klassifikatorfelder sind separate Testvorgaben.
Es wird keine reale Aufnahme aus voneinander unabhängigen Teilpfaden
zusammengesetzt oder als vollständig emuliert ausgegeben.

Vollständige Pfadauswahl, Aufnahme-Snapshot, Weißabgleich-Anbindung, ISP-Pixel,
Kornregler, neue Profile und nichtflüchtige Speicherung bleiben offen.
ACTIVE- und gespeicherte Bankdaten bleiben unverändert. Keine Kamera,
kein Firmwareexport, kein Flash-Vorgang.

```sh
python3 -m e120_lab.settings_tone_mono \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/settings-tone-mono-new.json
```

Der native Bericht enthält genaue Hashes und Modelleingriffe. Die
[allgemeinen Offline-Tests](evidence/checks-settings-tone-mono.json) sind
separat ausgewiesen.
