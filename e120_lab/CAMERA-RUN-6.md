# Sechster Kameralauf: Rezeptwechsel direkt nach dem Foto

fenykl `look-muted` `03482b1`, FENYKL.BIN `04fdb96e…` (`fenykl/out/sd-cards/3-plugin/`). Sim 55/55,
Loader akzeptiert.

## Warum

In [Lauf 5](CAMERA-RUN-5.md) trugen PB250076 und PB250077 den richtigen Namen, aber die Farben des
**nächsten** Rezepts. Die Kamera entwickelt das JPEG 0,5 bis 1,4 s nach dem Auslösen und liest
erst dann Farbtabelle, Tonkurve, Korn und Tönung. Fn2 wurde bei fast jedem Foto innerhalb dieser
Zeit gedrückt (0,46–1,9 s danach). Meist kam die Entwicklung zuvor, bei 76/77 nicht:

| Foto | Name (EXIF) | Fn2 danach | Ergebnis |
|---|---|---|---|
| 64 | Reala 100 | +0,95 s → Acros | richtig (bunt) |
| 67 | Delta 3200 | +0,64 s → Reala | richtig (grau) |
| 68 | Reala 100 | +0,74 s → Acros | richtig (bunt) |
| 76 | Reala 100 | +0,79 s → Acros | **grau** (Acros-Farben) |
| 77 | Acros 100 | +0,46 s → Stock | **bunt** (Stock-Tabelle, Korn-Umleitung noch aktiv) |

Zeitachse aus `panel 0` (Auslösen), `recipef: recipe ->`, `muted-srgb: … in copy` und den
`chroma calls`-Zählern von CPU0 (+2/+3 je Foto, bis ~1,4 s nach dem Auslösen).

## Fix

`main_still.c` liest bei jedem Tick die Belegung des PRIM-Bildpools (`fenykl_shot_cond`,
`pool_used`). Der Rohframe eines Fotos bleibt dort belegt, bis er entwickelt ist. Solange ein
Frame belegt ist und 200 ms danach, hält `main_fn.c` Fn-Drücke zurück und wendet dann alle an
(vorher wurde bei mehreren Drücken in einem Tick nur einer genommen). Nach 4 s wird trotzdem
angewendet (`press held … taken`, WARN). Im Log steht jede Belegung als
`still: photo in flight N ms (mask …)`.

Ungeprüft: dass der Frame wirklich bis nach der Farbkonfiguration belegt bleibt. Das zeigt dieser
Lauf.

## Schritte

Modusrad P, Grainy Film (Start mode), Fn2 = Next recipe, RAW+JPEG, Zimmerlicht reicht.

1. Fn2 bis **Reala 100**. Foto und **sofort** danach (unter 1 s) Fn2 drücken. Erwartet: Der Name
   **Acros 100** erscheint erst kurz nach dem Foto.
2. Foto (jetzt Acros 100) und sofort Fn2 (→ Stock).
3. Schritte 1–2 noch zweimal wiederholen, also sechs Fotos im Wechsel bunt/grau.
4. Dreimal schnell hintereinander Fn2 direkt nach einem Foto: Landet die Anzeige drei Rezepte
   weiter?
5. Ohne Foto Fn2 drücken: Erscheint der Name ohne Verzögerung wie bisher?
6. Optional aus Lauf 5 die Teile B–D (Auto update, Tönung, Vignette).

Kamera aus, Karte in den Mac. Ich prüfe: Jedes Reala-Foto bunt, jedes Acros-Foto grau, und im Log
`press held` mit passenden `photo in flight`-Zeiten. Hängt die Kamera: Akku raus, `FENYKL.BIN`
löschen.

## Ergebnis (25.11.2026, `generated/camera-runs/run10-run6/`)

**Fix bestätigt.** PB250079–087 abwechselnd Acros 100 / Reala 100, Fn2 jeweils direkt nach dem
Foto: alle Acros grau (Chroma 0,0), alle Reala bunt (94–96), Namen im EXIF passend. Im Log
`still: photo in flight 1000–1050 ms (mask 00000007 bzw. 00000001)`, danach
`Fn2 press held: a photo is in flight` → `press taken after 150–600 ms`. Ohne Foto kein Halten.
Die Vorschau braucht beim Umspringen weiterhin manchmal einen Moment (nur Anzeige).

**Neuer Befund:** Nach dem Einschalten erschien der Rezeptname nur im Sucher, auf dem Monitor erst
nach einmal Sucher und zurück. Ursache: Das Live-View-Infopanel des Monitors existiert schon,
bevor das Plugin den Erzeugungs-Slot ersetzt, und bekam deshalb nie HUD-Widgets (`hud creates 0
made 0` beim Start in Lauf 5). Fix fenykl `5d7a553`: Bis zum ersten eigenen Erzeugen bekommt das
beim Start sichtbare Infopanel (Klasse `0x60C9801C`) beim ersten HUD-Ereignis einmal seine Widgets;
Zähler `adopts` im Status. Gilt für alle HUD-Anzeigen. FENYKL.BIN `37e45b0d…`, Sim 57/57.

**Lauf 7 (kurz):** Kamera mit Monitor einschalten (nicht durch den Sucher schauen): Erscheint der
Rezeptname sofort kurz auf dem Monitor? Im Log muss `adopts 1` stehen.

**Lauf 7 Ergebnis (25.11.2026):** Name erscheint beim Einschalten auf dem Monitor (Rückmeldung, Log nicht ausgelesen).

## Lauf 8: Tönung und Vignette (25.11.2026, `generated/camera-runs/run11-tint-vignette/`)

