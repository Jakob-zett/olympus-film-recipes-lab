# E120: kleiner Preset-Verweis am originalen Commit

Stand: 1. November 2026. Ausschließlich Emulator; kein exportierbares Update.

Der [native Vergleich](evidence/native-marker-commit.json) besteht. Der
[Assemblerzusatz](asm/native_marker_commit.s) umfasst **80 Codebytes** und liest
über den Originalgetter den Kandidaten ACTIVE 931/Part 1. Die originale Funktion
beginnt bei `0x602cbeef`; der Hook liegt am Tail `0x602cbfc1`. Dort wird nach
den originalen Record-Schreibvorgängen ausschließlich ein vier Byte großer
Laborwert publiziert.

Die Kennungen `0xe120ff00`, `0xe120fe01`, `0xe120fd02` und `0xe120fc03`
stehen für neutral und drei noch nicht angebundene Rezeptdefinitionen. Andere
Werte werden neutral. Der Zusatz schreibt weder ACTIVE noch eine Myset-Bank.
Er ersetzt sechs originale Tail-Bytes durch einen Sprung und NOP und führt
anschließend die originale Rückgabe aus.

## Was tatsächlich ausgeführt wurde

- Vollständige originale Commit-Funktion auf Stock und gepatchtem Image,
  mit einem explizit gestagten Wechsel von Raw-Property 111. Beide liefern
  genau einen geänderten Eintrag, ID 111.
- Vor dem Tail: identische Register und identischer Speicher außerhalb ROM,
  einschließlich Stack. Die private Veröffentlichung ist noch unverändert.
- Nach dem Tail: alle zurückgegebenen Register und Flags identisch; originale
  Datenbereiche und die gesamte geänderte-ID-Liste identisch. Zusätzlicher
  Stack-Scratch wird nicht als identisch behauptet.
- Ein weiterer vollständiger Commit mit **null** geänderten Originalwerten
  veröffentlicht trotzdem die neue Kennung. Der Änderungszähler wird nicht
  als Erfolgsboolean verwendet.
- Sechs weitere Kontrollen setzen am erreichten echten Tail-Zustand an und
  prüfen gültige, ungültige und gewöhnliche Nullwerte sowie Rückgabe-ABI.
  Sie werden ausdrücklich nicht als sechs weitere vollständige Commits gezählt.
- Keine modellierten Service-Erfolge; originale Record-/Getter-/Setter-
  Routinen laufen auf expliziten ROM-Default-/Staging-Laborzuständen.

## Was dieser Nachweis nicht leistet

Die 80 Bytes sind **nur die Veröffentlichung**, kein vollständiges Presetsystem.
Der Speicherkandidat 931/Part 1 ist weiterhin nicht zur Nutzung an der Kamera
qualifiziert. Dauerhaftes Speichern, Reset-/Importregeln, vollständiger Myset-
Aufrufer, Boot-/Refresh-Veröffentlichung und zeitliche Synchronisation sind offen.
Die Commit-Routine bearbeitet 1028, 19 und 263 native IDs; sie schreibt die
Staging-Werte auch bei unveränderten Einträgen. Ihr Zähler beweist weder den
Erfolg des übergeordneten UI-Wechsels noch einen nichtflüchtigen Schreibvorgang.

Die anschließende [Aufnahme-/Jobprobe](NATIVE-MARKER-CAPTURE.md) verbindet diese
Veröffentlichung inzwischen mit bildgebundener Erfassung und Übertragung in
den Job, unter ihren erklärten Ausschnitt-/Lebensdauergrenzen. HSL, Tonkurve,
Weißabgleich und Korn sind inzwischen in der anschließenden
[gemeinsamen Verbraucherprobe](NATIVE-MARKER-RECIPES.md) an denselben Bildverweis
gebunden. Die Veröffentlichung allein ersetzt deren eigene Prüfung nicht;
auch zusammen beweisen sie noch keinen vollständigen Kamerapfad.
Physischer Code-/Datenspeicher und Recovery sind ebenfalls nicht qualifiziert.

## Reproduktion

```sh
PYTHONPATH=. python3 -m e120_lab.native_marker_commit \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-native-marker-commit
```

Die erste anschließende Transportprobe ist abgeschlossen; ihre Ergebnisse und
die nächste Verbraucher-Integration stehen in [NATIVE-MARKER-CAPTURE.md](NATIVE-MARKER-CAPTURE.md).
