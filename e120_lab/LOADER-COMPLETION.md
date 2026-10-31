# E120: Ladefunktion, Teilaufträge und Rückkehr

[Implementierung](loader_completion.py),
[Prüfbericht](evidence/loader-completion.json).

Diese Etappe führt den ursprünglichen Loader-Callback `0x6004212d` bis zu
seiner Rückkehr aus. Auch Storage-Wrapper, Aufteilung der Leseanforderung,
Leseindikator und Diagnosehistorie laufen nativ. **Die eigentlichen NAND-
Transfers und RTOS-Dienste bleiben ausdrücklich modelliert.** Daraus folgt
weder eine erfolgreiche Kamera-Ladung noch eine physische Speicherfreigabe.

## Geprüfter nativer Weg

Der Callback ruft `0x60073b90` mit Flags `0x101` auf. Über `0x60119af3` und
`0x60072c4a` erreicht er den allgemeinen Leser `0x600224fb`. Dieser zerlegt
die große Anforderung in einen Anfangsabschnitt, einen Blockbereich und
einen Rest. Die zwei untersten Leser `0x600219cf` und `0x60021d40` sind die
Grenzen des Dateibyte-Transfermodells; ihre Controller-, ECC- und
Bad-Block-Verarbeitung wird nicht ausgeführt.

| Teilauftrag | Quelle | Ziel | Original | Erweiterung |
| --- | --- | --- | --- | --- |
| Anfang bis Blockgrenze | `0x806cf000` | `0xa03f0000` | `0x11000` | `0x11000` |
| Blockbereich | `0x806e0000` | `0xa0401000` | `0x260000` | `0x260000` |
| Rest | `0x80940000` | `0xa0661000` | `0x1000` | `0x2000` |

Die Erweiterung um 4096 Bytes ändert damit nur den letzten Teilauftrag.
Jeder Transfer wird gegen den tatsächlichen Dateioffset, die Zielgrenze und
die 2048-Byte-Ausrichtung geprüft. Die übertragenen Bytes müssen vollständig
mit dem zugehörigen Main-Abschnitt übereinstimmen. Guardbytes vor und nach
dem Zielbereich bleiben erhalten; der Originalfall darf die zusätzliche
Seite nicht beschreiben.

## Rückkehr und begleitende Zustände

Der Test variiert den ausdrücklich vorgegebenen Startup-Modus zwischen 0
und 7. Im ersten Fall wird der äußere Semaphore 114 verwendet; im zweiten
kommt der originale zusätzliche Semaphore 95 hinzu. Die passenden IDs
stammen aus den unveränderten Firmwarekonstanten. Erwerb und Freigabe werden
als erfolgreiche, nicht konkurrierende RTOS-Aufrufe modelliert und auf
korrekte Reihenfolge geprüft.

Die Funktion `0x600226f7` und ihr tatsächlicher Store laufen nativ: Der
Leseindikator wird auf 1 und am Ende auf 0 gesetzt. Der Timerwert ist eine
explizite feste Hardware-Fixture. Die native Diagnosehistorie enthält danach
Quelle, Ziel, komplette Länge und deshalb eine Laufzeitdifferenz von null.
Der Test leitet daraus keine echte Geschwindigkeit ab.

Der Callback erreicht anschließend das Completion-Ereignis 182 mit Bit 4.
Die Zustellung dieses Ereignisses wird modelliert; weder ein wartender Task
noch ein Kernel-Ereignisobjekt wird dadurch als ausgeführt behauptet. Stack
und gesicherte Register müssen nach der Callback-Rückkehr stimmen.

## Gegenprobe: Rückkehr allein bestätigt keine Daten

Eine zusätzliche Gegenprobe lässt den letzten modellierten Transfer
absichtlich aus, meldet dem nativen Wrapper aber weiterhin Erfolg. Der
Callback kehrt dabei zurück und erreicht die Completion-Meldung, obwohl
die letzten Bytes im Ziel noch das vorherige Testmuster enthalten.

Diese Gegenprobe **verletzt absichtlich den Vertrag des Lesemodells**. Sie
simuliert weder einen fachgerecht behandelten NAND-Fehler noch belegt sie
einen Firmwarefehler. Sie zeigt, warum die Prüfung Rückgabewert und Ereignis
nicht als alleinigen Nachweis einer vollständigen Übertragung verwendet.
Die echten unteren Leser haben eigene Controller-/Fehler-/Wiederholungswege,
die hier nicht ersetzt oder als geprüft ausgegeben werden.

## Weiter offen

Cachepflege, MPU-/Ausführungsrechte, physischer NAND-Zugriff, Boot und
Wiederherstellung sind weiterhin nicht qualifiziert. Auch die sieben offenen
[Referenzfälle](BUNDLE-REFERENCES.md), berechnete Zugriffe und die spätere
Lebensdauer der zusätzlichen RAM-Seite bleiben offen. Menü, Speicherung und
erfolgreiche Bildverarbeitung gehören weiterhin zum Gesamtziel.

```sh
python3 -m e120_lab.loader_completion \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --build-dir generated/loader-completion-new-build \
  --out generated/loader-completion-new.json
```

Kein Kamerazugriff, Flashen oder Export einer Updatedatei.
