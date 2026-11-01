# Eigener Start-/Auswahl-/Stop-Lebenszyklus

[`preset_runtime.s`](asm/preset_runtime.s), [native Probe](preset_runtime.py),
[Ergebnis](evidence/preset-runtime.json).

Das gemeinsame Modul enthält jetzt einen expliziten CPU0-Task-Aufrufweg, der
die beiden nativen SourceOwner selbst anlegt, die Grundlage erzeugt, Rezepte
auswählt und die Verwaltung wieder beendet. Die Anwendung ruft nicht mehr
zwischen diesen Schritten einzelne Konstruktoren aus Python auf.
Die Heap-Ergebnisse bleiben ausdrücklich modelliert; kein Kamerazugriff.

Die Verwaltung besitzt inzwischen auch eine [eigene unveränderliche Rezeptbank](OWNED-RECIPE-BANK.md).
Sie wird einmal pro Laufzeit installiert, unabhängig vom Lesepuffer ausgewählt
und beim Stop zusammen mit den Ownern freigegeben.

[Prepare/Finish](PRESET-TRANSACTION.md) ergänzt einen vorbereiteten Wechsel.
Stop bleibt bei einer laufenden Vorbereitung gesperrt, ist nach einem ausdrücklich
gekennzeichneten späten Aktivierungsfehler aber zur eigenen Freigabe zulässig.

## Vertrag

Alle Laufzeit-APIs verwenden Caller-Frame 64 und `[d2,d3,a2,a3]`.

| API | Eingabe | Verhalten |
| --- | --- | --- |
| `preset_runtime_start` | a0: unveränderlicher originaler Auftrag, d0: 1116 | Beide Owner mit `0x60482f13` anlegen; Basis nativ erzeugen; erst danach Zustand ready veröffentlichen. |
| `preset_runtime_choose` | a0: unveränderliche Rezeptbank, d0: Größe, d1: private ID | Bankprüfung und Auswahl mit den verwalteten Ownern ausführen. |
| `preset_runtime_stop` | keine | Eigene Auswahlreferenz lösen und beide Owner über `0x60483148` freigeben; zusätzliche Leser verhindern Stop. |

Ein zusätzlicher 32-Byte-Datensatz liegt bei `0x60663fe0`, direkt hinter der
480-Byte-Bildregistry und noch innerhalb des bisherigen Abschnittsendes
`0x60664000`. Der Kandidat liefert ihn anfangs ausdrücklich als null. Die
Lade-/Konstruktorprobe bestätigt diesen Zustand. Das Modul umfasst 7560 Bytes;
Ladebereich und frühe Gates wurden nicht vergrößert.

Der Datensatz enthält Zustand, Basis-/Ziel-Owner, eigene Rezeptbank, letztes Start-/
Auswahl-/Installergebnis, zuletzt erfolgreich gewählte ID, vorbereitete ID und ein Reservewort.
Die letzte ID ist **kein** Beweis einer aktuell wirksamen Auswahl: normale
Olympus-Moduswechsel können die eigene Auswahl inzwischen deaktiviert haben.
Zustände sind idle=0, starting=1, ready=2, stopping=3, selecting=4, installing=5, importing=6, pending=7, finishing=8 und late-failure=9.

Die Zustandsübernahme sperrt lokal Interrupts und lehnt CPU1/CPU2 sowie bereits
deaktivierte Interrupts ab. Sie ist kein Nachweis einer allgemeinen
Inter-CPU-Sperre. Andere Aufrufer dürfen die privaten Owner nicht außerhalb
des Vertrags verändern. Der Konstruktor verwendet den bislang qualifizierten
privaten Descriptor `{0,0,0x100}`; diese Owner werden nicht an den komplizierten
ursprünglichen Preview-/Owner-Updateweg übergeben.

## Bestätigte Fälle

Der native Lauf führt 3.661.084 Instruktionen aus und bestätigt:

- Fehler der ersten oder zweiten Owner-Allokation: `0x9ec3`, keine verbleibende
  Allokation, keine Veröffentlichung eines halbfertigen Zustands.
- Abgewiesene Basisanfrage: `0x9ec2`, beide zuvor angelegten Owner werden nativ
  zerstört. Der Fehlerstatus überlebt die Aufräumaufrufe.
- Erneuter Start während der ersten Allokation und Start im ready-Zustand:
  abgewiesen ohne weitere Allokation oder Veränderung des aktiven Zustands.
- Stop von CPU1/CPU2: abgewiesen ohne Zustandsänderung.
- Ein zusätzlich gehaltener Ziel-Owner-Leser blockiert Stop. Nach Freigabe des
  Lesers werden eigene Auswahlreferenz und beide Owner korrekt entfernt.
- Zwei vorher erfasste Bildrezepte überleben das Entfernen beider Owner aus
  der Emulatorabbildung. Erst danach werden ihre Jobs konstruiert, vorbereitet
  und durch alle drei Farb-/Korn-Konfigurationsstufen geführt. WB, HSL, Korn
  und eigene Tonkurve bleiben korrekt. Native Fehlerbereinigung und Bildfreigabe
  hinterlassen keine Allokationen.
- Anschließender Neustart und Wahl von Rezept 3 funktionieren. Eine beschädigte
  Bank erhält die vorherige Auswahl und hält die Verwaltung nicht gesperrt.
  Der abschließende Stop hinterlässt wieder null lebende Allokationen.

Die initial vom älteren Fixture erzeugten Owner werden vor diesem Lauf über
Originaldestruktoren entfernt. Die gezählten Tests beginnen ohne lebende Owner.
Speicheranforderungen und Freigaben werden nur an ihren exakten Original-
Rückkehradressen modelliert und anschließend sofort ausgemappt.

## Noch offen

Es gibt keinen automatischen Start-, Myset-, Menü- oder Kamera-Taskanschluss.
Der ursprüngliche 1116-Byte-Auftrag stammt weiterhin aus dem Packer-Labor.
Der explizite [kombinierte Dateiimport](RUNTIME-BANK-IMPORT.md) ist vorhanden;
automatische Medienbereitschaft, dauerhafte Bank-/Myset-Zuordnung,
vollständige RTOS-/Inter-CPU-Abläufe und Power-/Reload-Lebensdauer fehlen.
Ein unerwarteter nichtleerer idle-Datensatz wird nicht durch blindes Freigeben
unbekannter Pointer repariert; dieser Fehler bleibt zur Untersuchung gesperrt.

Der Renderlauf endet weiterhin am echten Original-Pufferfehler `0x9ec3`;
erfolgreiche JPEGs werden nicht simuliert. Physischer Ladeort, Recovery und
Kameratestfreigabe bleiben unqualifiziert. Für die Bedienung wird der
[Myset-Anschluss](MYSET-INTEGRATION.md) priorisiert.

```sh
PYTHONPATH=. python3 -m e120_lab.preset_runtime \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-preset-runtime
```
