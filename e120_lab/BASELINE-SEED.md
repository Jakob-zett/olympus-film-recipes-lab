# Feste Parametergrundlage ohne Aufnahmeauftrag

Die [native Probe](baseline_seed.py) beseitigt eine bisher angenommene
Startabhängigkeit: Zum Erzeugen der neutralen Rezeptgrundlage braucht
`preset_baseline` keinen echten Aufnahmeauftrag und keine Bildpuffer der Kamera.
Ein unveränderlicher 1116-Byte-Block mit nur Modus 3, Format und Farbraum reicht
für seine originalen Selektoren. Alle Zeigerfelder bleiben null.

**Dieser Block ist ausschließlich eine Parametervorlage für den Basisaufbau.**
Er ist kein gültiger Bildauftrag und darf nie an die Aufnahmequeue oder den ISP
übergeben werden. Die Kamera muss für echte Bilder weiterhin ihre normalen
Aufträge und Puffer erzeugen.

Der [erneut qualifizierte Prüfbericht](evidence/baseline-seed-qualified.json)
verwendet den separat korrigierten MULQU-Emulator und bestätigt die gleichen
Ergebnisse wie der [ursprüngliche Lauf](evidence/baseline-seed.json).
Er belegt vier Kombinationen aus den
Formaten `0x100`/`0x200` und Farbräumen 0/1. In jedem Fall erzeugt Originalcode
den vollständigen 4184-Byte-Basisblock bytegleich zum bisherigen unabhängigen
Vergleich über den originalen Packer. Die Vorlage bleibt unverändert. Eine
Rezeptbank lässt sich damit installieren, auswählen und vollständig aufräumen.

Zusätzlich erhält eine erfasste Testaufnahme eigene Farb-, Tonkurven-, WB- und
Kornwerte. Vorlage, Eingabebank und Autoren-Owner werden vor ihrer Verarbeitung
entfernt. Die Bildkopie erreicht weiterhin die drei nativen Konfigurationsstufen;
es bleiben keine eigenen Allokationen übrig. Das ist kein erzeugtes Kamera-JPEG.

Damit kann der künftige Startanschluss eine feste neutrale Grundlage verwenden,
statt auf die erste echte Aufnahme zu warten. Offen bleiben ein geeigneter
CPU0-Task mit gültigen Original-Laufzeitdaten, die automatische Aktivierung,
Myset-Bindung, physische Platzierung und Kamera-/Pixelprüfung. Die Vorlage ist
bewusst unabhängig vom aktuellen Motiv; aktuelle WB-Gains und Aufnahmeparameter
werden im späteren echten Bildpfad weiter benötigt.

```sh
PYTHONPATH=. python3 -m e120_lab.baseline_seed \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-baseline-seed
```
