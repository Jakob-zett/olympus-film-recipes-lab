# E120: Presetwechsel mit dem originalen Verarbeitungscache

Stand: 31.10.2026. [Implementierung](preset_cache.py),
[nativer Prüfbericht](evidence/preset-cache.json).

## Welche Integrationslücke diese Probe untersucht

Die bisherige Snapshot-Probe stellte der Farbkonfiguration einen frisch geleerten
Puffer und vollständige Änderungsflags bereit. Damit war nicht bewiesen, dass
ein wiederverwendeter Bildauftrag neue Tabellen selbst erkennt. Außerdem
verwendet die originale Bindung bei einem vorhandenen Job-Begleitobjekt dessen
Konfiguration, nicht einfach den Konfigurationsbereich des allgemeinen Pools.

Die neue Probe behält das nativ erzeugte Job-Begleitobjekt, die eigene
Presetkopie, die Pooldaten und beide Ausgabebänke über mehrere Aufrufe bei.
`0x60477961` läuft vollständig und setzt die tatsächlichen Verknüpfungen:

| Kontextfeld | Nativ gesetzter Wert |
| --- | --- |
| +8 | gewählter Verarbeitungspool |
| +12 | Job-Begleitobjekt |
| +16 | Begleitobjekt +5212 |
| +52 | Begleitobjekt als Cachekennung |
| +56 | Ergebnis des originalen Parametervergleichs |

Der Vergleich `0x60476e14`, darunter `0x6047705f..0x604770cc`, liest die
Generationen aus Descriptor +4/+12/+20 und vergleicht sie mit Begleitobjekt
+5584/+5588/+5592. Die zugehörigen Änderungsbits sind `0x04000000`,
`0x08000000`, `0x10000000` für RGB, Ton und HSL. Die neue Probe setzt diese
Bits nicht selbst.

Die vollständige Farbkonfiguration `0x604b500e` verwendet diesen Kontext.
Anschließend laufen die originalen Koeffizienten- und LUT-Schreiber
`0x604790a2` und `0x60479960`. Der originale Freigabeweg `0x60477dd9`
speichert über `0x604770d0` die verarbeiteten Generationen und gibt den Pool
als wiederverwendbar zurück. Diese Freigabe wird ausdrücklich im Test
aufgerufen; es wird keine erfolgreiche Pixelverarbeitung vorgespielt.

## Positive Fälle und absichtlicher Fehler

1. **A, erster Durchlauf:** Alle drei Generationen unterscheiden sich vom
   nativ initialisierten Cache; die neuen Werte werden aufgebaut.
2. **A, unverändert:** Derselbe Speicher wird erneut benutzt. Der native
   Vergleich entfernt die drei Änderungsbits; die Farbkonfiguration bleibt gleich.
3. **B mit absichtlich alten Kennungen:** Die Snapshot-Allokation wird an
   derselben Adresse mit anderen B-Farben und einer anderen Tonkurve wiederverwendet.
   Werden dabei absichtlich die A-Kennungen eingetragen, bleiben die alten
   A-HSL-Koeffizienten stehen. Das ist eine Gegenprobe, kein zulässiges Preset.
4. **B mit den tatsächlich neu erzeugten Kennungen:** Der native Vergleich
   erkennt die Änderung und die B-HSL-Koeffizienten erreichen die Konfiguration.
5. **B, andere Ausgabebank:** Bei unverändertem Begleitobjekt erhält auch die
   zweite Bank dieselben B-Daten. Die jeweils andere Bank bleibt unberührt.

Alle Durchläufe prüfen die 256 tatsächlich geschriebenen Tonwerte und das
nativ gespeicherte Kennungstripel. Die Tabelle für Tonwerte wird im getesteten
Weg auch ohne neues HSL-Änderungsbit geschrieben; der absichtliche Fehler ist
deshalb konkret an den HSL-Koeffizienten nachgewiesen. Eine pauschale Aussage,
dass alle Tabellen identisches Cacheverhalten hätten, wäre falsch.

## Grenzen und nächster Anschluss

Das ist ein deutlich engerer Nachweis als ein kompletter Aufnahmeweg:

- Gewöhnlicher Kind-0-Auftrag mit synthetischen Bilddeskriptoren und weiterhin
  **ungemappten Pixelzeigern**. Der Packer allein erzeugt keinen Zielpuffer;
  die Probe stellt einen ausdrücklich benannten Zieldeskriptor bereit.
- Heap, fortlaufende Kontext-IDs und aktuelle Task-ID sind Testmodelle.
  Native Resource-Locks laufen unter dem bisherigen freien CPU0-Gate-Szenario.
- Die Bankauswahl ist ein Testeingang; ihre Speicher erlauben nur native
  Schreibzugriffe, keine erfundenen Hardware-Statusantworten.
- Die Originalfunktionen werden an belegten Grenzen zusammengesetzt.
  Vollständige Vorbereitung, ISP-Ausführung, Interrupts und tatsächliches
  Aufnahmeende sind dadurch nicht qualifiziert.
- Körnungs-/ART-Kontexte, übrige Verarbeitungseinheiten und Menü/Speicherung
  benötigen weiterhin ihre eigene Verbindung mit derselben Presetkopie.

Insbesondere ist vor der vollständigen Vorbereitung der **gesamte native
Parameterblock** zu prüfen: Der weitere Verbraucher `0x604b4b24` liefert bei
nichtnull Request +960 den Bereich **Descriptor +29**. Ein nachfolgender
Konfigurationspfad liest daraus weitere Tabellenbytes. Die privaten Header
bei +32/+44 liegen darin. Die bisher auf Farbkonfiguration begrenzte
Snapshot-Struktur ist deshalb noch kein allgemein kompatibles Format für
alle Verarbeitungseinheiten. Die Reichweite und Wirkung dieses zusätzlichen
Verbrauchers müssen nativ geprüft und die Aufteilung korrigiert werden,
bevor ein vollständiger Aufnahmelauf zugelassen wird.

```sh
python3 -m e120_lab.preset_cache \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --build-dir generated/preset-cache-new-build \
  --out generated/preset-cache-new.json
```

Kein Kamerazugriff, kein Firmware-Export und keine Ladefreigabe.
