# E120: getrennte Parameterquellen bestehender Bildmodi

[Probe](mode_parameters.py), [Prüfbericht](evidence/mode-parameters.json).

Die Firmware behandelt die gemeinsamen aktuellen Ausgabewerte und die
modusspezifischen gespeicherten Quellen unterschiedlich. Das ist für den
späteren Aufbau zusätzlicher Profile entscheidend: Eine bloße Änderung der
Ausgabewerte wird beim nächsten Moduswechsel wieder überschrieben.

## Native Zuordnung

Die Sprungtabelle bei `0x60359898` und der originale Parameter-Builder
`0x602a38c1` wählen für die untersuchten öffentlichen Moduswerte diese Quellen:

| Öffentlicher Moduswert | Quell-Properties | Aktualisierte gemeinsame Properties |
|---|---|---|
| 1 | 120, 121, 122 | 8, 7, 59 |
| 2 | 123, 124, 125 | 8, 7, 59 |
| 3 | 126, 127 | 8, 7; Property 59 wird in diesem Pfad mit 0 belegt |

Properties 120 bis 127 liegen in acht getrennten, jeweils zwei Byte breiten
Current-Records: `0x957a, 0x958a, 0x959a, 0x95aa, 0x95ba, 0x95ca, 0x95da,
0x95ea`, jeweils Index 0. Die Adressen im JSON sind die RAM-Adressen der
Offline-Fixture, keine gefundenen freien Firmwareplätze.

Das sind bestehende Modi und interne Property-IDs. Aus diesem Test werden
keine Fuji-Namen, neuen Reglerbezeichnungen oder visuellen Wirkungen abgeleitet.

## Wechsel und Änderungen

Zwei unabhängige Zustände mit Query-Bit 9 gleich 0 bzw. 1 erhalten über den
originalen öffentlichen Setter bewusst unterschiedliche Testwerte 0, 1 und 2.
Es werden keine Rezeptwerte vorgeschlagen. Danach erfolgen pro Zustand
18 überprüfte Operationen auf demselben Speicher:

- Wechsel 1 → 2 → 3 → 1 übernimmt jeweils die passende Quelle. Die anderen
  Quell-Records bleiben erhalten.
- Die Änderung von Property 120 bei ausgewähltem Modus 1 aktualisiert
  unmittelbar die gemeinsame Property 8. Der zugehörige Refresh wird ausgeführt.
- Die Änderung von Property 123 bei weiterhin ausgewähltem Modus 1 verändert
  dessen gemeinsame Ausgabewerte nicht. Erst die spätere Auswahl von Modus 2
  übernimmt die neue Quelle. Der inaktive Edit löst keinen `rec_mem`-Sperraufruf aus.
- Derselbe Test für Quelle 126 wird beim späteren Wechsel zu Modus 3 wirksam.
- Eine zusätzliche Änderung von Quelle 122 auf 2 belegt den dritten Quellpfad.
  Beim Wechsel zu Modus 3 wird der gemeinsame Wert 59 wieder 0; zurück in
  Modus 1 wird der Wert 2 wiederhergestellt.
- **Gegenprobe:** Eine direkte Änderung der gemeinsamen Property 8 verändert
  keine der acht modusspezifischen Quellen. Nach Weg- und Zurückwechseln ist
  diese vorübergehende Änderung verschwunden.

Die Probe enthält **16 öffentliche Initialisierungs-Edits und 36 überprüfte
Folgeoperationen**. Nach jeder Folgeoperation werden der gewählte Modus,
drei gemeinsame öffentliche Parameter, alle acht Quellwerte und ihre
LIVE-Zellen geprüft. ACTIVE- und gespeicherte Bankdaten bleiben unverändert.
Jeder öffentliche Setter-Aufruf muss mit wiederhergestelltem Stack,
unveränderten gesicherten Registern und ausgeglichenen modellierten Sperren
zurückkehren.

## Modell und Beleggrenzen

Wie bei der [Rücklaufprobe](EDIT-ROUNDTRIP.md) werden ausschließlich die
geprüften Semaphor-100-Paare als konfliktfrei modelliert. ROM-Defaults,
Software-Resetzustände und die beiden Query-Bit-Zustände sind explizite
Testvoraussetzungen. Ein vollständiger Kamerastart und native Nebenläufigkeit
werden nicht behauptet.

Die Testwerte belegen Datenwege und Isolation für die geprüften Änderungen,
nicht sämtliche gültigen Wertebereiche. LIVE-Spiegelung und Wiederherstellung
beim Moduswechsel sind **kein Nachweis nichtflüchtiger Speicherung**. Die GUI,
Aufnahmeparameter, JPEG-Verarbeitung und Stromausfall-/Recovery-Verhalten
wurden nicht ausgeführt.

Drei zusätzliche Profile sind weiterhin nicht angelegt. Dafür müssen eigene
Quellen, Auswahlverzweigungen, Menüeinträge und sichere Speicherkapazität
zusammenpassen. Die bestehenden Quellen einfach auf drei Fuji-Zielrichtungen
umzuschreiben würde vorhandene Modi verändern und erfüllt die Zielvorgabe nicht.
Auch die noch offenen Korn- und übrigen Reglerqualifikationen bleiben bestehen.

## Reproduktion

```sh
python3 -m e120_lab.mode_parameters \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/mode-parameters-new.json
```

Der Bericht enthält die geprüften Originalfirmware-Hashes, Quellorte, jeden
öffentlichen Edit, Rücklesewerte und die modellierten Sperraufrufe.
Die [allgemeinen Offline-Tests](evidence/checks-mode-parameters.json) werden
separat ausgewiesen. Keine Kamera, kein Firmwareexport und kein Flash-Vorgang.
