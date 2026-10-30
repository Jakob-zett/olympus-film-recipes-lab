# E120: getrennter Einstellungsstand für Kontext 1

[Probe](staged_settings.py), [zusätzliche Record-Domänen](record_domains.py),
[Ergebnisse](evidence/staged-settings.json).

Die Firmware besitzt neben den aktuellen Einstellungen einen getrennten
Wertestand, den der native Dispatcher als **Kontext 1** lesen kann. Die Probe
führt die originalen Kopierroutinen vollständig aus, ändert anschließend die
aktuellen Bildmodus-/WB-Werte und prüft, dass Kontext 1 seinen alten Stand
behält. Erst ein erneuter expliziter Kopierlauf übernimmt die Änderungen.
**Der übergeordnete Übergang und ein realer Aufnahmezeitpunkt werden dabei
nicht ausgeführt; atomare Aufnahme-Snapshots sind damit noch nicht belegt.**

## Drei zusätzlich benötigte Default-Bereiche

Die vollständige Kopie liest mehr Records als die bisherigen Einzel-Edits.
Die zunächst fehlenden Records wurden nicht mit erfundenen Werten ergänzt,
sondern aus ihren originalen Deklarationen nativ geparst:

| Bereich | Record-Quelle | Native Bindung | Records | Zugewiesene Nutzdaten |
|---|---|---|---:|---:|
| Store-Typ `0x09` | `0x6009ecc0` | `0x60076220` | 15 | 32 Bytes |
| primäre Parameterdefaults | `0x6009ed3c` | `0x60076189` | 424 | 69.936 Bytes |
| Store-Typ `0x0e` | `0x600b2448` | `0x600761d3` | 128 | 285.790 Bytes |

Die Prüffunktionen kontrollieren native Quellbindungen, Record-Grenzen und
Kollisionen mit vorhandenen Records. Bestehende Directory-Einträge müssen
unverändert bleiben. Alle Daten sind exakte **ROM-Defaults**, keine gelesenen
Kameradaten oder gerätespezifischen Kalibrier-/Settingswerte.

## Zwei Arbeitsbereiche und drei verschiedene Operationen

`0x602cbd9b` initialisiert den zweiten Arbeitsbereich bei `0x61872f1c`:
Es löscht die vorgesehenen Bereiche, kopiert 1028 LIVE-Wörter dorthin und
liest zusätzliche Gruppen über die originalen Getter ein.

`0x602cbfe0` liest die aktuellen Werte in den ersten Arbeitsbereich bei
`0x61871810`. Seine fünf Schleifen umfassen insgesamt **1355 Werte**:

| Setting-IDs | Anzahl | Zieladresse |
|---|---:|---|
| 0–1027 | 1028 | `0x61871810` |
| 1500–1518 | 19 | `0x61872820` |
| 3000–3022 | 23 | `0x6187286c` |
| 4000–4021 | 22 | `0x618728c8` |
| 15000–15262 | 263 | `0x61872b00` |

Der 480-Byte-Bereich für IDs 10000–10119 wird von dieser Routine **nicht
beschrieben**. Anfangsmuster `0xa5` bzw. `0x5a` bleiben dort erhalten; ein
nativer Kontext-1-Getter liefert entsprechend den unveränderten Marker.
Im zweiten Arbeitsbereich setzt dessen Initialisierer die entsprechende
Gruppe auf null. Das ist keine Behauptung, dass die echte Firmware diese
Werte ohne weitere Initialisierung verwendet; der übergeordnete Caller
kann zusätzliche Voraussetzungen herstellen.

**`0x602cbfc7` arbeitet in Gegenrichtung:** Es kopiert 1028 Wörter aus dem
zweiten Arbeitsbereich zurück nach LIVE. Die Probe verändert zu Testzwecken
vorher genau ein LIVE-Wort und verlangt die exakte native Wiederherstellung.
Die anderen Current-Records müssen unverändert bleiben. Diese Funktion darf
also nicht mit einer Snapshot-Erzeugung verwechselt werden.

Die benachbarten Bankzeiger und das direkt folgende Write-Inhibit-Byte bleiben
bei den Kopierläufen unverändert. Der gesamte Mode-Payload wird auf ungewollte
Änderungen geprüft.

## Isolation und Rücklesen

Zwei unabhängige Query-Bit-Fixtures führen je zwei komplette Kopierzyklen aus.
Nach dem ersten Zyklus liest Kontext 1 unter anderem Modus 1, die vorherigen
Parameterquellen und die ursprüngliche WB-Auswahl 9.

Anschließend werden ausschließlich über öffentliche Setter die aktuellen
Quellen verändert, WB-Auswahl 0 mit Shifts −2/+3 gewählt und Bildmodus 3
aktiviert. Der aktuelle Kontext liest die neuen Werte; Kontext 1 liest weiter
die alten. Beide Arbeitsbereiche bleiben bytegleich.

Auch der originale 19-Werte-Builder `0x602a38c1` wird mit beiden Kontexten
aufgerufen: Kontext 1 erzeugt weiter seinen alten Parametervektor, während
Kontext 0 die neuen Werte verwendet. Nach dem zweiten expliziten Kopierzyklus
stimmen Kontext-1-Werte und -Vektor mit dem aktuellen Stand überein.

## Record-Zeiger sind nicht automatisch kopierte Zeiger

Der interne Lookup-Cache enthält Record-Zeiger. Der Getter dereferenziert
sie jedoch, bevor die Kopierroutine das Ergebnis ablegt. Für Property 1516
(Record `0xa011`) belegt eine zusätzliche Gegenprobe die Wertkopie:

- Current und Kontext 1 enthalten zunächst den Wert 0.
- Der Test verändert ausschließlich das zugrunde liegende RAM-Record-Byte
  auf `0x3c`.
- Der native Current-Getter liefert jetzt `0x3c`; Kontext 1 liefert weiter 0.
- Das ursprüngliche Byte wird wiederhergestellt. Die Arbeitsbereiche bleiben
  während der Gegenprobe unverändert.

Die Byteänderung ist ausdrücklich eine Host-Testperturbation, kein nativer
Settings-Edit und kein Kamerazugriff. Für sämtliche anderen Werte werden
keine ungeprüften Objektgraph- oder Zeigersemantiken behauptet.

## Grenzen und Reproduktion

Die native Aufrufstelle bei `0x6029f20d` setzt weitere Zustände, darunter die
Schreibsperre, und ruft zusätzliche Funktionen auf. Dieser vollständige
Übergang, seine Nebenläufigkeit und sein Bezug zum Auslöser sind noch offen.
Die hier geprüften Kopierroutinen allein beweisen keine atomare Aufnahme-
Konfiguration und keine vollständige Lebensdauer eines Bildauftrags.

Öffentliche Edits verwenden weiterhin das enge Semaphor-100-Modell. ACTIVE-
und gespeicherte Bankdaten bleiben unverändert. Neue Profile, Menüauswahl,
nichtflüchtige Speicherung und Pixelverarbeitung sind nicht Teil dieser Probe.
Kein Kamerazugriff, Firmwareexport oder Flash-Vorgang.

```sh
python3 -m e120_lab.staged_settings \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/staged-settings-new.json
```

Der Bericht hält vier Kopierzyklen, Kontext-Rücklesungen, Vektorvergleiche,
Record-Isolation und Rückkopierrichtung samt Quell-/Emulator-Hashes fest.
Die [allgemeinen Offline-Tests](evidence/checks-staged-settings.json) sind
separat ausgewiesen.
