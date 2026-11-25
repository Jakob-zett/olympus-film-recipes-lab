# Filmrezepte per Fn-Taste

Ein Druck auf die Fn-Taste setzt ein komplettes Filmrezept im Fuji-Stil: **Muted look**, **Grain**,
**Grain size**, **Tint** und **Vignette** auf einmal. Der Name erscheint 2 s im Live-View (dieselbe
Namensbox wie bei „Next look“). Bisher stellte die Fn-Aktion „Next look“ nur „Muted look“ weiter.

fenykl-Branch `film-recipes` (von `look-muted` 3ed9a77), Commit `64c5573`:
`sdk/projects/main/act_recipe.c` (Tabelle und Aktion), `act_look.c` (Namensbox `act_look_show` jetzt
geteilt), dritter Wert **NextRecipe** der Option „Fn button“ (`main_fn.c`), Sim-Test
`tests/sim/main/test_act_recipe.c`. Sim 50 bestanden / 2 übersprungen, Plugin baut, Loader
akzeptiert. **Noch nicht auf der Kamera getestet.**

## Ein Modus für alles

Alle Rezepte gelten im **Bildmodus ART Grainy Film I** (oder II). Man stellt ihn **einmal** ein, am
besten in P/A/S/M über das Bildmodus-Menü: Dort stehen die ART-Filter mit in der Liste (Einstellung 111,
Wert 12 → Schlüssel `0x01010068`, [MODE-CAPTURE](MODE-CAPTURE.md)). Danach muss man nicht mehr
zwischen P und ART wechseln. Belichtung (A/S/M) bleibt frei.

Jedes Rezept außer „Stock“ schaltet den Farbträger ein: **Grain None** = Farbbild ohne Korn
(Kameralauf 4: Mischer-Gain 0 → kein Korn), Weak/Strong/Heavy mit Korn. „Stock“ setzt alles zurück
(Grain Off: Grainy Film ist wieder Schwarzweiß). Im Bildmodus Muted wirkt weiterhin nur der Look.
Geändert in fenykl `bdbd711` (vorher: Namen mit „ ART“/„ P“).

## Die Rezepte

Eigene Namen. Als Vorbild dienten beliebte Community-Rezepte (z. B. Fuji X Weekly: Kodachrome 64,
Reggie's Portra / Portra 400, Superia, Tri-X 400, Eterna-Bleach-Bypass-Rezepte). Abgebildet wird
nur, was wir haben: Filmsimulation → Look, Fuji-Korn Weak/Strong → Grain, Korngröße Small → Off und
Large → x1.5/x2. Weißabgleich-Shift, Highlight/Shadow, Color Chrome und Clarity gibt es hier nicht.
Sie stecken teilweise schon im angepassten Look.

| # | HUD-Name | Modus | Muted look | Grain | Grain size | Tint | Vignette | Vorbild / Idee |
|---|---|---|---|---|---|---|---|---|
| 0 | Stock | beide | Stock | Off | Off | Off | Stock | alles zurück |
| 1 | Chrome64 | Grainy Film | ClassicChrome | Weak | Off | Look | Soft | Kodachrome-64-Dia, feines Korn |
| 2 | Warm400 | Grainy Film | ClassicChrome | Strong | Off | Look | Stock | Portra-400-Stil auf Classic Chrome (Platz 1 der Community) |
| 3 | Street | Grainy Film | ClassicNeg | Strong | x2 | Look | Stock | Superia-Negativ, grobes Korn |
| 4 | Skin160 | Grainy Film | ProNegStd | Weak | x1.5 | Look | Stock | weiches Porträt-Negativ (Portra 160) |
| 5 | Vivid50 | Grainy Film | Velvia | Weak | Off | Look | Stock | Velvia-50-Landschaft |
| 6 | Cine800 | Grainy Film | Eterna | Strong | x2 | Look | Soft | Kinofilm, Nacht (CineStill 800T, ohne Kunstlicht-WB) |
| 7 | Bypass | Grainy Film | EternaBB | Weak | x1.5 | Look | Strong | Bleichbadüberbrückung, hart und entsättigt |
| 8 | Push400 | Grainy Film | AcrosYe | Strong | x2 | Off | Soft | Tri-X 400, gepusht |
| 9 | Grit3200 | Grainy Film | AcrosR | Heavy | x3 | Off | Strong | Delta/T-Max 3200, sehr grob |
| 10 | Daily | Grainy Film | RealaAce | None | Off | Look | Stock | sauberer Alltag (Reala) |
| 11 | Silver | Grainy Film | Acros | None | Off | Off | Stock | sauberes Schwarzweiß (Acros 100) |

Die Werte sind Indizes in die Namenslisten der Optionen (`main_look.c` mit `LOOK_FUJI_NAMES`,
`main_grain.c`, `main_grain_size.c`, `main_tint.c`, `main_vignette.c`). Bei den Mono-Looks bleibt Tint
Off, damit das Grau neutral bleibt. Ändern: Tabelle `act_recipes[]` in `act_recipe.c`. Der Sim-Test
prüft die Regeln: Name ≤ 12 Zeichen, Farbträger bei jedem Rezept außer Stock an, kein Rezept doppelt.

**Vorbehalte**

- **Vignette:** Welche Bilder die Vignettenkurven benutzen, ist noch nicht belegt. Stock-Grainy-Film
  hat praktisch keine Vignette ([MONO-VIGNETTE](MONO-VIGNETTE.md) Teil B, Lauf 5 Teil E). Soft und
  Strong wirken also vielleicht gar nicht. Daily und Silver lassen die Vignette auf
  Stock.
- **Erst nach Neuaufbau:** Korngröße und Tint greifen erst, wenn die Kamera Textur bzw. Kurven neu
  aufbaut. Nach einem Rezeptwechsel also **Bildmodus einmal weg und zurück auf Grainy Film**. Der Look
  kommt mit **Auto update = On** von selbst ([AUTO-UPDATE](AUTO-UPDATE.md)), sonst über einen
  Bildmoduswechsel.
- **Reihenfolge:** Look, Grain, Grain size, Tint, Vignette. Tint liest Grain, und Grain übernimmt die
  Tonkurve des Looks.
- **Weiterschalten:** Es geht vom Rezept weiter, das die fünf Optionen gerade enthalten. Nach dem
  Einschalten geht es also beim gespeicherten Rezept weiter. Wurde eine Option von Hand geändert,
  geht es beim zuletzt gesetzten Rezept weiter, sonst bei Rezept 1.
- **Andere Look-Reihenfolge:** Erzeugt die Rezept-Kalibrierung `look_recipes.h` mit einer anderen
  Reihenfolge, steht dort, wo das Rezept einen Look erwartet, ein anderer Name. Das Rezept lässt den
  Look dann unverändert und schreibt eine Warnung ins Log („look N is not …, kept“). Die anderen vier
  Optionen setzt es trotzdem.

## Kameratest

Siehe [CAMERA-RUN-5](CAMERA-RUN-5.md), Teil A.
