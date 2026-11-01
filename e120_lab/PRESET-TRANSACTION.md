# Rezeptwechsel vorbereiten, bestätigen oder abbrechen

Der Wechsel wird in zwei native Schritte aufgeteilt. `bank_stage` prüft die
Definition und baut sie in einem freien Owner-Arbeitsblock auf, ohne Current
oder die aktive Auswahl zu ändern. `bank_commit` veröffentlicht den vorbereiteten
Block; `bank_cancel` gibt lediglich seine reservierte Rolle wieder frei.
Die bisherige unmittelbare `bank_select`-API bleibt erhalten.

## Laufzeit-APIs

- `preset_runtime_prepare_owned(d0=ID)` verwendet die eigene unveränderliche
  Bank. Bei Erfolg bleibt Zustand 7 (pending) gesetzt und Wort +24 enthält
  die vorbereitete private ID. Weitere Auswahl, Vorbereitung und Stop werden
  währenddessen abgewiesen.
- `preset_runtime_finish(d0=0)` bricht die Vorbereitung ab. Der bisherige
  veröffentlichte Block und seine Auswahl bleiben erhalten.
- `preset_runtime_finish(d0=1)` versucht zu aktivieren. Vor Veröffentlichung
  werden Stage, Schreibsperre und SourceOwner-Leser geprüft. Außer der eigenen
  Auswahlreferenz darf kein Leser übrig sein; eine fremde Auswahl wird nicht
  stillschweigend gelöst.

Frame: jeweils 64 mit `[d2,d3,a2,a3]`. Die APIs sind weiterhin explizite CPU0-
Task-Aufrufe. Sie sind noch nicht in die tatsächlichen Myset-Caller eingehängt.

### Geprüfte Rückkehr ohne privates Rezept

Die neue Implementierung reserviert `prepare_owned(d0=0)` für das Lösen der
privaten Rezeptbindung. ID 0 wird dadurch **kein** Eintrag im E1BK-Dateiformat.
Die eigene Bank muss bereits installiert und der Stage-Zeiger frei sein.
Zustand 7 bleibt bis Finish bestehen, auch wenn Pending-ID +24 null ist.
Die Capture-Sperre muss daher weiterhin den Zustand auswerten, nicht allein die ID.

Cancel erhält die bisherige private Auswahl. Commit löst ausschließlich die
eigene Auswahlreferenz; Bank, Owner, zusätzliche Leser und bereits erfasste
Bildkopien sollen bestehen bleiben. Eine fremde Auswahl wird unter lokaler
Interruptsperre abgewiesen. Der Aufruf setzt keine ursprünglichen Kamera-
einstellungen zurück: Das muss der originale Myset-Rückweg vorher leisten.

[`preset_unbind.py`](preset_unbind.py) ist die dafür vorbereitete verbundene
Native-Prüfung mit Cancel, fremdem Owner, belegtem Stage, zusätzlichem Leser,
Capture während Pending-ID 0, erneuter Bankwahl und Bildverarbeitung nach Stop.
Der [verbundene Prüflauf](evidence/preset-unbind.json) besteht mit 1.745.497
nativen Instruktionen und null verbleibenden eigenen Allokationen. Die eigene
Bank bleibt nach Unbind verwendbar, während ältere Bildkopien nach erneuter
Auswahl und endgültigem Stop noch ihre jeweiligen WB-/Farb-/Ton-/Kornwerte
an die passenden ursprünglichen Konfigurationsstufen liefern. Die originalen
Modus-/ART-Variantendaten werden durch das Lösen der privaten Bindung nicht verändert.

Der erste vollständige Versuch bestand die Unbind-/Cancel-/Leserprüfungen und
die drei Verarbeitungsstufen von Rezept A. Danach rief die Probe fälschlich auch
für das gewöhnliche Rezept B ohne Korn eine ART-Kornstufe auf und lief in deren
nicht vorhandenes Objekt. Die korrigierte Probe prüft B über den vorhandenen
normalen Weg: WB, Farbkoeffizienten, eigene Tonkurve, wiederholtes Prepare und
Freigaben bleiben Pflichtprüfungen. A behält alle drei Korn-/Farbstufen.
Zusätzlich bleiben spätere Firmwareabschnitte nach `0x60664000` ungemappt,
wie bereits in der bisherigen Transaktionsprobe. Der korrigierte Wiederholungslauf
ist der oben verlinkte bestandene Bericht. Erfolgreiche JPEG-Ausgabe oder ein
vollständiger Original-Myset-Rückweg werden damit nicht behauptet.

