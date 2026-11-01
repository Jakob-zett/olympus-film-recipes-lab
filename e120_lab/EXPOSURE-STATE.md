# Originale Belichtungsverwaltung im Myset-Ablauf

Die Vorstufe `0x602991f1` verändert bereits die Einstellungsbank und ruft danach
`0x605b3285` auf. Ein erfolgreicher Myset-Abschluss war bislang nicht nachgewiesen,
weil die Probe vor dieser Belichtungsfunktion stoppte. Der erweiterte Lauf führt
sie nun mit begrenztem, ausdrücklich beschriebenem Zustand aus. Er ersetzt die
Funktion nicht durch einen erfolgreichen Rückgabewert.

Nachweise: [Initialisierer mit zwei Füllwerten](evidence/exposure-state.json),
[durchgehender Myset-/Belichtungsaufruf](evidence/myset-exposure.json).

## Reproduzierbare Vorbereitung

[`exposure_state.py`](exposure_state.py) führt den originalen Initialisierer
`0x605ad611` vollständig aus. Seine 127 Bindungen bei `0x605ad789..0x605ae0d8`
werden gegen die originale Record-ID und den durch das bestehende Labor
aufgebauten Directory-Eintrag geprüft. Die Daten stammen weiterhin aus
Firmware-Defaults; gerätespezifische gespeicherte Werte sind nicht bekannt.

Der Task-Prolog `0x605ae0db..0x605ae105` läuft auf einem getrennten, erhaltenen
Stack. Er erzeugt den Zeiger bei `0x618aa08c` und löscht die ersten fünf
Kontextbytes. Empfang und Verarbeitung echter Task-Nachrichten werden dadurch
nicht behauptet. Insbesondere ist ein gelöschter Kontext noch kein vollständig
gestarteter Belichtungstask.

Die Aufnahmeabfrage `0x6023e675` benötigt außerdem `0x61848332`. Die Probe leitet
den Wert 0 aus den Original-Resetstores `0x6023ce11..0x6023ce1e` ab und stellt
anschließend ausschließlich dieses Byte lesend bereit. Andere Felder dieses
Subsystems werden nicht pauschal genullt. Der Resetwert ist ein Laborszenario,
kein gemessener Bereitschaftszustand der Kamera.

## Keine zufälligen Zustände aus uninitialisiertem Speicher

Der Initialisierer schreibt nicht den gesamten reservierten Bereich. Eine
Prüfung seiner 170 direkten Stores sowie der beiden Schleifen und beiden
Speicherfüllungen ermittelt die tatsächlich beschriebenen Bytes. Unbeschriebene
Lücken müssen den ursprünglichen Füllwert behalten und werden anschließend
vollständig aus dem lesbaren Speicher entfernt:

| Bereich | Initialisiert und erhalten | Entfernte Lücken |
| --- | ---: | ---: |
| `0x618aa090..0x618aa5c4` | 1012 Bytes | 320 Bytes |
| `0xa1c48fc8..0xa1c48fce` | 5 Bytes | 1 Byte |

Die eigenständige Qualifikation wiederholt den Aufbau mit Füllwerten `0xa5`
und `0x5a`, vergleicht alle erhaltenen Daten und prüft, dass drei exemplarische
Lücken tatsächlich nicht lesbar sind. Das ist eine Prüfung dieses begrenzten
Aufbaus, kein Beweis aller Kamera-Startzustände.

### Zusätzliches Szenario: angeforderter Speicherstart

Der Originalaufruf bei `0x60027086..0x60027092` fordert über `0x60027851` das
Löschen von `0x61829000..0x61b83a40` an. Die bereits vorhandene Probe
[`pool_startup.prove`](pool_startup.py) führt sowohl die Argumentbildung als
auch die sechs DMA-Kommandowörter aus und stoppt vor dem ersten unbekannten
Hardwarestatus. Der gesamte Bereich der Belichtungsverwaltung einschließlich
`0x618aa1a4` liegt innerhalb des angeforderten Bulk-Löschbereichs.

