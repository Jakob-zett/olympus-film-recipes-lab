# E120: native Quell-/Zielreservierung bis zum Pixelauftrag

[Probe](grain_native_buffers.py), [Ergebnisse](evidence/grain-native-buffers.json).

Der originale Textur-Builder läuft jetzt ohne erfundene Allokationszeiger
von der Quellreservierung über das Einlesen der Originaltextur und die
Zielreservierung bis zum ersten Pixelauftrag. Die Sperrmechanik und der
Dateibyte-Transfer bleiben ausdrücklich modelliert. Die Pixelverarbeitung
und ihre Fertigstellung werden nicht ausgeführt oder als erfolgreich ersetzt.

## Geprüfte Kette

- Der native Allocator reserviert den Quellbereich mit `0x240400` Bytes.
- Die originale Resource-Abfrage fordert die 1536×1536 Texturbytes von
  `0x43160800` an. Das Transfermodell liefert genau diese geprüften Bytes
  an den vom Allocator gewählten Zeiger. Ihr Hash bleibt anschließend gleich.
- Der Builder berechnet den Zielbedarf und erhält auch dessen Zeiger vom
  nativen Allocator. Beide belegten Blockbereiche müssen disjunkt sein.
- Der erzeugte 624-Byte-Request hat Kind 3 und Stufe `0xf002`; Quell- und
  Zielzeiger entsprechen den tatsächlichen Reservierungen.
- Die Probe hält vor `0x60486c9b`. Ausgabepixel bleiben ungemappt.

| Interner Formatwert | Zielbedarf | Native Blöcke | Zielzeiger im Test |
|---|---:|---:|---|
| 2 | 860.160 Bytes | 18 | `0xb69b6240` |
| 3 | 2.260.992 Bytes | 47 | `0xb685dc40` |
| 4 | 4.734.976 Bytes | 98 | `0xb6600240` |

Die Quelle belegt jeweils 49 Blöcke und liegt bei `0xb6a8be40`. Diese
Adressen sind native Ergebnisse innerhalb der expliziten Emulator-Fixture,
keine Anleitung für physische Kameraspeicherzugriffe.

Sechs positive Fälle kombinieren die drei Formate mit den Anfangsmustern
`0xa5` und `0x5a`. Beide Sperrmodelle sind am Pixel-Haltepunkt ausgeglichen,
die Poolbilanz stimmt und die Originaltextur bleibt unverändert.

## Gegenproben und Grenzen

Eine verweigerte Ziel-Sperre führt zum originalen Wartepfad, ohne einen
Zielzeiger zu liefern. Fehlendes Ziel-Header-RAM führt zum erwarteten nativen
Store-Fehler. In beiden Fällen bleibt die bereits eingelesene Quelltextur
unverändert. Die Quelle ist am Haltepunkt noch reserviert; erfolgreiche
Fehlerbereinigung wird nicht behauptet. Beim Header-Fehler bleibt außerdem
die Software-Sperre gesetzt.

Der erste Pixelauftrag ist nicht die vollständig vorbereitete Textur.
Insbesondere können seine Descriptorwerte vom vollständigen Ziel-Slot
abweichen; spätere Teilaufträge und Completion sind nicht ausgeführt.
Es gibt weiterhin keinen Nachweis unabhängiger Kornstärke/-größe oder
sichtbarer Rezeptwirkung.

Job-Callback, CPU0, Diagnose-/Resource-Flags und initialisierte Descriptoren
behalten die dokumentierten Fixture-Voraussetzungen. Die Resource-Sperren
sind auf die bekannten Callsites begrenzt. Keine Kamera, kein Firmwareexport
und kein Flash-Vorgang.

```sh
python3 -m e120_lab.grain_native_buffers \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-native-buffers-new.json
```

Die [allgemeinen Tests](evidence/checks-grain-native-buffers.json) stehen
separat von sechs nativen Pufferpaaren und zwei Gegenproben.
