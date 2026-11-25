# Automatische Übernahme eines neuen „Muted look“ (fenykl „Auto update“)

Stand: 24.11.2026. Probe [auto_update.py](auto_update.py), [Bericht](evidence/auto-update.json).
fenykl-Branch `look-refresh` (auf `look-muted`), Modul `sdk/projects/main/main_refresh.c`.
Stand fenykl `52cb89c` (enthält `look-muted` `d71b4cf`), FENYKL.BIN `2c998ffd…`. Sim-Tests
(46 bestanden, 2 übersprungen) und Plugin-Build grün. **Auf der Kamera noch nicht geprüft.**

## Ergebnis

Die bisherige Annahme „die Farbkonfiguration wird nur bei neuer HSL-Generation neu gebaut“
gilt für normale Standbilder **nicht**:

- Jedes Standbild baut einen neuen Bildauftrag (`0x60485cf0`, vor jedem der sieben
  Konverteraufrufe, [PRESET-CYCLE](PRESET-CYCLE.md)) mit neuem 5624-Byte-Begleitobjekt.
  Dessen zwischengespeicherter Schlüssel (+5542) wird mit `0xff 0xff 0xffff` angelegt
  (`0x60476cdd`) und passt nie. Die erste Konfiguration liest die H/S/L-Tabelle deshalb
  über das Deskriptorwort `0x60600cf8`, so wie es in diesem Moment steht.
- Die HSL-Generation (`0xa1c21644`, `0x6047b7de`) wird nur verglichen, wenn der Request einen
  Parameterblock hat (Request +960 = Job +13332, nur mit Quellenbesitzer bei Job +5228, nur bei
  Metadatenbyte +18475 == 7). Normale Aufträge haben keinen; den Zähler zu erhöhen ändert nichts.
- Nur ein **wiederverwendeter** Auftrag behält alte H/S/L-Werte. Ein Bildmoduswechsel
  Natural → Muted baut ihn neu, weil der Request-Schlüssel vom gespeicherten Schlüssel abweicht
  (Flag `0x2`) – nicht wegen einer Generation. Das Ungültigmachen von +5542 hat denselben Effekt.

Passend dazu aus [CAMERA-RUN-4](CAMERA-RUN-4.md): Die Kornstufen änderten sich von Foto zu
Foto ohne ART-Wechsel; die Mischerkonfiguration wurde also bei jedem Standbild neu gebaut.
Ein getrennter Test „Rezeptwechsel ohne Bildmoduswechsel“ fehlt noch (Kameratest unten).

## Emulatorfälle (alle grün)

| Job | Fall | Flags | H/S/L neu | Ergebnis |
|---|---|---|---|---|
| 1 | neuer Job, Stock | `0xe3ffffff` | ja | Stock |
| 1 | derselbe Job, unverändert | `0xc0000000` | nein | Cache |
| 1 | derselbe Job, Rezept A gespeichert | `0xc0000000` | nein | **alt (Stock)** |
| 1 | Generationszähler erhöht | `0xc0000000` | nein | alt – keine Wirkung |
| 1 | Bildmodus Natural | `0xc0000002` | ja | Natural |
| 1 | zurück auf Muted | `0xc0000002` | ja | Rezept A (die bisherige Umgehung) |
| 1 | Rezept B gespeichert | `0xc0000000` | nein | alt (A) |
| 1 | Begleitobjekt-Schlüssel ungültig | `0xc0000002` | ja | Rezept B |
| 2 | **neuer Job, Rezept C vorher gespeichert** | `0xe3ffffff` | ja | **Rezept C ohne Auslöser** |
| 3 | neuer Job, Stockwort zurück | `0xe3ffffff` | ja | Stock |

Zwölf statische Byteprüfungen im Bericht halten die Codestellen fest.

## Folgerung für das Plugin

Für Fotos muss keine Firmware-Zustandsänderung ausgelöst werden (keine Events, kein
Zähler, kein Dienstaufruf). Entscheidend ist nur, dass das Plugin das Rezept vor dem Foto
gespeichert hat. Bisher prüft `main_look.c` alle 500 ms (bei schnellem Wechsel plus 2 s
Ruhezeit einer Kopie). Option **„Auto update“** (Reiter Look, Standard Off):
`main_look_refresh()` merkt eine Anfrage vor; der Plugin-Task setzt Wörter und Tonkurve beim
nächsten 50-ms-Tick und loggt `refresh: look in place N ms after the change`. Es wird nichts
zusätzlich geschrieben. Andere Module (Fn-Look-Wechsel) rufen später `main_look_refresh()`.

## Grenzen

- Zusammengesetzte native Grenzen (Konstruktor, Prepare, Packer, Binder, Konfiguration,
  Cache-Sicherung); keine Aufnahmesequenz, kein ISP, keine Interrupts, kein RTOS.
- „Jedes Standbild hat einen neuen Job“ ist eine statische Inventur, kein ausgeführter
  Aufnahmeweg. Das Live-Bild (CPU2) ist nicht abgedeckt; es kann alte Farben zeigen.

## Kameratest

Kein Flashen nötig, nur `FENYKL.BIN` tauschen. Alte `FENYKL.LOG` vorher sichern.

1. Plugin aus fenykl-Branch `look-refresh` bauen (`FENYKL.BIN` `2c998ffd…`), auf die Karte.
2. Modusrad **P**, Bildmodus **Muted**, RAW+JPEG, buntes ruhiges Motiv vom Tisch.
   Reiter Look: „Auto update“ = **Off**, „Muted look“ = **Stock**. Foto 1.
3. **Ohne Bildmoduswechsel**: „Muted look“ = **Test** (alle Farben +300), Menü verlassen,
   **2 s warten**, Foto 2. Erwartet: deutlich bunter als Foto 1.
4. „Muted look“ = **ClassicChrome**, Menü verlassen, 2 s warten, Foto 3 (gedämpft).
5. „Auto update“ = **On**. „Muted look“ = **Test**, Menü verlassen, **sofort** Foto 4.
   Im Log muss `refresh: look in place … ms` stehen.
6. Gegenprobe wie bisher: Bildmodus Natural → Muted, Foto 5 (soll Foto 4 gleichen).
7. Beim Fotografieren auch aufs Live-Bild achten: zeigt es nach Schritt 3/4 den neuen Look
   erst nach einem Moduswechsel? Notieren.
8. Kamera aus, `FENYKL.LOG` und `DCIM` nach `generated/camera-runs/run7-auto-update/`.

Sind Foto 2/3 ohne Moduswechsel schon richtig, ist die Lab-Folgerung bestätigt. Bleiben sie
Stock, wird der Auftrag doch wiederverwendet; dann ist der nächste Schritt das Ungültigmachen
von Begleitobjekt +5542. Hängt die Kamera: Akku raus, „Auto update“ Off oder `FENYKL.BIN`
löschen.

## Offen

- Kamera: Schritte oben. Live-Bild (CPU2) nicht untersucht.
- Sim-Test `tests/sim/main/test_main_refresh.c`: Off wartet auf die periodische Prüfung, On setzt
  den Look einen Tick nach dem Wechsel, eine ruhende Kopie hält die Anfrage offen, Off verwirft sie.

```sh
python3 -m e120_lab.auto_update \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/auto-update.json
```
