# E120: Abschnitt-3-Initialisierung mit platziertem Mischer-Code

[Probe](section3_initializers.py), [Ergebnisse](evidence/section3-initializers.json).

Alle elf Funktionen der begrenzten Abschnitt-3-Initialisierungsliste werden
jetzt vollständig nativ ausgeführt. Anschließend laufen Mischer-Builder und
Registerschreiber im selben Zustand weiter. Für den
[Platzierungskandidaten](GRAIN-PLACEMENT.md) entstehen dabei dieselben
Initialisierungsdaten und Rücksprungregister wie für Stock. Nur die bereits
erlaubten drei Mischerwörter unterscheiden sich nach dem Builder.

**Das grenzt einen Konflikt mit diesen Initialisierern ab. Es beweist weder
einen vollständigen Kamerastart noch allgemein ungenutzten Codeplatz.**

## Bereitgestellte Bereiche

Die Probe stellt nur die begrenzten Descriptor-Bereiche bereit, die aus den
originalen Zielbindungen nachvollzogen wurden:

| Bereich | Anfang | Größe |
|---|---|---:|
| Descriptor-Arena | `0xa1c28708` | 12.332 Bytes |
| interne Descriptoren | `0x8ff001b4` | 576 Bytes |

Die Originalinstruktionen binden unter anderem die erste Arena-Adresse bei
`0x6050a0cd`, das letzte Arena-Objekt bei `0x6050c081` sowie erste und letzte
interne Descriptoren bei `0x6050a20f` / `0x6050a988`. Diese Bindungen werden
vor der Ausführung gegen das genaue Firmwareabbild geprüft.

Die Bereiche beginnen einmal mit `0xa5`, einmal mit `0x5a`. Direkt davor und
danach liegen nur beschreibbare Kontrollmuster: Ungewollte Stores würden
auffallen, während benachbarte Reads keine erfundenen Eingangswerte erhalten.
Die nativen Hilfsroutinen stammen aus der bereits geprüften Helper-Relokation.

Die Konstruktoren schreiben auch Adressen und Größen von Bildpufferbereichen
in ihre Descriptoren. **Damit werden keine Bildpixel bereitgestellt oder
physisch Speicher reserviert.** Diese Pufferadressen werden nicht pauschal
als lesbarer RAM ergänzt.

## Vollständige native Aufruffolge

Der Einstieg `0x6006da1c` mit Abschnitt 3 durchläuft die elf Tabellenziele in
der originalen Reihenfolge. An jeder Funktionsadresse wird lediglich die
Beobachtung unterbrochen und danach die nächste Originalinstruktion ausgeführt.
Es wird kein Funktionskörper übersprungen und kein Erfolgsergebnis modelliert.

Der Test-Aufrufer führt anschließend direkt aus:

1. Mischer-Builder `0x604acc37`;
2. Registerdispatcher `0x604789cf`.

Zwischen Initialisierer, Builder und Writer setzt die Probe keine Register
zurück. Für beide Registerbänke und beide Anfangsmuster laufen vier Stock-
Referenzfolgen und zwölf Kandidatenfolgen mit den Rohwerten 0, 512 und 1024.
Damit werden in den positiven Folgen insgesamt **176 Initialisierer-Aufrufe**
ausgeführt.

Geprüft werden:

- elf besuchte Initialisierungsziele in exakter Reihenfolge;
- vollständige Rückkehr, Stack und gesicherte Register;
- identischer Registerzustand gegenüber Stock an allen drei Rückkehrpunkten;
- identische Descriptor-RAM-Inhalte gegenüber Stock;
- unveränderte Codebytes am Platzierungskandidaten;
- korrekte, begrenzte Koeffizientenänderungen und die originale Registerkopie;
- unveränderte zweite Registerbank und intakte Bereichsgrenzen;
- **keine modellierten Services oder Task-Wechsel** innerhalb dieser Folge.

Die elf Initialisierer benötigen in der geprüften Sequenz 16.385 native
Instruktionen. Der Aufrufer selbst ist ein explizites Testprogramm und kein
vollständiger produktiver Boot- oder Aufnahme-Caller.

## Nicht alles ist nach diesen Funktionen initialisiert

Der Vergleich beider Anfangsmuster zeigt:

| Bereich | Gleiche Ergebnisbytes unabhängig vom Anfangsmuster | Bytes mit erhaltenem Anfangsmuster |
|---|---:|---:|
| Descriptor-Arena | 11.479 | 853 |
| interne Descriptoren | 567 | 9 |

Die erhaltenen Marker werden nicht als gültig initialisierte Laufzeitdaten
ausgegeben. Weitere Modulinitialisierung kann erforderlich sein. Auch die
Bedeutung aller Descriptorfelder wird hier nicht vollständig qualifiziert.

Drei Negativkontrollen lassen gezielt einen benötigten Bereich weg:

- ohne Arena stoppt der erste passende Store bei `0xa1c28708`;
- ohne interne Descriptoren stoppt der Store bei `0x8ff001b4`;
- ohne Helper-Code stoppt die Instruktionsausführung bei `0x47001d97`.

Die Probe ergänzt bei diesen Fehlern weder RAM noch Rückgabewerte.

## Verbleibende Grenzen

Abgedeckt sind die elf Initialisierer und die synthetische Folge zum
Builder/Writer. Andere indirekte Leser des Kandidatenbereichs, Hintergrund-
Tasks, Overlays, Instruktionscache, physische Zugriffsrechte und vollständiger
Aufnahmekontext bleiben offen. Die Descriptor-Gleichheit ist ein begrenzter
Nachweis gegen diesen konkreten Platzierungskonflikt, keine Ladefreigabe.

Kornstärke-Einheiten, unabhängige Größe, drei zusätzliche Profile, Speicherung
und visuelle Abstimmung sind weiterhin nicht abgeschlossen. Es gibt keinen
Firmwareexport und keinen Kamerazugriff.

## Reproduktion

```sh
python3 -m e120_lab.section3_initializers \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/section3-initializers-new.json
```

Der Bericht enthält Quell-/Emulator-Hashes, Initialisierungsreihenfolge,
Grenzprüfungen, Negativfälle und Vergleichsergebnisse. Die
[allgemeinen Offline-Tests](evidence/checks-section3-initializers.json) stehen
separat.