PB250090–112, Einstellungen je Foto aus dem Log (Zeitachse `panel 0`, `(was …)`-Zeilen).
Start: `adopts 1` (Name auf dem Monitor beim Einschalten bestätigt).

**Tönung** (Superia 400 / ClassicNeg, Grain Strong; neutrale Bildbereiche, Chroma < 25, CIELAB):

| Foto | Tint | Schatten L 15–35 a / b | Lichter L 80–100 a / b |
|---|---|---|---|
| 95 | Off | 2,6 / 8,5 | −1,3 / 12,3 |
| 96, 99 | Look | 0,3–0,5 / 8,2–9,0 | 0,2–0,4 / 11,8–13,9 |
| 97, 98 | Test | −0,1–0,3 / −1,0 bis −3,1 | −1,4–0,4 / 16,2–17,0 |

Test: Schatten um ~10 b* blauer, Lichter ~4–5 b* wärmer → Mechanismus wirkt. Look: dezent
(Schatten etwas weniger rot), wie vom Modell vorgesehen.

**Vignette:** In **Grainy Film ohne Wirkung**: Ecke/Mitte 0,35–0,38 bei Off (100, 102) und Heavy
(101, 103) gleich. In **Pin Hole** wirkt sie: Heavy 0,02–0,03 (105, 106, 109) gegen Stock 0,07–0,10
(107, 108). Folge: Das Vignetten-Feld der Rezepte (Soft/Strong) tut im Filmmodus nichts. Die
Option schreibt die ART-Kurven `0x605D64E4…`; Grainy Film (ID 6/19) nutzt laut
[MONO-VIGNETTE](MONO-VIGNETTE.md) die Radialtabelle `0x605D6764`, die das Modul nicht anfasst.

Nebenbefund: In Pin Hole steht trotzdem `fenykl: RealaAce` im EXIF, obwohl der Look dort nicht wirkt.

## Lauf 9: Pin-Hole-Effekt bei Grainy Film (vorbereitet)

Lauf 8b (`run12-pinhole-effect`, PB250113–117): Herstellernotiz (Olympus CameraSettings 0x0529
ArtFilter, 0x052F ArtFilterEffect) zeigt 113–115 = **Pin Hole** (5; Vignette Stock 0,09 / Off 0,41 /
Heavy 0,03 Ecke/Mitte) und 116–117 = Grainy Film (6) **ohne** Pin-Hole-Effekt (nur die eigenen
Einträge 0x8060/0x8070). Grainy Film + Pin-Hole-Effekt ist also noch ungeprüft.

fenykl `8a684f3`, FENYKL.BIN `2a83b5f8…`: Start mode loggt einmal pro Sekunde die Settings 111 und
den 19er-Block der Bildmodus-Auffrischung ([EDIT-REFRESH](EDIT-REFRESH.md)): `start: setting N = V`
beim Start, danach `setting N: alt -> neu`. Ziel: die Setting-Nummer des ART-Effekts finden, damit
das Plugin ihn in P selbst setzen kann.

Schritte (weiße Wand/Decke, jeweils 2 s warten nach einer Änderung):
1. Modusrad **ART**, **Grainy Film I** wählen, dann den **Effekt Pin-Hole** (ART-Menü, nach dem
   Filter die Effektliste). Foto mit Vignette **Off**, Foto mit Vignette **Heavy**.
2. Effekt wieder **aus**. Modusrad zurück auf **P**.
3. Falls in P beim Bildmodus Grainy Film ein Effekt wählbar ist: dort ebenfalls Pin-Hole, Foto mit
   Off und Heavy, danach Effekt aus.

## Lauf 9: Ergebnis (`generated/camera-runs/run13-pinhole-grainy/`)

PB250118–121 sind laut Herstellernotiz wieder **Pin Hole** (ArtFilter 5, Effektliste leer), nicht
Grainy Film mit Effekt. Vignette Off 0,49 / 0,40, Heavy 0,03 / 0,03 (Ecke/Mitte): in Pin Hole
weiter bestätigt. Settings-Watch: nur 111 (12 → 7 → 13 …) und 362 (Variante) ändern sich; kein
Effekt-Setting unter den 19 beobachteten. **Grainy Film + Pin-Hole-Effekt bleibt ungeprüft.**

## Korngröße wirkt (aus Lauf 5, `run9-run5`)

Hochpass-Rest (Gauß σ 6) auf der ruhigsten 256²-Kachel, normierte Autokorrelation bei Versatz 1/2 px:

| Foto | Rezept | Korn / Größe | Std | AK 1 | AK 2 |
|---|---|---|---|---|---|
| 58 | Portra 400 | Strong / Off | 9,2 | 0,00 | 0,01 |
| 56 | Kodachrome64 | Weak / Off | 4,5 | 0,06 | 0,04 |
| 57, 60 | Leiter, Portra 160 | Weak / x1,5 | 2,1–4,3 | 0,49–0,56 | −0,06–0,05 |
| 59, 62, 66 | Superia 400, Tri-X | Strong / x2 | 5,0–9,6 | 0,66–0,67 | 0,10–0,13 |
| 63, 67 | Delta 3200 | Heavy / x3 | 11,5–12,1 | 0,83 | 0,45–0,46 |
| 69 | Stock | stock | 20,4 | 0,00 | 0,01 |

Ohne Größenänderung ist das Korn pixelfein (AK 1 ≈ 0); x1,5 / x2 / x3 machen es schrittweise gröber.
Stärke (Std) folgt der Kornstufe. Log: `grainsi: factor 2731/2048/1365 / 4096`, `textures scaled`.
