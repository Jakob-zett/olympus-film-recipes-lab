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
