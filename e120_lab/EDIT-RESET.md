# E120: native Reset-Initialisierung und vollständige Mode-Defaults

[Fortsetzungsprobe](edit_reset.py), [Initialisierer](runtime_state.py),
[Ergebnisse](evidence/edit-reset.json).

## Zusätzliche Originalquellen

Die vollständige Mode-Deklaration beginnt bei `0x600fb170`, acht Bytes hinter
ihrem Store-Header. Die originale Bindung bei `0x600762f8` und der Header
`0x600fb168` bestätigen für E120 den **Store-Typ `0x2c`**. Die frühere
Current-Fixture startete erst bei einem späteren Record-Suffix; sie bleibt
für die damaligen begrenzten Tests erhalten.

Ein weiterer Store mit Typ `0x35` hat seinen Header bei `0x600f830c` und die
Record-Daten bei `0x600f8314`. Der native Parser erkennt dort 95 Records mit
11.384 Bytes Nutzdatenlayout. Sie kollidieren nicht mit den bereits geladenen
Mode-/Parameter-Records. Der bislang fehlende Record `0x63a4` stammt aus
diesem Bereich; es werden ausschließlich seine Stock-Standardbytes übernommen.
Gerätespezifische gespeicherte Überschreibungen sind damit nicht bekannt.

## Runtime-Felder aus Originalcode

Die Firmware benennt die betroffene Komponente als `STB_EXTERNAL`. Der
Objektstatus-Initialisierer `0x60146478` setzt zwei Software-Slots zurück.
Anschließend läuft `0x602b2d5e` vollständig mit diesem nicht registrierten
Objektzustand und den geprüften Default-Records. Der zugehörige Ausschnitt
`0x602b27d5..0x602b27dc` setzt das zweite zuvor fehlende Zustandsfeld zurück.
Worker-Start und spätere Geräteereignisse werden nicht ausgeführt.

Damit stammen Byte `0x61869538` und Halbwort `0x618696fc` jetzt aus nativen
Schreibinstruktionen. Das ist ein Software-Reset-Szenario und keine Messung,
ob an der Kamera ein Gerät angeschlossen ist.

## Fortsetzung

Dieser Bericht hält die damalige Grenze fest. Die [neuere Refresh-Probe](EDIT-REFRESH.md)
überwindet sie mit nativen Initialisierern und erreicht den Parameter-Callback.

Beide bisherigen Query-Bit-Szenarien passieren diese Grenze und halten nun
beim selben Objektzugriff: `0x60548d88` liest `0xa1c46794`. Dieser weitere
Objektzustand bleibt ungemappt. Die Kohärenz aller Module nach einem echten
Boot, der Post-Edit-Refresh und die vollständige Transaktion sind weiterhin
ungeprüft. Kein Moduswechsel wird als abgeschlossen ausgegeben.

## Korrektur der Speicher-Fixtures

Die ersten generischen Prüfsummen-/Save-Proben verwendeten den ausdrücklich
synthetischen Typ `0x54`. Sie belegten den Algorithmus, nicht den tatsächlichen
E120-Mode-Store-Typ. Neue Proben laufen nun mit dem aus der E120-Deklaration
gelesenen Typ `0x2c`:
[Prüfsumme](evidence/settings-checksum-e120-type.json),
[Save/Reload](evidence/settings-commit-e120-type.json).
Auch diese Daten sind künstliche Testpuffer, keine gültigen Kamera-Settings-
Dateien und keine Freigabe für physische Speicherung.

```sh
python3 -m e120_lab.edit_reset \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/edit-reset-new.json
```