## Zwei unterschiedliche Fehlerphasen

Eine Abweisung **vor Veröffentlichung** (`0x9ec2`) lässt Stage und alte Auswahl
unangetastet. Zustand 7 bleibt bestehen; der Aufrufer kann später erneut
bestätigen oder abbrechen.

Scheitert dagegen die ursprüngliche Modusaktivierung **nach Veröffentlichung**,
meldet die API ausdrücklich `0x9ec5` und Zustand 9. Sie behauptet dann nicht,
dass der alte Look noch aktiv sei. Gewöhnliche Auswahl und Cancel sind gesperrt;
ein expliziter Runtime-Stop ist zur Freigabe der eigenen Ressourcen erlaubt.
Dieser Stop stellt keine vollständigen ursprünglichen Kameraeinstellungen
wieder her. Die spätere Myset-/UI-Fehlerbehandlung muss diesen Fall berücksichtigen.

Zustand 8 bezeichnet die laufende Abschlussphase. Stop setzt die Pending- und
Reservewörter zurück, damit ein Neustart keinen alten Transaktionszustand erbt.

## Native Prüfung

[`preset_transaction.py`](preset_transaction.py) prüft:

1. B vorbereiten, während A aktiv bleibt; weitere Eingriffe werden abgewiesen.
2. Den wirklichen Original-Myset-Core `0x60299225` mit gesetzter Schreibsperre
   ausführen. Sein Status 1 wird nicht erfunden. Anschließendes Cancel erhält A.
3. Zusätzlicher Leser und Schreibsperre verhindern Commit ohne Verlust von A.
   Nach Freigabe aktiviert derselbe vorbereitete Block B.
4. An der exakten Grenze nach Veröffentlichung die Schreibsperre setzen.
   Der originale Setter scheitert daran, von ART zur gewöhnlichen Basis zu
   wechseln. Die API muss den späten Fehler getrennt melden und Teardown erlauben.
5. Bereits unter A/B erfasste Bilder nach dem vollständigen Teardown weiterhin
   durch ihre drei Farb-/Korn-Konfigurationsstufen führen.

Der [Gesamtlauf](evidence/preset-transaction.json) besteht mit 2.718.301
nativen Instruktionen und null verbleibenden eigenen Allokationen.
Die [erneute Regression mit der Unbind-Erweiterung](evidence/preset-transaction-unbind-regression.json)
besteht mit 2.718.325 Instruktionen und ebenfalls ohne eigene Allokationsreste.
Sie umfasst weiterhin die tatsächliche gesperrte Original-Myset-Rückkehr,
Cancel, Commit nach Leser-/Schreibsperre, den späten originalen Setterfehler,
Capture-Sperren und Verarbeitung älterer Rezeptkopien nach Teardown.
Erfolg des ursprünglichen Myset-Abrufs wird
hier nicht simuliert: Nur sein tatsächlicher gesperrter Rücklauf liegt zwischen
Prepare und Cancel. Einen erfolgreichen Commit fordert der Laboraufrufer an.

```sh
PYTHONPATH=. python3 -m e120_lab.preset_transaction \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-preset-transaction
```

## Capture während der Transaktion

Die [Producer-Absicherung](TRANSACTION-CAPTURE.md) weist neue ungebundene
Bildaufträge in den Übergangs-/Fehlerzuständen ab. Bestehende Bildkopien und
frühere Fehler bleiben erhalten. Sechs Fälle einschließlich getrennter
Interleave-Stacks sind im aktuellen Transaktionslauf geprüft.

## Noch notwendiger Myset-Anschluss

Die echte Ereignisbindung, der gespeicherte vorherige Rezeptzustand beim
temporären Myset, der vollständige Shutter-/UI-Anschluss und
die Behandlung später Aktivierungsfehler sind noch offen. Ebenso fehlen
RTOS-/Inter-CPU-Nachweis, dauerhafte Speicherung, erfolgreiche JPEGs und die
physische Lade-/Recovery-Freigabe. Kein Kamerazugriff oder Firmware-Export.
