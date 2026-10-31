# Myset-Abruf: Bankkopien, Rückkehr und noch offene Callbacks

[`myset_recall.py`](myset_recall.py),
[`settings_native_layout.py`](settings_native_layout.py),
[Prüfbericht](evidence/myset-recall.json).

Die beiden originalen Core-Einstiege `0x602992e7` und `0x60299225` werden jetzt
mit nativ registrierten Defaults, den originalen Speicherbereichen und
Callback-/Regelverzeichnissen ausgeführt. Sieben Szenarien prüfen normale
Myset-Kennungen 53/56, ersten Shortcut, Shortcut-Wechsel, Rückkehr sowie beide
gesperrten Varianten. **Die ungesperrten Core-Aufrufe kehren noch nicht vollständig
zurück. Es gibt weiterhin keinen installierten Myset→Rezept-Hook.**

## Korrektur des Settings-Laboraufbaus

Der originale Klassifizierer `0x60076aa2` leitet den zuständigen Store aus
dem Record-Payload-Zeiger ab. Eine frei gewählte Laboradresse ist für diesen
Pfad ungeeignet. Der Gegenversuch mit Record `0x8e54` liefert mit der alten
Hostadresse Klasse 5, mit der originalen Mode-Adresse dagegen Klasse 7.
Das schränkt ältere isolierte Scalar-/Farbtests nicht rückwirkend um: Ihre
Aussagen enthalten diesen adressabhängigen Store-Pfad nicht.

| Store | Originaler Arbeitsbereich | Gesamtgröße | Payload ab | Klasse |
| --- | --- | ---: | --- | ---: |
| Mode | `0x61b3cac0` | 131072 | +8 | 7 |
| `0x35` | `0x61b2cac0` | 65536 | +8 | 6 |
| `9` | `0x61b5cac0` | 60 | +8 | 3 |
| `0x0e` | `0x61accac0` | 393216 | +8 | 4 |

Arbeitsbereich und Payload-Offset werden gegen originale Initialisierungs-
und Parser-Operanden geprüft. Die bereits deklarierten Recorddaten bleiben
erhalten; Verzeichniszeiger werden umgesetzt und die originalen Pointercaches
neu initialisiert. Die fünf 28-Byte-Storeobjekte entstehen durch den originalen
Präfix `0x60076189..0x60076373` in einem ausdrücklich freien Testpool.
Erste/letzte Recordkennungen jeder Gruppe bestätigen die native Klassifizierung.

Der originale Myset-Abschluss leert außerdem einen 2620-Byte-Änderungsvektor
bei `0x61864270`. Dieser bisher fehlende Scratchbereich wird jetzt exakt
abgebildet; seine Größe stammt aus dem ursprünglichen Clear-Aufruf bei
`0x6029e203`. Es wird kein ganzer unbekannter RAM-Bereich pauschal freigegeben.

## Tatsächlich ausgeführte Kopierreihenfolge

Vor den Szenarien setzt der originale öffentliche Picture-Mode-Setter einen
abweichenden Ausgangswert. Bei jeder Kopie wird am echten Return-Punkt die
gesamte betroffene Bank einschließlich unberührter Ränder verglichen.

| Szenario | Originale Reihenfolge |
| --- | --- |
| Normaler Core-Aufruf, Kennung 53 | Bank 1 laden |
| Normaler Core-Aufruf, Kennung 56 | Bank 4 laden |
| Erster Shortcut, Kennung 53 | Aktiven Zustand in Bank 0 sichern; Bank 0 laden; Bank 5 laden |
| Wechsel zum Shortcut 54 | Bank 0 laden; Bank 6 laden; Bank 0 nicht erneut sichern |
| Shortcut-Rückkehr, Kennung 0 | Bank 0 laden |
| Write-inhibit=1 | Keine Bankkopie; beide Core-Aufrufe kehren mit Status 1 und intaktem ABI zurück |

Jede Bankkopie umfasst 2056 Wörter. Beim Laden bleiben die vier übrigen
ACTIVE-Wörter unverändert, beim Sichern alle anderen Saved-Bänke und deren
Restbereich. Die Szenarien starten jeweils aus ausdrücklich aufgebauten
Phasenzuständen; sie sind kein vollständiger aufeinanderfolgender Tastendruck-
Zyklus. Insbesondere wird ein nicht zurückgekehrter Aufruf nicht durch einen
erfundenen Erfolg ersetzt, um den nächsten Tastendruck zu testen.

## Aktuelle Grenzen

- Die normalen Aufrufe halten vor der originalen Belichtungs-Neuberechnung
  `0x605b3285`. Das Belichtungssubsystem wird nicht als No-op übersprungen.
- Shortcut, Wechsel und Rückkehr erreichen nach der Settings-Wiederherstellung
  die native Zustandsabfrage bei `0x6021ed2a`. Sie benötigt den bislang
  ungemappten Aufnahmezustand `0x61844144`. Dieser Wert wird nicht auf null
  gesetzt, nur damit ein Test grün wird.
- Bis zu dieser Grenze zeigen die Shortcut-Szenarien bereits Current-Bank
  5, 6 bzw. 0 und aktualisierte Picture-Mode-Werte. Eine Änderung von Property
  41 beweist somit noch keinen abgeschlossenen Abruf oder abgearbeitete
  Folgeschritte.
- Alle Ausführungsschritte bleiben nativ, abgesehen vom bereits qualifizierten
  engen rec_mem-Semaphormodell. Instruktionsquanten setzen denselben Zustand
  fort; es wird nicht bei einem Beobachtungslimit neu gestartet.
- Es laufen Defaults und erklärte Laborzustände, kein vollständiger Boot,
  kein UI-Button-Ereignis, kein physischer Speicherzugriff und keine Bildausgabe.

## Konsequenz für die Integration

Ein zusätzlicher Look braucht einen eigenen Rückkehrzustand parallel zu Bank 0.
Er muss beim ersten temporären Myset-Aufruf gesichert, bei weiteren Myset-
Wechseln erhalten und beim Zurückschalten wiederhergestellt werden. Der Hook
darf weder unbekannte Kennungen noch eine Zwischenänderung von Property 41
als erfolgreichen Preset-Aufruf interpretieren. Die verbleibenden Original-
Callbacks und deren Rückkehrvertrag sind vor dem Einbau zu qualifizieren.

```sh
PYTHONPATH=. python3 -m e120_lab.myset_recall \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-myset-recall.json
```

`passed=true` bedeutet, dass die genannten Kopier-, Reihenfolge-, ABI- und
Grenzerwartungen erfüllt sind. `full_recall_qualified=false` bleibt ausdrücklich
gesetzt. Es wird kein Firmware-Container erzeugt.
