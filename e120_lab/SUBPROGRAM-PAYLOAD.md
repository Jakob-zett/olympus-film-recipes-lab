# Drei Adressmuster in einem eingebetteten Programm

Die Speicherprüfung führt drei Main-Treffer bei Dateioffsets `0x23961`,
`0x2cf9a` und `0x31096` weiterhin als offen. Sie sind inzwischen genauer
eingegrenzt: Alle liegen im selben 97.472-Byte-Payload bei `0x60042b00`.
[Prüfbericht](evidence/subprogram-payload.json).

## Native Herkunft und Prüfsumme

[`subprogram_payload.py`](subprogram_payload.py) führt den Originalpfad
`0x6007e351..0x6007e3ce` für Selektor 0 aus. Die originale Adressumsetzung
`0x6007f686` liefert `0xa0042b00`; die Länge kommt aus der Originalkonstante
`0x17cc0`. Der gesamte Payload wird als Big-Endian-Wörter summiert. Nach
633.609 MN103-Instruktionen stimmt die Summe `0x625ab850` mit einer unabhängig
berechneten Summe überein. Beide vorgeschlagenen Erweiterungsbereiche bleiben
in dieser Probe ungemappt. Transport und Hardware werden nicht ausgeführt.

## Separater GNU-Decoder

Der kleine Adapter [`h8_window.c`](h8_window.c) verwendet unveränderten
GNU-H8-Disassemblercode aus der vorhandenen Toolchain-Quelle. Er nimmt nur
begrenzte Hex-Eingaben entgegen und öffnet keine Geräte. Fünf fehlerhafte
Eingaben werden abgewiesen. Die drei festgelegten Fenster ergeben:

| Main-Offset des Rohmusters | GNU-H8S-Decodierung des umgebenden Fensters |
| --- | --- |
| `0x23961` | `mov.w r0,@0x1494:16` gefolgt von einem relativen Branch |
| `0x2cf9a` | `mov.w @0x136c:16,r0` gefolgt von `mov.w r0,@0x1286:16` |
| `0x31096` | dieselben beiden Word-Move-Instruktionen |

Das jeweilige Little-Endian-Adressmuster überlappt dabei zwei decodierte
Instruktionen. Das sind lokale, mit H8 kompatible Codemuster; die Auswahl
des GNU-H8S-Decoders behauptet keinen gemessenen physischen CPU-Typ.

Die Eingrenzung ist stärker als ein isoliertes plausibles Disassembly:
Quelle, Ausdehnung und vollständige Verarbeitung des Payloads durch den
Main-Prozessor sind nativ belegt. **Sie ist trotzdem kein Freispeichernachweis.**
Der komplette Kontrollfluss des Nebenprozessors, tatsächliche Übertragung,
alle weiteren Verbraucher und spätere Speicherzugriffe bleiben offen.
Deshalb setzt dieser Bericht `placement_reference_resolved=false`; die
14 offenen Fälle der Gesamtprüfung werden nicht stillschweigend reduziert.

## Reproduktion und Lizenz

```sh
PYTHONPATH=. python3 -m e120_lab.subprogram_payload \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-subprogram-payload
```

Benötigt werden die vorhandenen GNU-Quellen und generierten Header unter
`toolchains/`, die zugehörige `libiberty.a` sowie der lokale C-Compiler.
Der Bericht enthält Build-Aufruf und Quellen-/Binärhashes. Der eigene Adapter
steht unter MIT; das daraus mit GNU-Opcodecode verlinkte ausführbare Programm
unterliegt dessen GPL-3.0-or-later-Lizenzanforderungen. Es bleibt im ignorierten
Ausgabeverzeichnis. Kein modifizierter Firmwarecontainer wird erzeugt.
