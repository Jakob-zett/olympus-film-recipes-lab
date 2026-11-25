# Fünfter Kameralauf: alles in einem Modus

Neu: [START-MODE](START-MODE.md) (Filmmodus beim Einschalten), [EXIF-RECIPE](EXIF-RECIPE.md) (Rezeptname im Foto).

fenykl `look-muted` `badefcb`, FENYKL.BIN `308810f7…` (`fenykl/out/sd-cards/3-plugin/`). Enthält
Auto update, Grain size, Vignette, Tint, fünf Mono-Looks, Film-Rezepte per Fn und die Korn-Stufe
**None** (Farbträger ohne Korn). Sim 54/54, Loader akzeptiert. Einzelheiten: [FILM-RECIPES](FILM-RECIPES.md),
[AUTO-UPDATE](AUTO-UPDATE.md), [GRAIN-SIZE](GRAIN-SIZE.md), [MONO-VIGNETTE](MONO-VIGNETTE.md),
[TONE-TINT](TONE-TINT.md).

Ziel: Alles läuft im **Bildmodus Grainy Film** in **P/A/S/M**, ohne Wechsel zum ART-Modusrad.
Gleiches ruhiges, buntes Motiv vom Tisch, RAW+JPEG, pro Schritt ein Foto. Hängt die Kamera: Akku raus,
`FENYKL.BIN` löschen.

**Vorbereitung**
1. Reiter Look: **Fn button = NextRecipe**, **Auto update = On**, **Start mode = FilmMode**,
   **Name in EXIF = On**, Grain diag Off. Bildmodus vorher absichtlich auf **Natural** lassen.
2. Modusrad **P**. Kamera aus und an: „Fn button“ gilt erst ab dem nächsten Einschalten, vorher
   heißt der Eintrag in der Tastenbelegung noch „Next look“.
3. Erwartet: Nach etwa 1 s stellt sich der Bildmodus von selbst auf **Grainy Film I**
   (Bildmodus-Anzeige prüfen), und das Bild ist farbig. Klappt das nicht: Bildmodus von Hand auf
   ART Grainy Film I und melden.
3b. Jetzt Fn2 in der Tastenbelegung auf **Next recipe** legen (steht an der Stelle von „Next look“).

**A. Film-Rezepte in Grainy Film (P)**
4. Nach dem Einschalten: Erscheint oben im Bild kurz der Name des eingestellten Rezepts
   („Recipe name“ = Brief, Reiter HUD)? Fn2 drücken: erscheint der nächste Name? Foto.
4b. Reiter HUD: „Recipe name“ = **Always** → bleibt der Name stehen? Danach wieder Brief.
5. Fn2 bis **Reala 100**, Foto: Farbe **ohne** Korn.
6. Fn2 bis **Acros 100**, Foto: grau ohne Korn. Werden die Farben kräftiger statt grau: sofort melden.
7. Fn2 bis **Superia 400**, Bildmodus einmal weg und zurück auf Grainy Film I, Foto: Farbe, gröberes Korn (×2).
8. Fn2 bis **Delta 3200**, ebenso, Foto: Schwarzweiß, sehr grobes Korn.
9. Fn2 bis **Saul Leiter**, Bildmodus weg und zurück, Foto: ruhig, warm, Rot leuchtet.
9b. Fn2 bis **Stock**, Foto: normales Schwarzweiß-Grainy-Film.

**B. Auto update ohne Moduswechsel** (Fn button bleibt NextRecipe)
10. Fn2 bis **Kodachrome64**, Bildmodus nicht wechseln, 2 s warten, Foto.
11. Fn2 bis **Velvia 50**, sofort Foto: sieht es anders aus als 10 (kräftiger)?

**C. Tönung** (Reiter Look von Hand: Muted look = ClassicNeg, Grain = Weak, Grain size = Off)
12. Tint **Off**, Foto. 13. Tint **Test**, Bildmodus weg und zurück, Foto (Schatten bläulich, Lichter
    orange?). 14. Tint **Look**, ebenso, Foto.

**D. Vignette** (ART **Pin Hole I** als Bildmodus, helle gleichmäßige Fläche)
15. Vignette **Stock**, Foto. 16. **Off**, Bildmodus weg und zurück, Foto. 17. **Heavy**, ebenso, Foto.

Nach dem Lauf prüfe ich im EXIF jedes Fotos das Feld Artist („fenykl: …“).

Zum Schluss: Fn2 bis **Stock**, Vignette Stock. Kamera aus, Karte in den Mac.

## Ergebnis (25.11.2026, Zimmerlicht, `generated/camera-runs/run9-run5/`)

24 Fotos PB250055–078, Log mit drei Starts (build `998e4727`). Keine Fehler im Log, nur die bekannte
Warnung `nested entry`.

- **Start mode:** geht. Erster Start `picture mode 2 -> 12 (read back 12)`, danach `already Grainy Film`;
  die Kamera zeigt in P „ART 5“.
- **Fn2 = Next recipe:** geht nach Neustart (`installed "Next recipe" as 3bf`), 39 Drücke ohne Fehler.
  Vor dem Neustart heißt der Eintrag noch „Next look“ (Anleitung korrigiert).
- **Name im Sucher:** `feature look start 0`, kein `name not drawn`.
- **EXIF Artist:** in allen 24 Fotos, z. B. `fenykl: Portra 400 (ClassicChrome)`.
- **Mono-Looks:** Tri-X, Delta, Acros, Stock exakt grau (Chroma 0,0); Acros 100 wird nicht bunt.
- **Korn:** Reala/Acros ohne Korn (HF 1,8–4,5), Delta 3200 am gröbsten (16–20), Stock 25.
- **Fehler, Bild hinkt ein Rezept hinterher:** PB250076 (Reala, 4,6 s nach dem Wechsel) ist grau,
  PB250077 (Acros, 4,1 s danach) bunt. Beide haben die Farbtabelle des vorigen Rezepts (Kopie 1
  bzw. 0), obwohl `refresh: look in place` gemeldet war. Dieselbe Folge um 121–125 s war richtig.
  Vorher Delta 3200 nur 2,5 s lang gewählt.
- **Schnelles Durchschalten:** Die Vorschau braucht bis 2 s (`look in place 2000 ms`), das Log-Feld
  `exif: Artist` zeigte währenddessen zeitweise einen alten Namen (z. B. Portra 160 bei Kodachrome64).
  Die Fotos selbst tragen die richtigen Namen.
- Teile B–D (Auto update gezielt, Tönung, Vignette) nicht gemacht.