Das neue, **optionale** Szenario `--exposure-startup-clear` nimmt für genau
die Belichtungsglobals `0x618aa090..0x618aa5c4` an, dass dieser Löschauftrag
erfolgreich abgeschlossen wurde. Es setzt den Bereich **vor** dem originalen
Modulinitialisierer auf null. Dessen spätere native Writes werden unverändert
ausgeführt; bestehende Settings-Datensätze werden nicht nachträglich gelöscht.
Die 320 Lücken dieses Bereichs dürfen in diesem Szenario lesbar bleiben.
Das getrennte kleine Feld außerhalb des nachgewiesenen Clear-Bereichs behält
seine bisherige Behandlung; dessen uninitialisiertes Byte bleibt unzugänglich.

Das ist ein begründetes Startmodell, keine tatsächlich ausgeführte DMA oder
Bestätigung des heutigen Kamerazustands. Die Variante ohne das Flag bleibt
als strengere Gegenprobe bestehen. Ein Wert aus einer späteren Aufnahmenachricht
darf nicht durch dieses Startmodell überschrieben werden.

Der [verbundene Lauf mit diesem Modell](evidence/myset-exposure-startup-clear.json)
erreicht nach 11.353.775 Originalinstruktionen den Getter `0x60582a87` und stoppt
beim Lesen von `0xa1c47ccc`. Die vorherige Grenze `0x618aa1a4` ist damit passiert;
der Core ist weiterhin nicht zurückgekehrt und hält noch die Belichtungs-Sperre.

### Originaler Konfigurationsring

Das neue Statusbyte ist der Index eines Rings aus drei 24-Byte-Blöcken bei
`0xa1c47c84`. Der ursprüngliche Modulstart ruft bei `0x60581d9a` den
Initialisierer `0x60582ade` mit Argument 3 auf. Dieser verwendet den zehnten
Fallback-Eintrag der ROM-Tabelle bei `0x60631cb0`, löscht die Flags an +1..+7,
kopiert den Block in alle drei Slots und setzt Index 0 sowie Statuswort 3.
Das ist ein Konfigurationszustand; eine genaue visuelle Bedeutung wird den
Tabellenkennungen hier nicht zugeschrieben.

[`exposure_context.py`](exposure_context.py) prüft diesen Originalcode in
kleinen, exakt abgegrenzten Code-/Tabellenfenstern. Zwei Füllwerte ergeben
identische Initialisierung; zwölf Getter-Fälle prüfen aktuellen und vorherigen
Slot bei den gültigen Indizes 0/1/2 ohne Datenänderung.
[Nachweis](evidence/exposure-context.json).

`--exposure-context` fügt diesen nativen Reset zum verbundenen Myset-Prüfweg
hinzu. Der [erweiterte Lauf](evidence/myset-exposure-context.json) erreicht
11.354.457 Originalinstruktionen und stoppt im Getter `0x602b5c27` an
`0x61869788`. Der Konfigurationsring wird somit passiert; vollständiger
Modulstart, spätere Live-Updates und ein zurückgekehrter Myset-Core bleiben offen.

### Softwarezustand der Ladesteuerung

Die Originaldiagnose bezeichnet `0x61869788` als `charge_state` und
`0x6186978e` als `charge_err_counter`. [`charge_state.py`](charge_state.py)
führt den Reset `0x602b5c30` und Getter `0x602b5c27` in begrenzten nativen
Codefenstern aus. Zwei Füllwerte ergeben null für beide Softwarewörter;
vier Getter-Fälle geben die vorgegebenen 16-Bit-Werte unverändert zurück.
[Nachweis](evidence/charge-state.json).

