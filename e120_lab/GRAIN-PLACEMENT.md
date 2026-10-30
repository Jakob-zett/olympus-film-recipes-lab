# E120: Platzierungskandidat innerhalb des geladenen Abschnitts 3

[Probe](grain_placement.py), [Ergebnisse](evidence/grain-placement.json).

Der 18-Byte-Eingriff ist jetzt zusätzlich an einer Adresse **innerhalb des
Firmwareabbilds und des nativen Abschnitt-3-Ladebereichs** ausgeführt worden.
Dafür ist kein separater Emulator-Codebereich bei `0x1b000000` nötig.
Das ist ein nachvollziehbarer Platzierungskandidat, **noch kein Nachweis
allgemein ungenutzten oder auf der Kamera sicher beschreibbaren Speichers**.
Es wird keine modifizierte Firmwaredatei ausgegeben.

## Beobachtete Grenzen

| Bereich | Beobachtung |
|---|---|
| Laufzeitabschnitt 3 | `0x603f0000..0x60662000` (Ende exklusiv) |
| Native Initialisierungs-/Konstruktorliste | `0x60661fa0`, 44 Bytes / 11 Zeiger |
| Ende der Liste | `0x60661fcc` |
| Nachfolgender Bereich bis Abschnittsende | 52 Bytes, im Stock-Abbild vollständig `ff` |
| Kandidat für den Code | `0x60661fcc..0x60661fde`, 18 Bytes |
| Unveränderter Rest | 34 Bytes |
| Logische Flash-/Dateiquelladresse des Kandidaten | `0x40940fcc` |

Der native Initialisierer `0x6006da1c` wird mit Abschnittsnummer 3 bis vor
den ersten indirekten Funktionsaufruf ausgeführt. Er liefert tatsächlich
Listenbeginn und Bytezahl 44. Der originale Schleifenschritt erhöht den
Zeiger um 4 und verringert die Restlänge um 4. Die Konstruktorfunktionen
selbst werden in dieser Probe nicht ausgeführt.

Eine Suche nach expliziten 32-Bit-Little-Endian-Adresswerten in den 52-Byte-
Kandidatenbereich findet im Stock-Main keine Treffer. **Diese Suche schließt
berechnete Adressierung, größere Kopier-/DMA-Bereiche und ungetestete Leser
nicht aus.** Das Füllmuster allein ist ebenfalls keine Freigabe.

## Native Ladeanforderung und bewusst modellierter Transfer

Der originale Loader ab `0x6004212d` läuft bis zur Storage-Service-Grenze
`0x60073b90`. Für die explizite Abschnittsnummer 3 fordert er an:

- Zielalias `0xa03f0000`;
- Quellalias `0x806cf000`;
- Länge `0x272000`;
- Flags `0x101`.

Die Probe entfernt zuvor den gesamten Abschnitt 3 aus der ausführbaren
Emulatorabbildung. Ein Versuch, den Builder ohne diesen Abschnitt aufzurufen,
endet erwartungsgemäß mit einem Speicherfehler beim Instruktionszugriff.
Anschließend werden exakt die Dateibytes des angeforderten Abschnitts in
Emulator-RAM übernommen, einschließlich Sprung und platziertem Code.

**Diese Übernahme ist ein explizites Dateibyte-Transfermodell.** Der physische
Storage-Service, Cachebehandlung, Task-Benachrichtigungen und der vollständige
Loader-Rücklauf werden nicht als ausgeführt ausgegeben. Sein offener
Aufrufframe wird vor Beginn der separaten Builder-Prüfung verworfen.

## Geprüfte Ausführung

Die Host-Kopie ändert ausschließlich die fünf Sprungbytes bei `0x604acca3`
und die 18 Bytes des Kandidatenbereichs. Dispatch-Tabelle, Konstruktorliste,
übrige Füllbytes und alle anderen Main-Bytes bleiben unverändert.

Für die Rohwerte 0, 512 und 1024 bestehen:

- **27 direkte Szenarien:** geprüfte Korn- und andere Mischerpfade mit
  identischem Request, Kontext, Selektor und finalem Registerzustand;
- **drei modellierte Ladefälle:** zuerst negativer Test ohne Abschnitt,
  danach Ausführung aus den tatsächlich übernommenen Abschnittsbytes;
- **zwölf verkettete Builder-/Writer-Fälle:** Originalfunktionen laufen
  ohne Register-Reset zwischen den Aufrufen, mit beiden Request-Kinds und
  beiden modellierten Registerbänken.

Die erlaubte Wirkung bleibt auf die drei Mischerwörter 68, 112 und 152 im
Selektor-1-Pfad begrenzt. Die numerischen Rohwerte erhalten weiterhin keine
Kornstärke-Einheit und keine behauptete Bedeutung „aus“ oder „halb“.

## Vor einer echten Integration weiterhin offen

Noch zu untersuchen sind indirekte Verbraucher des Kandidatenbereichs,
Overlay-/Lebensdauerregeln, Integritätsprüfungen, Instruktionscache und reale
Ausführungsrechte. Die bekannten Lade- und Listengrenzen sind Belege für die
Kandidatenwahl, kein Ersatz für diese Prüfungen.

Auch die tatsächliche Pixelmischung, Korngröße, Profilregistrierung,
Speicherung und visuelle Abstimmung fehlen weiterhin. Es gibt keine
Kameraplatzierungs- oder Ladefreigabe, keinen Firmwareexport und keinen
Kamerazugriff. Die genannte Adresse ist keine Installationsanweisung.

## Reproduktion

```sh
python3 -m e120_lab.grain_placement \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-placement-new.json
```

Der Bericht hält Codebytes, Main-/Abschnitt-Hashes, native Ladeparameter,
Listenbegrenzung, Negativkontrolle und Ausführungsergebnisse fest. Die
[allgemeinen Offline-Tests](evidence/checks-grain-placement.json) sind separat.

Die [nachfolgende Initialisierungsprobe](SECTION3-INITIALIZERS.md) führt
alle elf Funktionen der Liste vollständig aus und vergleicht Stock und
Kandidat. Die Ergebnisdaten sind identisch; der hier dokumentierte reine
Präfix-/Ladeversuch bleibt als eigene Etappe erhalten.
