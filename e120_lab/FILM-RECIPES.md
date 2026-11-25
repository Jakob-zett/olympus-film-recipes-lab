# Filmrezepte per Fn-Taste

Ein Druck auf die Fn-Taste setzt ein komplettes Filmrezept im Fuji-Stil: **Muted look**, **Grain**,
**Grain size**, **Tint** und **Vignette** auf einmal. Der Name erscheint 2 s im Live-View (dieselbe
Namensbox wie bei „Next look“). Bisher stellte die Fn-Aktion „Next look“ nur „Muted look“ weiter.

fenykl-Branch `film-recipes` (von `look-muted` 3ed9a77), Commit `64c5573`:
`sdk/projects/main/act_recipe.c` (Tabelle und Aktion), `act_look.c` (Namensbox `act_look_show` jetzt
geteilt), dritter Wert **NextRecipe** der Option „Fn button“ (`main_fn.c`), Sim-Test
`tests/sim/main/test_act_recipe.c`. Sim 50 bestanden / 2 übersprungen, Plugin baut, Loader
akzeptiert. **Noch nicht auf der Kamera getestet.**

## Welcher Modus?

Grain, Grain size und Tint wirken nur im **ART-Filter Grainy Film** (I oder II), der dafür zum
Farbträger umgebaut ist ([GRAIN-PLUGIN](GRAIN-PLUGIN.md), [GRAIN-SIZE](GRAIN-SIZE.md),
[TONE-TINT](TONE-TINT.md)). In P/A/S/M mit Bildmodus **Muted** wirkt nur der Look. Deshalb steht der
Modus im Namen:

- **„… ART“**: ART **Grainy Film I** (oder II). Dort wirkt das ganze Rezept. In P/Muted gibt es nur
  die Farben des Looks, ohne Korn.
- **„… P“**: P/A/S/M, Bildmodus **Muted**. Ohne Korn (Grain Off). In Grainy Film wäre das ein normales
  Schwarzweiß-Grainy-Film, also nicht dafür gedacht.
- **„Stock“**: setzt alle fünf Optionen zurück (Look Stock, Grain Off, Grain size Off, Tint Off,
  Vignette Stock).

## Die Rezepte