`--charge-reset` stellt ausschließlich diese originalen Resetwerte lesend
für die Fortsetzung bereit. Spätere Änderungen müssen ausdrücklich untersucht
werden. Es wird kein physischer Ladezustand, kein erfolgreicher Ladevorgang
und kein vollständiger Start dieses Subsystems simuliert. Der
[um diese Voraussetzung erweiterte Lauf](evidence/myset-exposure-charge-reset.json)
erreicht 11.355.292 Originalinstruktionen und stoppt im nächsten Zugriff
bei `0x60528398` auf `0xa1c2db94`. Der Myset-Core ist noch nicht zurückgekehrt.
Die Belichtungs-Sperre ist am Stopp weiterhin gehalten. Der nächste offene
Bereich enthält zusammengehörige Statusbytes bei `0xa1c2db94..97`;
ein Initialisierer schreibt die ersten beiden, ein zusätzlicher Zweig liest
auch die anderen beiden. Diese Voraussetzung darf nicht durch pauschales
Nullfüllen ersetzt werden.

### Begrenzter Statusselektor

[`selector_state.py`](selector_state.py) untersucht genau diese vier Bytes.
Der frühe Originalaufruf `0x60021068` fordert über `0x60021408` das Löschen
von `0x61b83a40` bis zum Alias `0xa1c54d18` an. Die sechs DMA-Kommandowörter,
Start-/Clock-Schreibzugriffe und die unbekannte erste Statusabfrage werden
nativ geprüft. Die vier Selektorbytes liegen im angeforderten Bulk-Bereich.
Die DMA-Ausführung selbst bleibt unbekannt.

Das optionale Szenario `--selector-startup` deklariert den erfolgreichen
Löscheffekt nur für diese vier Bytes und führt danach die Originalstores
`0x60527e8b..0x60527e98` für das erste Paar aus. Alle vier Bytes sind anschließend
nur lesend bereitgestellt. Der übrige Modulzustand wird nicht genullt.

Die [Teilprüfung](evidence/selector-state.json) bestätigt die Abfrage mit
beiden ersten Statusbytes null und sechs expliziten Varianten des zweiten
Paars. Sie prüft den geschriebenen Halbwortwert und unberührte Nachbarbytes.
Ein Null-Ausgabezeiger liefert `0x9d05`, ohne die ungemappten Statusbytes zu
lesen. Die genaue Bedeutung der einzelnen Statuswerte und aktive
Operationszweige bleiben offen. Der damit erweiterte Myset-Gesamtlauf läuft
noch; es wird weiterhin kein vollständiger Abruf behauptet.

### TakeFcs-Diagnose und Objektaufbau

Der [Lauf mit Statusselektor](evidence/myset-exposure-selector-startup.json)
erreicht nach 11.358.640 Instruktionen den TakeFcs-Diagnosewrapper bei
`0x6045c742`. [`focus_trace_state.py`](focus_trace_state.py) führt den
ursprünglichen Maskenreset `0x60449085..0x6044908c` und den Wrapper selbst aus.
Zwei Resets, zehn Rückläufe mit ungemapptem Textzeiger und drei Gegenproben
sind [geprüft](evidence/focus-trace-state.json). Die tatsächlich beobachtete
Anfrage `0x200` kehrt bei Maske 0 durch Originalcode zurück. Anfragen mit
Maskenbits `0x6` erreichen dagegen auch ohne Trace-Ausgabe einen weiteren
Aufruf; dieser wird ausdrücklich nicht als erfolgreich ersetzt.

Nach dem Diagnosewrapper benötigt der Originalablauf den Objektzeiger
`0xa1c1c3ec`. [`focus_object.py`](focus_object.py) führt dafür
den originalen Taskstart `0x60449185` bis zum ersten Receive bei `0x6006932d`
aus. Er erzeugt den Zeiger auf `0xa1c1c3f0`, setzt 392 Objektbytes und bindet
28 Records. Die Werte einschließlich der unterschiedlichen Byte-/Halbwort-
Defaults und des Nachrichten-Sentinels werden vollständig geprüft.

Der Originalgetter bei `0x605b3c2f` liest außerdem den Nachbarbereich
`0xa1c1c578`. Der Objektaufbau führt deshalb zuvor den Originalprefix
`0x60449085..0x604490a7` aus: Er löscht 32 Bereichsbytes und neun Kontrollbytes.
Zwei Füllwerte bestätigen sowohl diesen Prefix als auch Objekt und Record-
Bindungen. [Erweiterte Prüfung](evidence/focus-object-preinit.json).

