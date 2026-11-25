# Vignette in Grainy Film: warum sie fehlt und wo man eingreifen kann

Stand 25.11.2026. Statische Analyse des exakten E-M10 II 1.4 Main (objdump `-m mn10300`,
`--adjust-vma=0x60021020`). Kamerabefund: [CAMERA-RUN-6](CAMERA-RUN-6.md) Lauf 8/9 (Vignette wirkt
in Pin Hole, nicht in Grainy Film; Korngröße wirkt).

## Kette

1. **Job-Aufbau** `0x604869EF…0x60486A4F`: Der Bildjob bekommt vier Rückrufe in Job +12160…+12172.
   Für Jobs der Art (`(8,a3)`) **1** (Standbild) ist +12172 = **`0x60488182`** (Immediate bei
   `0x60486A30`, Wort ab `0x60486A32`), für Art 0/2 `0x60498DCC` (prüft Job +5708 == 2, vermutlich
   ART-Effekt Pin-Hole).
2. `0x60488182` vergleicht den ART-Schlüssel (Job +12176) mit **`0x0101006D`, `0x0102006D`,
   `0x01010077`, `0x01020077`** (Pin Hole I/II/III) → 1, sonst 0. Grainy Film I/II
   (`0x01010068`/`0x01020068`) → 0.
3. `0x60486320…0x60486331`: Ergebnis nach **Job +12208** (Byte). Nur wenn ≠ 0 folgt Stufe 31
   (`0x6047723E` mit 31) und weitere Schritte; +12208 wird an mindestens neun Stellen gelesen
   (`0x6048A8A1`, `0x6048AE7C`, `0x6049177E`, `0x60492297`, …), u. a. Einfügen zusätzlicher
   Operationen über `0x60498DDC` (Codes `0x01000002`, `0x1050`, `0xB001`).
4. Ressourcen `0x6048A2AD`: Bit `0x2000` im Bedarfswort (Kontext +16) holt die ART-Radialmaske
   (`0x6049BD82`, Kontext +13712). Deren Kurve wählt die ID: Grainy Film (ID 6/19) →
   **`0x605D6764`**, die Kurve, die `main_vignette.c` schon schreibt. Die Firmware hat also für
   Grainy Film eine eigene Pin-Hole-Kurve (der ART-Effekt der PEN-F-Familie), nur der Standbild-Job
   der E-M10 II fragt sie für Grainy Film nie an.

## Eingriff

Es gibt kein Datenwort auf dem Weg: Der Rückruf steht als Immediate im Code (`mov 0x60488182,d0`
bei `0x60486A30`). Der Code liegt im geladenen RAM-Abschnitt `0x603F0000…0x60673000` (wie die
Muted-Tonkurve, die `main_look.c` schon schreibt). Möglich wäre:

- **Immediate umbiegen**: 4 Byte bei `0x60486A32` auf eine Plugin-Funktion, die für die Pin-Hole-
  Schlüssel 1 liefert wie bisher und zusätzlich für Grainy Film, solange „Vignette“ nicht Stock/Off
  ist; danach I-Cache ungültig machen. Stock schreibt `0x60488182` zurück. Nur RAM, nichts im Flash.
  **Bruch der bisherigen Regel „kein Codepatch“** (main_grain.c, main_look.c).
- Ungeprüft: Was die Pin-Hole-Schritte (+12208) bei einem Grainy-Schlüssel außer der Maske noch
  tun (Farbe/Kontrast von Pin Hole kommen vermutlich aus dessen eigener Farbkonfiguration, nicht von
  diesem Flag). Ein Emulator für den ganzen Bildweg fehlt; das zeigt erst die Kamera.

## Entscheidung (25.11.2026)

Nicht umgesetzt: kein Codepatch für eine Vignette, die die Fuji-Rezepte kaum brauchen. Alle Rezepte
stehen auf Vignette **Stock** (fenykl `883838f`), die Settings-Watch ist wieder entfernt (`bbfb256`).
FENYKL.BIN `25bf722a…`. Die Option „Vignette“ bleibt für ART Pin Hole nutzbar.

## Nachfrage: Macht Grainy Film selbst eine stärkere Vignette als Muted?

Messung über alle gesicherten Fotos mit ORF (104): Ecke/Mitte der linearen Helligkeit im JPEG
geteilt durch dieselbe Größe im RAW (rawpy, linear, Kamera-WB), also nur, was die Verarbeitung
hinzufügt. Herstellernotiz 0x050C (Shading Compensation) ist bei allen Fotos **0 (aus)**.

- **Gleiches Motiv, gleiche Belichtung** (Lauf 4): Muted PB240017–019 1,13 / 1,21 / 1,14, Grainy
  Film PB240020–021 1,18 / 1,18; Muted PB240022 1,26, Grainy PB240024–025 1,24 / 1,24. → Grainy Film
  fügt **keine** eigene Vignette hinzu.
- Die dunklen Ecken kommen vom Objektiv bei f/1,7 (Decke PB250100–103: Ecken im RAW 31–34 % der
  Mitte).
- Rezepte unterscheiden sich über ihre Tonkurven: Bei gemischten Motiven streut das Verhältnis stark
  (Motiv-abhängig), eine eigene Vignette je Rezept ist nicht nachweisbar. Muted ist der flachste
  Bildmodus; jede kontrastreichere Kurve lässt dieselbe Objektiv-Vignette stärker wirken.
