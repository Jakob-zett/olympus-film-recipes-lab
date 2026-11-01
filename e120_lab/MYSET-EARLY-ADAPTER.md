# Nativer früher Myset-Adapter mit echtem Prepare und Cancel

Der [Assembler-Prototyp](asm/myset_early_adapter.s) bereitet die private
Rezepttransaktion vor, bevor der unveränderte originale Core `0x602991f1`
betreten wird. Er ist separat und im gemeinsamen Laborkandidaten verlinkt.
Die [UI-Brücke](MYSET-UI-GATES.md) erreicht ihn an der gepatchten Original-
Callsite; es gibt weiterhin keine Freigabe für eine Kamera.

## Tatsächlicher Aufrufvertrag

Die Callsite `0x6071b125` verwendet `[d2,d3],16`. Der Adapter behält dieses
ABI bei und reserviert zusätzlich 20 eigene lokale Stackbytes. Auch der
Original-Core wird mit `[d2,d3],16` aufgerufen. Die bereits geprüften privaten
Runtime-Funktionen verwenden ihre jeweiligen eigenen Aufrufrahmen.

CPU0 und aktivierte Interrupts werden vor einer privaten Zustandsänderung
geprüft. Ein kurzer lokaler Interruptschutz sichert die Belegung des
Adapter-Busy-Worts. Die Keys 53, 54 und 55 werden auf die privaten IDs 1, 2
und 3 abgebildet. Key 56 bereitet ID 0 (Entbindung) vor. Bei vollständig inaktiver Runtime
und leerer Auswahl läuft er ohne privaten Start direkt über den Original-Core.
Fremde Keys werden abgewiesen; eine private ID 4 existiert nicht.

Falls noch keine Runtime existiert, startet der Adapter sie über den echten
eingebetteten Startaufruf. Nichtleere Rückkehrinformation bei inaktiver Runtime
wird abgewiesen; sie darf nicht unbemerkt einen Neustart überleben.

Vor `prepare_owned` sichert der Adapter jetzt die vorherige private Auswahl
über `myset_return_save_previous`. Eine neue Sicherung verlangt eine leere
History und Current[41] = 0. Das entspricht der Originalbedingung bei
`0x6029e938..0x6029e94b`: Bank 0 wird vor dem Laden eines nichtnull Zieles nur
bei bisheriger Bank 0 gesichert. Eine vorhandene Phase-3-History wird bei
Current[41] = 1..8 nur nach erneutem Vergleich ihrer Bank-0-Prüfsumme beibehalten. Widersprüchliche Kombinationen werden abgewiesen;
eine fehlende Vorgeschichte wird nicht aus der aktuellen Zielbank erfunden.
Dies ist eine Zulassungsbedingung, kein Nachweis des späteren Gesamterfolgs.

Ein eigenes lokales Wort merkt, ob genau dieser Aufruf die History erzeugt
hat. Nach erfolgreichem Cancel einer echten Original-Inhibit-Ablehnung oder
einer Prepare-Ablehnung im wieder bereiten Runtime-Zustand wird nur diese
neue History entfernt. Eine bereits vorher bestehende Sicherung bleibt
unverändert. Bei unbekanntem Ausgang beziehungsweise Fehler nach Teiländerung
bleiben History und Fehlerzustand erhalten.
Nur nach erfolgreichem `prepare_owned`, im Zustand 7, wird der Original-Core betreten.
Der [Bank-Save-Anschluss](MYSET-RESTORE-FLOW.md) bestätigt während dieses
Originalpfads die tatsächliche Bank-0-Kopie durch vollständigen Vergleich und
CRC32. Nur diese Bestätigung setzt die neue History auf Phase 3. Ein äußerer
Nullstatus ohne bestätigte Kopie bleibt ein Fehler-/Pending-Zustand. Ein Null-Rückgabewert des
Originals bleibt pending; hier findet keine private Veröffentlichung statt.
Nur der belegte originale Inhibit-Rückgabewert 1 löst `finish(cancel)` aus.
Andere Ausgänge beziehungsweise ein fehlgeschlagener Cancel bleiben als
Fehler `0x9ec5` erkennbar.

## Native Nachweise

[myset_early_adapter.py](myset_early_adapter.py) verwendet die echte verlinkte
Runtime, ihre Bank-/Owner-Verwaltung und die wirklichen Capture-Hooks. Prepare,
Finish und der Original-Core werden nicht durch erfolgreiche Rückgabewerte
ersetzt. Die bestehenden Heap-/Cache-/Semaphore-Fixtures bleiben kenntlich.

Der [History-Bericht](evidence/myset-early-history.json) verwendet den
gezielten Modus `--scope history`. Er prüft fehlende Vorgeschichte, verworfene
Vorbereitung, Erhalt von A als Rückkehrziel bei aktuell ausgewähltem B und
abgewiesenem C, widersprüchliche Bankwerte sowie eine gestoppte Runtime mit
alter History. CPU-/IRQ-Abweisung, fremde Keys, eine fremde Pending-Transaktion,
inaktiver vierter Myset, erneuter Start und vollständiges Aufräumen sind enthalten.

Die [gemeinsame Callsite-Probe](evidence/joint-myset-flow.json) beobachtet
zusätzlich die automatische Sicherung vor dem Original-Core und kontrolliert
Stack, Übergabe, gesamten vorbereiteten Farb-/Ton-/WB-/Kornblock sowie den
nativen Cancel mit gelöschter neuer History. Sie beginnt an der tatsächlichen
gepatchten Aufrufstelle im gemeinsamen Build.

`--scope all` führt davor auch die bisherigen vier Key-Proben einschließlich
Capture-Sperre und Wiedereintritt aus. Der ältere
[Vier-Key-Bericht](evidence/myset-early-fourth.json) bleibt seinem dokumentierten
Quellstand zugeordnet; er ist kein neuer Gesamterfolgsnachweis. Zwei aktuelle
Gesamtläufe bestanden diesen Teil, scheiterten später aber an falsch gesetzten
Schreibsperren in den Testvorbedingungen. Der korrigierte History-Teil wird
deshalb getrennt ausgeführt; der Bericht kennzeichnet seinen Scope ausdrücklich.

## Offene Grenzen

Der erfolgreiche Original-Myset-Pfad wird nicht ersetzt oder behauptet.
Später Dispatcher und private Rückkehr besitzen separate, begrenzte Proben.
Der vollständige Originalablauf des vierten Mysets sowie Fehler nach früher
Stock-Mutation bleiben offen. Der späte Anschluss ist separat in
[MYSET-LATE-ADAPTER.md](MYSET-LATE-ADAPTER.md) dokumentiert. Der ursprüngliche UI-Helfer kann Ablehnungen weiterhin hinter
Status null verstecken; der Prototyp ist deshalb nicht als fertiger UI-Hook
freigegeben. Physische Platzierung und Kamera-Task-Synchronisation sind ebenfalls
nicht qualifiziert. Bankwechsel bei laufender Runtime und History über
Neustarts sind nicht unterstützt. Start aus einer bereits aktiven nativen
Myset-Bank ohne passende History wird abgewiesen. Es wurde keine Kamera
angesprochen oder Firmware exportiert.

```sh
PYTHONPATH=. python3 -m e120_lab.myset_early_adapter \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json \
  --scope history \
  --out generated/new-myset-early-adapter
```
