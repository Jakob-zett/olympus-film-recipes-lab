# Dritter Kameralauf: Weißabgleich, Tonkurve und Farbkörnung wirken

Stand: 24.11.2026. fenykl `look-muted` `d548e8d` (Muted look mit WB und Tonkurve, Option „Grain“,
Diagnose aus). Fotos und Log lokal unter `generated/camera-runs/run6-grain/`.

## Ablauf und Log

| Zeit | Ereignis |
|---|---|
| 0,54 s | Tonkurve `0x605DF74E` FNV `18d8d9b6` = Stock; Grain „firmware checks ok“ |
| 55,6 s | Muted look = ClassicChrome: drei Farbmatrix-Basen als Kopien gespeichert (Zeile R ×1,03, Zeile B ×0,99), 12-Farben-Tabelle, „tone recipe curve“ |
| 96,8 s | Grain = Weak: Grainy-Film-Schlusskurven = Muted-Kurve, Schlüssel `0x01010068`/`0x01020068` → Muted-Deskriptor, drei Sprungwörter auf die Stubs |
| 128,9 s | Foto mit Grain Weak: Mischer-Stub 1× auf CPU0, Fixed-Chroma 5× auf CPU0 |
| 141,4 s | Grain = Strong (Gain 512) |
| 146,1 s | Foto mit Grain Strong: Mischer-Stub 1× auf CPU0 |

## Fotos

| Foto | Einstellung | Lab-Chroma Mittel | Feinstruktur (Std. Hochpass, 100 %) |
|---|---|---|---|
| PB240022 | Muted + ClassicChrome | 31,7 | 3,92 |
| PB240024 | ART Grainy Film + Grain Weak | 35,4 | 11,13 |
| PB240025 | ART Grainy Film + Grain Strong | 35,2 | 11,09 |

- **Grainy Film liefert Farbbilder mit Korn** und dem Classic-Chrome-Look (Tabelle, Tonkurve, WB).
  Weder Absturz noch Fehlermeldung.
- **Weak und Strong unterscheiden sich nicht messbar.** Der Mischer-Stub lief mit Gain 256 bzw. 512,
  das Korn bleibt gleich stark. Entweder ist Wort +112 nicht die sichtbare Kornstärke, oder die
  Mischerkonfiguration wird zwischengespeichert. Offen.
- Kleinigkeit: Der Grain-Status loggt eine Zeile mit ungültigem Formatzeiger
  (`<bad format 60db8be2 ...>`).

## Auswertung danach (Lab)

Flache Wandfläche, 256×256 bei 100 %: Weak und Strong haben **dasselbe Kornmuster**
(Hochpass-Korrelation 0,96 ohne Verschiebung), gleiche Amplitude (11,11 / 11,15) und gleiche
Helligkeit (232,3 / 231,8). Wort +112 wirkt also gar nicht auf das sichtbare Korn. Das Korn ist
pixelfein (Autokorrelation bei 1 px: 0,04) und bei gleichem Bildausschnitt deterministisch
(gecachte Textur, [GRAIN-CACHE](GRAIN-CACHE.md)).

Der Stock-Mischerblock (Emulator, Grainy Film I, Stufe `0x100`) hat außer den beiden Quellen einen
Ausgangsteil: +140 Offsets 0/128/128, +148 = 1, **+152 = 1024**. Diesen Wert schreibt der Helfer
`0x604AC945`, unser Stub ließ ihn bisher unverändert.

Die Log-Zeile `<bad format …>` kam von einem Statusaufruf mit 7 Argumenten (erlaubt: 4).
Behoben in fenykl `6e0b1c7`.

## Nächster Lauf: welches Wort ist die Kornstärke?

fenykl `8f8578f` (FENYKL.BIN `930a79ca…`, enthält auch „Next look“, siehe unten). „Grain“ hat zusätzlich Test-Stufen, die je ein
Mischerwort gegenüber Stock ändern (Emulator: 81 Fälle, nur das jeweilige Wort ändert sich):

| Stufe | +108 | +112 | +152 | Erwartung, falls dieses Wort die Stärke ist |
|---|---|---|---|---|
| Weak | Stock | 256 | Stock | (Referenz wie Lauf 3) |
| T1-g0 | Stock | 0 | Stock | kein Korn |
| T2-g2048 | Stock | 2048 | Stock | doppeltes Korn |
| T3-c512 | Stock | 1024 | 512 | halbes Korn |
| T4-c0 | Stock | 1024 | 0 | kein Korn |
| T5-c2048 | Stock | 1024 | 2048 | doppeltes Korn |
| T6-m0 | 0 | 256 | Stock | Shift-Wort der Kornquelle aus, Gain 256 wirkt |

Ablauf: gleiches Motiv vom Tisch, ART Grainy Film I, pro Stufe ein Foto. Der Mischer-Stub läuft
bei jedem Foto neu (Lauf 3: 1 Aufruf pro Foto), ein ART-Wechsel zwischen den Stufen ist nicht nötig.
Ein Bild, das schwarz, weiß oder bunt verrauscht ist, ist auch ein Ergebnis. Es ändert nur Daten
eines Fotos, nichts wird gespeichert. Sollte die Kamera hängen bleiben: Akku raus.

## Im selben Lauf: Look per Fn-Taste

fenykl `8f8578f`: Der fenykl-Eintrag in der Tastenbelegung heißt jetzt **„Next look“**
(Option „Fn button“ im Reiter Look, Standard NextLook; Screenshot nach dem nächsten Einschalten).

1. MENU › Zahnrad › Custom Menu B › Button Function › z. B. **Fn2** → „Next look“ (letzter Eintrag).
2. P-Modus, Bildmodus **Muted**, Live-Bild. Fn2 mehrmals drücken: In der Bildmitte steht 2 s lang
   der Name (Stock, ClassicChrom…, ClassicNeg, Provia, …, EternaBB, wieder Stock). Der Name hat
   höchstens 12 Zeichen, „ClassicChrome“ erscheint deshalb gekürzt.
3. Bis „Auto update“ fertig ist: nach dem Wechsel einmal Bildmodus Natural → Muted, dann ein Foto.

Im Log: `lookfn : look -> Provia: 0` pro Druck.
