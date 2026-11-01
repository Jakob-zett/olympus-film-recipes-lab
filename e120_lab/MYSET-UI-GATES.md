# Myset-Aufrufbrücken im gemeinsamen Laborkandidaten

Die Brücken liegen bei `0x603d7cc0`, hinter den vier bestehenden Capture-Gates.
`myset_ui_gates.py` baut den gemeinsamen Link und ersetzt ausschließlich im
Speicher drei exakt geprüfte Originalaufrufe sowie den zusätzlichen Gatebereich.
Es wird keine Firmwaredatei exportiert und keine Kamera angesprochen.

- Früh: `0x6071b125`, sieben Byte CALL32 mit unverändertem C0/16-Rahmen.
  Nach dem Bereitschaftstest führt ein Tail-Jump zum Original-Core oder zum
  tatsächlich gemeinsam verlinkten frühen Adapter. Es entsteht kein zweiter
  inkompatibler Aufrufrahmen.
- Spät: `0x6077d3bc`, fünf Byte CALL16 werden durch einen JMP32 ersetzt.
  Die Brücke ruft den Original-Dispatcher mit 00/8 oder den privaten Adapter
  mit F0/64 auf und springt zu `0x6077d3c1`. Sie stellt auch MDR und den bereits
  verbrauchten inneren Rücksprungslot auf den ursprünglichen Rücksprungort ein;
  Ergebnisregister und Flags des aufgerufenen Codes bleiben erhalten.

- Bank-Save: `0x6029ee71`, sieben Byte CALL32 mit C0/12. Bei fehlender
  Bereitschaft führt der Tail-Jump unverändert zum Original. Der verwaltete
  erste Bank-0-Save bestätigt nach der Originalkopie den gesamten Quell-/Zielblock
  und bindet dessen CRC32 an die private Rückkehrinformation.

Der originale Bereitschaftsgetter `0x60041f97` läuft mit seinem echten
`[d2],4`-Vertrag. Vor positiver Bereitschaft wird kein privater Abschnitt
angesprochen. Nicht bereite Fälle laufen zum Original. Bei Bereitschaft
muss ein später privater Aufruf Phase 2 und denselben Key haben. Aktives,
fehlerhaftes oder nicht zugeordnetes Pending wird nicht durch Stock-Fallback
verdeckt. Ein leerer, ungebundener Zustand erlaubt Stock-Fallback. Aktion 2 mit bestätigter Phase-3-History wird an den
[Restore-Koordinator](MYSET-RESTORE-FLOW.md) weitergegeben.

Belege: [historische Brückenprobe](evidence/myset-ui-gates.json),
[aktuelle Regression mit 248 Tests](evidence/checks-restore-flow.json).

Eine zusätzliche [Probe im gemeinsamen Build](evidence/joint-myset-flow.json)
führt den frühen Bereitschaftszweig jetzt über den tatsächlichen Adapter
weiter: Start, Sicherung, Vorbereitung mit allen vier Parametergruppen,
ursprüngliche Inhibit-Ablehnung, Cancel und Aufräumen. Sie beendet sich am
originalen UI-Rücksprungort; die gesamte Ereigniszustellung wird nicht behauptet.

## Begrenzte native Abnahme

Die Probe lässt Abschnitt 3 ungemappt und führt bei vier nicht bereiten
Flagkombinationen den tatsächlichen frühen Inhibit-Core beziehungsweise den
späten inaktiven Restore-Zweig aus. Am ursprünglichen Rücksprungort müssen
alle Register einschließlich SP, PSW und MDR sowie der Aufruferstack mit dem
Stock-Lauf übereinstimmen. Zusätzlich läuft der vollständige späte Wrapper
mit originalem Prolog und Return bis zu seinem äußeren Aufrufer zurück; auch
dort werden alle Register und beide Rücksprungslots verglichen. Es gibt dabei
keine simulierte Erfolgsrückgabe.

Bereite Gegenproben mit explizitem Handoff halten am echten Adapter-Eingang
an und prüfen Argumente, gesicherte Register und Rahmenbreite. Weitere Fälle
prüfen sauberen Stock-Fallback sowie Ablehnung bei laufendem frühem Wechsel,
Fehlerphase, fehlendem Handoff und aktiver privater Auswahl.

Das beweist den begrenzten Aufrufvertrag, keinen erfolgreichen vollständigen
Myset-Wechsel. Früher Originalerfolg, regulärer später Core, aktive Rückkehr,
Aufruferbehandlung privater Fehlercodes und gleichzeitige Kameraereignisse
bleiben offen. Die Original-UI maskiert frühe Fehler zu Null; unser Handoff
umgeht diese Maskierung für die private Zustandsentscheidung, verhindert aber
nicht automatisch alle nachfolgenden Originalereignisse.

```sh
PYTHONPATH=. python3 -m e120_lab.myset_ui_gates \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-myset-ui-gates
```

Originale Füllbytes und ein passender Link beweisen keine physisch freie
Speicherfläche. Vollständiger Start, Live-Reload, Wiederherstellung und ein
realer Kamera-JPEG bleiben ungeprüft.
