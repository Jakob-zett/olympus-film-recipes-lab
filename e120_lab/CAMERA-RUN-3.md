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
