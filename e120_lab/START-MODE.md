# Filmmodus direkt nach dem Einschalten (fenykl „Start mode“)

Stand: 25.11.2026. Probe [start_mode.py](start_mode.py) (baut auf [mode_capture.py](mode_capture.py)
auf), [Bericht](evidence/start-mode.json). fenykl-Branch `start-mode` (`cae569b`, auf `look-muted`
`3674705`), Modul `sdk/projects/main/main_startmode.c`, FENYKL.BIN `d30b07e7…`.
Sim-Tests (51 bestanden, 2 übersprungen; ganze Suite 329/14) und Plugin-Build grün.
**Auf der Kamera noch nicht geprüft.**

## Was die Option tut

„Start mode“ im Reiter Look, Werte **Off** (Standard) und **FilmMode**. Mit FilmMode einmal pro
Einschalten:

1. Warten, bis das Live-Bild 1 s ununterbrochen zu sehen ist (höchstens 60 s, sonst nichts).
2. Moduswahlrad lesen. Nur bei **P, A, S, M** geht es weiter; ART, SCN, iAUTO, Film und
   Photo Story bleiben unberührt.
3. Bildmodus lesen. Ist er nicht schon Grainy Film I oder II, wird er auf **ART Grainy Film I**
   gesetzt und zurückgelesen.
4. Steht „Grain“ auf **Off**, wird es auf die Kornstufe des Rezepts zum aktuellen „Muted look“
   gesetzt (erstes Rezept in `act_recipe.c` mit diesem Look), sonst auf **None**. Damit ist das
   Bild farbig und nicht das Stock-Schwarzweiß von Grainy Film. Eine selbst gewählte Kornstufe
   bleibt.
5. Alles wird geloggt (`start  : dial 1, picture mode 1 -> 12 (read back 12)`,
   `start  : grain Off -> Weak: 0`); der Status steht alle 30 s im Log.

Danach nie wieder in diesem Betrieb: Was der Nutzer später ändert, bleibt. Wird „Start mode“
erst nach dem Einschalten auf FilmMode gestellt, wirkt es beim nächsten Einschalten.

## Wie der Bildmodus gesetzt wird

Über den öffentlichen Setting-Schreibweg der Firmware, `0x6029c270(111, 12)` (Setting 111 = 0x6F
= Bildmodus, öffentlicher Wert 12 → Rohwert 104 → Schlüssel `0x01010068`), gelesen mit
`0x6029c1ef(111)`. In fenykl als Body-Capability `pmode` (`fenykl_pmode_set/get`,
`fenykl_dial`) mit den Firmware-Einträgen `setting_set`/`setting_get`.

Der Setter (statisch und im Emulator):

- bildet den Wert über die xlat-Tabelle auf eine Zeile ab und schreibt die Member-Properties
  (`0x6029cae5`), unter Semaphore 100 und Memory-Manager-Ausschluss;
- ruft den Hook des Settings (+0x18, `0x602a0cd6`): modusabhängiger Abgleich `0x602a3dff` und
  **`api_rec_Notify_Rec_Mode_Change`** (`0x602dc2a3` → `0x604f9b9d`), also die Benachrichtigung
  der Bildverarbeitung;
- ruft die beiden Änderungs-Listener (`0x6029d496`): `0x6029a059` loggt nur; `0x6071bc7a` reiht
  nur eine feste Liste von IDs (ohne 111) unter Sperre in eine Warteschlange und postet an seinen
  Task. Keiner der beiden setzt den GUI-Task voraus.

**Aufrufkontext:** der fenykl-Plugin-Task auf CPU0. Die Setting-Schicht läuft im Task des
Aufrufers (Menü: GUI-Task) und schützt sich selbst mit ihrer Semaphore; das Super-Control-Panel
ändert den Bildmodus genauso bei laufendem Live-Bild. Kein Hook, kein ISR, kein Event nötig.

## Emulatorfälle (alle grün)

