# Vierter Kameralauf: Kornstärke gefunden, Fn-Taste schaltet Looks

Stand: 24.11.2026. fenykl `8f8578f` (FENYKL.BIN `930a79ca…`). Log und Fotos:
`generated/camera-runs/run7-fn-grain/` (`grain-levels.jpg`, `overview.jpg`).

## Kornstärke

Grainy Film I, pro Stufe ein Foto, Hochpass-Std. einer mittelgrauen Fläche (256×256):

| Foto | Stufe | +112 | +152 | Korn |
|---|---|---|---|---|
| PB240027 | T1 | 0 | 1024 | 1,9 (kein Korn) |
| PB240026 | Weak | 256 | 1024 | 4,7 |
| PB240033 | Strong | 512 | 1024 | 9,3 |
| PB240029–31 | T3/T4/T5 | 1024 | 512/0/2048 | 16,2–16,5 |
| PB240028 | T2 | 2048 | 1024 | 34 (Bild dunkler) |
| PB240032 | T6 (+108 = 0) | 256 | 1024 | 3,4 |

- **+112 ist die Kornstärke**, etwa linear. +152 wirkt nicht sichtbar.
- Lauf 3 maß eine fast weiße Wand: Dort schneidet die Tonkurve das Korn bei jeder Stärke gleich ab,
  daher Weak = Strong.
- Neue Stufen (fenykl nach `8f8578f`): Off, Weak 256, Strong 512, Heavy 1024 (= Grainy Film).

## Fn-Taste

„Next look“ auf Fn2 schaltet zuverlässig durch (Log `lookfn : look -> …: 0`, Menü folgt). Der Name
erschien nicht: `feature look start -8` = HUD-Pool voll. Behoben mit größerem Pool (0x18800 Bytes).
