# Originaler Take-Reset und die Myset-Zustandsabfrage

[`take_state.py`](take_state.py) führt den Originalausschnitt
`0x601c78d0..0x601c790d` mit vergifteten, exakt begrenzten Zielbereichen aus.
Er leert zwei Zähler, neun kleine Felder und das vier Byte große Zustandswort
`0x61844144`. Weder die vorausgehende Initialisierung noch spätere Zustands-
änderungen sind damit ausgeführt.

Die originale Sprungtabelle ordnet Query 10 des Getters `0x6021ecbb` dem
Zweig `0x6021ed2a` zu. Dieser prüft Bit `0x08`. Vier native Fälle bestätigen
das Ergebnis für 0, 8, `0xfffffff7` und `0xffffffff`, einschließlich ABI und
unverändertem Eingabewort. [Bericht](evidence/take-state.json).

Der Resetwert ist damit aus Originalcode abgeleitet. Er wird ausdrücklich
**nicht** als gemessener Idle-/Ready-Zustand einer laufenden Kamera ausgegeben.
Auch die genaue fachliche Bedeutung dieses Bits bleibt offen.

Der Myset-Treiber besitzt nun die explizite Option `--take-reset`. Sie bildet
nur dieses vier Byte große Feld lesend ab; andere Take-Daten und unerwartete
Schreibzugriffe bleiben ungemappt bzw. gesperrt. Im bisher untersuchten
Shortcut-Rückkehrfall gelangt der Originalcode damit über die bisherige
Zustandsabfrage bis zur Belichtungs-Neuberechnung bei `0x605b3285`.
Auch dieser Lauf kehrt noch nicht vollständig zurück.
[Rückkehrbericht](evidence/myset-take-reset-return.json).

```sh
PYTHONPATH=. python3 -m e120_lab.take_state \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-take-state.json
PYTHONPATH=. python3 -m e120_lab.myset_recall --take-reset --case shortcut_return \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-myset-take-reset-return.json
```

Die Belichtungsroutine wird nicht durch einen erfolgreichen No-op ersetzt.
Es gibt weiterhin keinen installierten Myset→Rezept-Hook und keinen
Kamerazugriff. Der frühere Versuch ohne dieses deklarierte Feld bleibt als
separater Grenznachweis erhalten.