| Fall | Ergebnis |
|---|---|
| Einschalten in Natural | 1 → 12, Rücklesen 12, erreicht `0x602a0cd6`, `0x602dc2a3`, `0x604f9b9d`, `0x6029d496`; danach erfasste Aufnahme: Rohwert 104, Schlüssel `0x01010068` |
| Einschalten in Grainy Film I | nichts geschrieben |
| Einschalten in Grainy Film II | nichts geschrieben, II bleibt |
| derselbe Wert nochmal (12 → 12) | alle Hooks laufen erneut, **keine Daten ändern sich** (außer dem Scratch-Ring der Compound-Lesepuffer `0x61862b48`) |
| Kontrolle zurück auf Natural | Schlüssel `0x2` |

Gespeicherte und ACTIVE-Bänke bleiben in allen Fällen bytegleich.

## Ist „Bildmodus setzen“ ein Refresh? (Frage 2)

**Nein.** Derselbe Wert ändert keine Daten. Ein zwischengespeicherter Farbaufbau wird nur neu
gebaut, wenn sich der Verarbeitungsschlüssel unterscheidet ([AUTO-UPDATE](AUTO-UPDATE.md)), und
das geschieht nur bei einem echten Moduswechsel. Ein Umschalten auf einen anderen Modus und
zurück wäre ein Refresh, aber ein Foto dazwischen hätte den falschen Modus, und das Live-Bild
springt sichtbar. `main_refresh` nutzt es deshalb nicht. Für Standbilder ist ohnehin kein Refresh
nötig (jedes Foto baut einen neuen Auftrag).

## Grenzen

- Semaphore 100 und Memory-Ausschluss sind die vorhandenen, eng geprüften Modelle; echte
  Nebenläufigkeit mit dem GUI-Task, RTOS, GUI, Live-Bild und Bildschirmneuaufbau laufen nicht mit.
- Ob die Anzeige (Bildmodus-Symbol, Live-Bild) sofort umschaltet, zeigt erst die Kamera.
- Die Erfassung ist der Metadaten-Ausschnitt aus mode_capture, kein ganzes Foto.

## Kameratest

Kein Flashen nötig, nur `FENYKL.BIN` tauschen (fenykl-Branch `start-mode`, `d30b07e7…`).
Alte `FENYKL.LOG` sichern.

1. Kamera an, Modusrad **P**, Bildmodus **Natural**. Reiter Look: „Start mode“ = **FilmMode**,
   „Grain“ = **Off**, „Muted look“ = ClassicChrome. Kamera aus.
2. Kamera an, **nichts anfassen**, 3 s warten. Erwartet: Bildmodus zeigt ART Grainy Film I
   (Symbol/Live-Control), Live-Bild farbig mit Korn. Foto 1.
3. Menü Look: „Grain“ steht jetzt auf **Weak** (erstes Rezept mit ClassicChrome: Kodachrome64).
4. Bildmodus auf **Natural**, Foto 2 (muss Natural sein: die Option greift nicht nach).
5. Kamera aus und an: wieder Grainy Film I nach ca. 1 s. Foto 3.
6. Modusrad auf **ART** (beliebiger Filter), aus und an: es darf **nichts** passieren. Ebenso auf
   **SCN**. Zurück auf P.
7. „Start mode“ = **Off**, Bildmodus Natural, aus und an: bleibt Natural.
8. Kamera aus, `FENYKL.LOG` und `DCIM` nach `generated/camera-runs/run8-start-mode/`.

Im Log pro Einschalten eine `start`-Zeile mit Wahlrad, altem und neuem Bildmodus. Achten auf:
Zeigt das Live-Bild nach Schritt 2 sofort Grainy Film, oder erst nach einer Bedienung? Hängt die
Kamera: Akku raus, „Start mode“ auf Off oder `FENYKL.BIN` löschen.

```sh
python3 -m e120_lab.start_mode \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/start-mode.json
```