`--focus-object` verwendet jetzt diese Kombination. Sie hält weiterhin vor
dem ersten Nachrichtenempfang an und lässt den dafür angelegten Stack bestehen.
Die späteren Mappingtabellen und Trace-Puffer-Allokationen des Vorinitialisierers
sind nicht ausgeführt. Der gesamte Task, seine späteren Updates und der
vollständige Myset-Abschluss bleiben unqualifiziert.

### Nächste Grenze: Kernelzustand und Exklusion

Der [Lauf mit beiden Focus-Prefixen](evidence/myset-exposure-focus-preinit.json)
erreicht 11.358.930 Instruktionen und stoppt bei `0x60088483` am Lesen von
`0x8ff003fc`. Der Aufrufer ist `0x605a9c70`, Rücksprung `0x605a9c77`, mit
Prioritätsargument 5. Die ursprüngliche Rückgabe wird später bei
`0x605a9c8b` an `0x600884cc` zurückgegeben (Rücksprung `0x605a9c92`).

Der Wrapper unterscheidet die frühe Bootphase vom Marker `0x77777777` des
laufenden Kernels. Im letzteren Fall liest er über die CPU-Konfiguration
Kontext-/Dispatchflags und kann vor der lokalen Maskenänderung zusätzlich
`0x600316cb` aufrufen; Restore kann entsprechend `0x600317b3` auslösen.
Ein pauschales nullgesetztes Bootwort oder die Übernahme des vorhandenen
opaken Memory-Manager-Modells wäre deshalb kein Nachweis für diesen Aufrufer.
Das vorhandene Modell ist auf andere Caller, Argumente und eine zusätzliche
Hardware-Gate-Folge begrenzt und wurde hier nicht erweitert oder umgangen.
Die Kernelvoraussetzungen dieses neuen Paares bleiben zu qualifizieren.

Inzwischen prüft die [separate Kernelprobe](KERNEL-EXCLUSION.md) die Original-
Routinen unter einem ausdrücklich deklarierten CPU0-Task ohne anstehenden
Wechsel. Der verbundene Lauf verlässt das Exklusionspaar vollständig und
erreicht den nächsten noch fehlenden Wert `0x618a1d18`. Ein tatsächlicher
Taskwechsel, voller Boot und erfolgreicher Original-Myset-Abschluss bleiben offen.

## Sperre und tatsächlicher Funktionsaufruf

Die originale Belichtungsfunktion nimmt Semaphore 26. Das explizite,
konkurrenzfreie Modell akzeptiert nur die nachgewiesenen Aufruf-/Rückkehrpaare
`0x605b32ba → 0x605b32ce` und `0x605b3306 → 0x605b331a`, den ursprünglichen
Frame und Timeout -1. Andere Aufrufer, verschachtelte Übernahmen und fremde
Freigaben werden abgewiesen. Sechs Unit-Tests prüfen diese Grenze; sie belegen
keine echte RTOS-Synchronisation.

Ein Stopp innerhalb der Funktion darf die gehaltene Sperre nicht künstlich
freigeben. Der Bericht nennt sowohl die ausgeführten Übernahmen/Freigaben
als auch eine gegebenenfalls verbleibende Sperre und den konkreten Fehler.

## Offene Ereignisbindung

Das nicht initialisierte Byte `0x618aa1a4` wird bei `0x605aeeb7` aus Byte 36
eines Eingabepakets übernommen. Die lokale Dispatchtabelle bei `0x60643330`
ordnet Nachricht `0x400` dem Zweig `0x605ae1fb` und damit dem Handler
`0x605aeeb3` zu. Der Getter `0x605b49af` liest dieses Byte. Sein Wert und die
vorherige Ereignisfolge dürfen nicht aus dem Speicherfüllwert oder einem
gewünschten Testergebnis abgeleitet werden. Eine mögliche allgemeine RAM-
Initialisierung während des Boots ist damit ebenfalls nicht ausgeschlossen;
der zugehörige Löschauftrag ist inzwischen wie oben beschrieben nachgewiesen,
seine Hardwareausführung und die spätere Ereignisfolge bleiben offen.