Eigene Namen. Als Vorbild dienten beliebte Community-Rezepte (z. B. Fuji X Weekly: Kodachrome 64,
Reggie's Portra / Portra 400, Superia, Tri-X 400, Eterna-Bleach-Bypass-Rezepte). Abgebildet wird
nur, was wir haben: Filmsimulation → Look, Fuji-Korn Weak/Strong → Grain, Korngröße Small → Off und
Large → x1.5/x2. Weißabgleich-Shift, Highlight/Shadow, Color Chrome und Clarity gibt es hier nicht.
Sie stecken teilweise schon im angepassten Look.

| # | HUD-Name | Modus | Muted look | Grain | Grain size | Tint | Vignette | Vorbild / Idee |
|---|---|---|---|---|---|---|---|---|
| 0 | Stock | beide | Stock | Off | Off | Off | Stock | alles zurück |
| 1 | Chrome64 ART | ART | ClassicChrome | Weak | Off | Look | Soft | Kodachrome-64-Dia, feines Korn |
| 2 | Warm400 ART | ART | ClassicChrome | Strong | Off | Look | Stock | Portra-400-Stil auf Classic Chrome (Platz 1 der Community) |
| 3 | Street ART | ART | ClassicNeg | Strong | x2 | Look | Stock | Superia-Negativ, grobes Korn |
| 4 | Skin160 ART | ART | ProNegStd | Weak | x1.5 | Look | Stock | weiches Porträt-Negativ (Portra 160) |
| 5 | Vivid50 ART | ART | Velvia | Weak | Off | Look | Stock | Velvia-50-Landschaft |
| 6 | Cine800 ART | ART | Eterna | Strong | x2 | Look | Soft | Kinofilm, Nacht (CineStill 800T, ohne Kunstlicht-WB) |
| 7 | Bypass ART | ART | EternaBB | Weak | x1.5 | Look | Strong | Bleichbadüberbrückung, hart und entsättigt |
| 8 | Push400 ART | ART | AcrosYe | Strong | x2 | Off | Soft | Tri-X 400, gepusht |
| 9 | Grit3200 ART | ART | AcrosR | Heavy | x3 | Off | Strong | Delta/T-Max 3200, sehr grob |
| 10 | Daily P | P | RealaAce | Off | Off | Off | Stock | sauberer Alltag (Reala) |
| 11 | Silver P | P | Acros | Off | Off | Off | Stock | sauberes Schwarzweiß (Acros 100) |

Die Werte sind Indizes in die Namenslisten der Optionen (`main_look.c` mit `LOOK_FUJI_NAMES`,
`main_grain.c`, `main_grain_size.c`, `main_tint.c`, `main_vignette.c`). Bei den Mono-Looks bleibt Tint
Off, damit das Grau neutral bleibt. Ändern: Tabelle `act_recipes[]` in `act_recipe.c`. Der Sim-Test
prüft die Regeln: Name ≤ 12 Zeichen, „ ART“ genau mit Korn, „ P“ ohne, kein Rezept doppelt.

**Vorbehalte**

- **Vignette:** Welche Bilder die Vignettenkurven benutzen, ist noch nicht belegt. Stock-Grainy-Film
  hat praktisch keine Vignette ([MONO-VIGNETTE](MONO-VIGNETTE.md) Teil B, Lauf 5 Teil E). Soft und
  Strong in den ART-Rezepten wirken also vielleicht gar nicht. Die P-Rezepte lassen die Vignette auf
  Stock.
- **Erst nach Neuaufbau:** Korngröße und Tint greifen erst, wenn die Kamera Textur bzw. Kurven neu
  aufbaut. Nach einem Rezeptwechsel im ART-Modus also **ART-Filter einmal weg und zurück**. Der Look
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

Vorbereitung: Plugin aus `film-recipes` auf die Karte. Reiter Look: **Fn button = NextRecipe**,
**Auto update = On**, Grain diag Off. Kamera aus und wieder an, denn die Fn-Belegung gilt erst nach dem
Neustart. Im Menü der Tastenfunktionen Fn2 auf **Next recipe** legen. Gleiches ruhiges, buntes Motiv,
RAW+JPEG. Hängt die Kamera: Akku raus, `FENYKL.BIN` löschen.

**A. Anzeige und Weiterschalten** (P, Bildmodus Muted)
1. Fn2 drücken: Erscheint **Chrome64 ART** (oder der nächste Name) 2 s in der Bildmitte?
2. Elfmal weiterdrücken: Kommen alle Namen der Tabelle nacheinander und dann wieder **Stock**?
3. Bei einem Rezept anhalten, Menü Reiter Look öffnen: Stehen alle fünf Optionen wie in der Tabelle?

**B. P-Rezepte** (P, Muted)
4. Fn2 bis **Daily P**, 2 s warten, Foto. 5. **Silver P**, Foto: grau erwartet.
6. Fn2 bis **Chrome64 ART**, Foto: nur Farben, kein Korn (Gegenprobe).

**C. ART-Rezepte** (ART **Grainy Film I**)
7. Fn2 bis **Chrome64 ART**, ART-Filter einmal weg und zurück, Foto: Farbe mit feinem Korn.
8. **Street ART**, ebenso, Foto: gröberes Korn als in 7.
9. **Push400 ART**, ebenso, Foto: Schwarzweiß, grobes Korn.
10. **Grit3200 ART**, ebenso, Foto: sehr grobes, kräftiges Korn.
11. **Silver P** in Grainy Film, ebenso, Foto: erwartet normales Stock-Grainy-Film.

**D. Neustart**
12. Bei **Cine800 ART** die Kamera aus und an, Reiter Look prüfen: Steht noch Cine800? Fn2: Kommt
    **Bypass ART**?

Zum Schluss: Fn2 bis **Stock** und Fn button wieder auf NextLook, falls gewünscht. Kamera aus, Karte
in den Mac. Bitte `FENYKL.LOG` mitnehmen. Die Zeilen von `recipefn` zeigen jedes gesetzte Rezept und
abgelehnte Optionen.
