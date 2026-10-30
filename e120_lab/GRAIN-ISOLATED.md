# E120: begrenzte Mischer-Koeffizientenvariation im Emulator

Die [neuere 18-Byte-Variante](GRAIN-DETOUR.md) belässt den Hilfsaufruf an
seiner Originaladresse und prüft vollständige Registergleichheit einschließlich
MDR. Dieser Bericht dokumentiert weiterhin den früheren 34-Byte-Versuch.

[Implementierung](grain_isolated.py), [Prüfbericht](evidence/grain-isolated.json).

Ein 34-Byte-Code-Block verändert jetzt ausschließlich im geprüften
Selektor-1-Pfad drei vorhandene Mischerwörter. Damit ist erstmals eine
**örtlich begrenzte numerische Variation** implementiert und nativ geprüft.
Sie ist ausdrücklich noch **kein qualifizierter Kornstärke-Regler**: Einheiten,
Neutralpunkt, Clipping und die Pixelwirkung bleiben unbekannt.

## Eingriff und Speichergrenze

Im exakten Stock-Main verweist der Dispatch-Eintrag für Selektor 1 bei
`0x605f9d28` auf `0x604acc95`. Die Probe ändert ausschließlich diesen
Vier-Byte-Zeiger in einer Host-Kopie und legt den neuen Code im expliziten
Emulatorbereich `0x1b000000` ab. Die Firmware-Kopie wird nicht exportiert.
Diese Adresse ist **kein belegter Codeplatz auf der Kamera**.

Der Code-Block reproduziert den ursprünglichen Prolog des Selektor-1-Zweigs,
ruft den unveränderten Initialisierungshelfer `0x604ac945` auf, setzt den
geprüften Rohwert und springt in den ursprünglichen Abschluss bei
`0x604ad1ad`. Dabei werden die Mischerblock-Wörter bei Offset **68, 112 und
152** verändert. Die gemeinsam genutzte Konstante bei `0x604acc56` bleibt
unangetastet.

Die Bytes werden reproduzierbar aus bekannten Instruktionsformen und neu
berechneten relativen Sprungweiten erzeugt. Die 34 Bytes wurden disassembliert
und im nativen Instruktionsemulator ausgeführt. Eingabe-Hash, ursprünglicher
Dispatch-Eintrag und Prolog werden vor jeder Injektion geprüft.

## Prüfungen

Die drei Werte **0, 512 und 1024** sind ausschließlich numerische Testwerte.
0 bedeutet nicht nachgewiesen „Korn aus“, und 512 nicht „halbe Kornstärke“.
1024 stellt in diesen Fällen die ursprüngliche Konfiguration wieder her.

36 Fälle kombinieren die drei Werte mit zwölf nativen Request-Szenarien:

- Grainy Film I/II, jeweils in Kind 0 und Kind 3;
- andere aktive Mischerpfade und einen Defaultfall;
- die spätere, hier nicht zum Kornmischer gehörende Stufe `0x0101`;
- zwei originale Bypass-Bedingungen des Kind-0-Requests.

Request, Kontext und nativer Selektor bleiben unverändert. Nur bei Selektor 1
ändern sich exakt die drei erlaubten Blockwörter; die übrigen Konfigurations-
bytes bleiben bytegleich. Für die Kornfälle prüfen die originalen Writer
zusätzlich beide modellierten Registerbänke – insgesamt 24 Registerkopien.

15 weitere Fälle verwenden die Konfigurationspuffer wieder und wechseln
Korn → anderer aktiver Mischer → Korn → Default → Korn. Auch dann entspricht
der gesamte Puffer dem jeweils erwarteten Stock-Ergebnis, ergänzt nur um die
bei aktivem Selektor 1 erlaubten drei Wörter. Es bleiben in diesen Folgen
keine abweichenden Werte in anderen Pfaden zurück.

Das ist die aufgeführte native Szenarioabdeckung, keine Behauptung über jede
beliebige Request-Kombination oder den vollständigen Aufnahmeablauf.

## Register- und Aufrufgrenze

Stack, gesicherte Register und Ergebnisregister entsprechen in den geprüften
direkten Aufrufen dem Original. Der verlegte Hilfsaufruf hinterlässt jedoch
seine neue Rücksprungadresse im Register **MDR**:

- Original: `0x604acca3`
- Emulator-Code-Block: `0x1b000010`

Die Probe erlaubt genau diesen Unterschied im Selektor-1-Fall und verlangt
für alle anderen Fälle vollständige Gleichheit der finalen Register. Dieser
Unterschied wird nicht verschwiegen oder durch eine gefälschte Rückgabe
kaschiert. Eine spätere echte Integration müsste unter anderem die tatsächlichen
Aufrufer und die Belegung des Rücksprungregisters im Zusammenhang prüfen.

## Bedeutung für das Projekt

Der [globale Immediate-Patch](GRAIN-CONSTANT.md) bleibt verworfen, weil er
andere Mischer beeinflusst. Die neue Variante zeigt einen technisch begrenzten
Ansatz für eine spätere Einbindung eigener Parameter. Sie stellt aber weder
einen freien Kameraspeicherplatz noch eine Profilzuordnung oder eine
photometrische Kornstärke her.

Weiterhin erforderlich sind insbesondere die tatsächliche Mischfunktion,
beide Bildeingaben, sinnvolle Wertebereiche und Pixel-/Bildvergleiche. Für
Korngröße bleibt zusätzlich die [Cache- und Geometrie-Kohärenz](GRAIN-CACHE.md)
zu beachten. Drei zusätzliche Profile werden durch diesen Versuch nicht angelegt.

## Reproduktion

```sh
python3 -m e120_lab.grain_isolated \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-isolated-new.json
```

Der Bericht enthält die erzeugten Codebytes, Hashes, exakten Byteänderungen,
Registerunterschiede und Writer-Prüfungen. Die
[allgemeinen Offline-Tests](evidence/checks-grain-isolated.json) stehen separat.
Kein Kamerazugriff, keine ladbare Firmwaredatei, keine Ladefreigabe und kein
Flash-Vorgang.