Der neue verbundene Lauf führt **11.353.371 Originalinstruktionen** aus und
stoppt bei `0x605b49af` am Lesen genau dieses Bytes. Die Bankkopien Save 0,
Load 0, Load 5 bleiben bestätigt. Die Belichtungs-Sperre ist noch gehalten,
der Core noch nicht zurückgekehrt. Der Bericht bezeichnet das als Grenze,
nicht als erfolgreichen Myset-Abruf.

Ein konkreter Absender ist inzwischen im Originalcode gefunden: `0x6023d243`
reserviert 40 Bytes und bereitet Nachricht `0x400` an Queue 101 vor. Die
beobachtete Ableitung des Paketfelds ist:

| Quelle | Paketbyte 36 |
| --- | ---: |
| Wort `0x6184831c` = 2 und Halbwort `0x61848334` = 2 | 2 |
| Wort `0x6184831c` = 2 und anderes Halbwort | 1 |
| Sonst: Wort `0x61848338` hat Bit `0x100` | 3 |
| Sonst | 1 |

Byte 37 bildet Bit `0x2000` aus `0x61848338` auf 0/1 ab. Das ursprüngliche
Eingangsverfahren bei `0x6023ce6e` übernimmt die zugrunde liegenden Werte aus
einem weiteren Paket (Offsets +52, +16 und +8; im Zweig Typ 2 wird das
Flagwort stattdessen gelöscht). Das sind zunächst Disassembly-Befunde.
Quelle und Lebensdauer dieses Eingangspakets, vollständiger Versand/Empfang
sowie die vorausgehende Task-Zustandsfolge sind noch zu qualifizieren.

Die bisherige Myset-Kopierreihenfolge bleibt geprüft. Die vollständige Rückkehr
des Einstellungswechsels, Verbindung zur privaten Rezeptveröffentlichung,
wirkliche Aufnahme und Kamera-Ladefreigabe bleiben offen.

## Ausführen

```sh
PYTHONPATH=. python3 -m e120_lab.exposure_state \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-exposure-state.json

PYTHONPATH=. python3 -m e120_lab.myset_ui_route --prestage --continue-exposure \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-myset-exposure.json

PYTHONPATH=. python3 -m e120_lab.exposure_state --startup-clear \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-exposure-startup-clear.json

PYTHONPATH=. python3 -m e120_lab.myset_ui_route --prestage --continue-exposure \
  --exposure-startup-clear \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-myset-exposure-startup-clear.json

PYTHONPATH=. python3 -m e120_lab.exposure_context \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-exposure-context.json

PYTHONPATH=. python3 -m e120_lab.myset_ui_route --prestage --continue-exposure \
  --exposure-startup-clear --exposure-context \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-myset-exposure-context.json

PYTHONPATH=. python3 -m e120_lab.charge_state \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-charge-state.json

PYTHONPATH=. python3 -m e120_lab.myset_ui_route --prestage --continue-exposure \
  --exposure-startup-clear --exposure-context --charge-reset \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-myset-exposure-charge-reset.json

PYTHONPATH=. python3 -m e120_lab.selector_state \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-selector-state.json

PYTHONPATH=. python3 -m e120_lab.myset_ui_route --prestage --continue-exposure \
  --exposure-startup-clear --exposure-context --charge-reset --selector-startup \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-myset-exposure-selector.json

PYTHONPATH=. python3 -m e120_lab.focus_trace_state \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-focus-trace-state.json

PYTHONPATH=. python3 -m e120_lab.focus_object \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-focus-object.json

PYTHONPATH=. python3 -m e120_lab.myset_ui_route --prestage --continue-exposure \
  --exposure-startup-clear --exposure-context --charge-reset --selector-startup \
  --focus-trace-reset --focus-object \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-myset-focus-object.json
```

Keine Kamera-, Medien- oder Firmware-Update-Zugriffe.
