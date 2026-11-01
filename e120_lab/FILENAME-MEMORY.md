# Aufnahmekontext und Filename-Memory-Setter

Der bisherige indirekte Schreibzugriff ist eingeordnet: Der native Aufrufer
trägt das Original-Label `api_rec_Set_Filename_Memory`. Er normalisiert seinen
Wert auf 0 oder 1 und ruft `0x6004260f` auf. Dieser Setter berechnet die
Adresse `0xa1c468f0 + 628 × Kontextindex` und schreibt ein Halbwort bei Offset 2.
Der direkt benachbarte Setter `0x60042622` kopiert über den Originalhelper
vier Bytes nach Offset 8; sein Aufrufer trägt das Label
`api_rec_Set_Filename_Custom`.

[`filename_memory.py`](filename_memory.py) qualifiziert ausschließlich den
tatsächlich beobachteten Kontextindizes 0 und 1 und die beiden booleschen Werte aus
der exakten Callsite. Für den zweiten Setter wird die tatsächliche Vier-Byte-
Quelle gelesen und unverändert durch Originalcode kopiert. Es stellt je
Kontext nur die betreffenden zwei beziehungsweise vier Ausgabe-Bytes bereit, zunächst
ohne Leserecht. Erst wenn der vollständige Originalsetter zurückgekehrt ist
und die Ausgabe sowie der Aufrufrahmen stimmen, werden die Bytes lesbar.
Der übrige 628-Byte-Kontext bleibt ungemappt.

Die physische Adresszuordnung wird gegen den bereits nativ geprüften,
normalisierten zweiten Startup-RAM-Bereich abgeglichen. Das bestätigt weder
einen abgeschlossenen DMA-Clear noch einen vollständig initialisierten
Aufnahmekontext. Die Ausgabewerte stammen ausschließlich vom Originalsetter.

Die [Standalone-Probe](evidence/filename-memory.json) prüft acht abwechselnde
Schreib-/Kopiervorgänge und die Isolation beider Kontexte sowie
die Ablehnung eines anderen Kontextindex, eines unqualifizierten Werts und
einer anderen Callsite. Es wird keine Datei geöffnet, keine Dateinummer
gelesen oder geraten und kein Kameraspeicher beschrieben.

```sh
PYTHONPATH=. python3 -m e120_lab.filename_memory \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-filename-memory.json
```

Für den verbundenen Myset-Versuch dient die zusätzliche Stufe
`--mode myset-filename-output` in `engine_requalification.py`. Ein erfolgreicher
isolierter Setter ist keine Aussage über den gesamten Myset-Abschluss.

Der [verbundene Lauf](evidence/myset-recording-outputs.json) führt die
beobachteten Setter aus und stoppt anschließend vor einem anderen RPC:
Ziel `0x68`, Kommando `0x16`, Aufrufer `0x602d9ec8` mit dem Original-Label
`api_rec_Update_FocusRingDirection`. Der Display-Peer lehnt diese Anfrage
ab; sie erhält keine erfundene Antwort. Der vollständige Myset-Rücklauf bleibt
damit offen. Die allgemeine Regel für indirekte Speicherzugriffe wurde nicht
gelockert.
