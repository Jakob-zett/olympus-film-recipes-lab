# E120: Presetblöcke halten, umschalten und wiederverwenden

Stand: 31.10.2026. [Implementierung](preset_publication.py),
[nativer Prüfbericht](evidence/preset-publication.json).

Die vorherige [Transportprobe](PRESET-TRANSPORT.md) verwendete vorbereitete
Besitzerfelder. Jetzt laufen der originale Besitzer-Konstruktor, die Auswahl
eines freien Arbeitsblocks, Veröffentlichung, Referenzzählung sowie zwei
überlappende Bildaufträge auf demselben erhaltenen Speicherzustand.

**Ergebnis:** In den geprüften Szenarien behalten beide offenen Aufträge den
alten Farb-/Tonwertblock. Eine ausstehende Umschaltung verändert ihn nicht.
Erst nach der letzten Freigabe veröffentlicht der native Code den neuen Block.
Der folgende Bildauftrag übernimmt diesen. Das ist ein begrenzter Nachweis
im Emulator, noch keine zusätzliche Kamera-Menüauswahl oder fertige Firmware.

## Tatsächlich ausgeführte Originalfunktionen

| Funktion | Adresse | Beleg |
| --- | --- | --- |
| Besitzer-Konstruktor | `0x60482f13` | Fordert 14672 Bytes an; initialisiert Verwaltung und interne Zeiger |
| Freien Arbeitsblock wählen | `0x604831b5` | Drei Blöcke ab Besitzer +1640 mit Abstand 4184; schließt belegte Rollen aus |
| Veröffentlichen | `0x60483209` | Wartet bei Referenzen; ersetzt aktuellen Zeiger erst bei Zähler 0 |
| Referenz erwerben | `0x604831a1 → 0x6048325c` | Erhöht Zähler und liefert aktuellen Block |
| Referenz freigeben | `0x604831ab → 0x6048326d` | Verringert Zähler; Job-Ausschnitt löscht den gebundenen Zeiger |
| Interruptmaske sperren/freigeben | `0x60088500/0x6008850a` | Originale PSW-Befehle laufen, keine modellierten Lock-Ergebnisse |

Die drei Arbeitsblöcke sind **keine drei dauerhaft gespeicherten Benutzerpresets**.
Sie dienen der Verarbeitung und Veröffentlichung. Die eigentliche Bibliothek
benannter Presets und ihre Speicherung fehlen weiterhin.

Der Konstruktor läuft ab seinem echten Einstieg. Nur das Ergebnis der exakt
geprüften Allokation von 14672 Bytes wird durch Laborspeicher ersetzt. Ein
zusätzlicher Fehlversuch gibt null zurück und verlangt, dass kein Byte des
vorgesehenen Besitzers verändert wird. Der reale Heap-Allokator wird damit
nicht als qualifiziert behauptet.

Nicht initialisierte Daten bleiben mit `0xa5` bzw. `0x5a` markiert. Das Labor
setzt den gesamten Besitzer nicht stillschweigend auf null. Private Nutzdaten
werden erst in einen nativ ausgewählten, inaktiven Block geschrieben.

## Zwei offene Aufträge und ein ausstehender Wechsel

Jeder der zwei Anfangsmusterfälle führt denselben Ablauf aus:

1. Einen freien Block nativ wählen, Testvektor A bereitstellen und nativ
   veröffentlichen.
2. Zwei getrennte Jobs erwerben A. Originaler Packer, Quellkopie und
   Operation-Record-Verknüpfung laufen mit ihren tatsächlichen, getrennten
   Laboradressen. Beide Requests zeigen auf A; Referenzzähler ist 2.
3. Der originale vollständige Konfigurationsaufruf erzeugt für beide Jobs
   gleiche Farbkonfigurationen. Bereits berechnete WB-Gains bleiben im Request.
4. B wird in einen anderen, nativ ausgewählten Block vorbereitet. Der
   Veröffentlichungsversuch hält bei `0x6003172b` vor einer Warteanforderung
   mit Argument 1. Aktiver Block, Pending-Zeiger und alle Besitzerbytes bleiben
   gleich. Beide alten Jobs erzeugen weiterhin exakt ihre vorherigen Ergebnisse.
5. Job 1 gibt seinen Besitz nativ frei. Zähler 1: Veröffentlichung wartet
   weiterhin; Job 2 bleibt unverändert.
6. Job 2 gibt frei. Zähler 0: ein neuer nativer Veröffentlichungsaufruf übernimmt
   B und leert den Staging-Zeiger. Der bisherige A-Nutzdatenblock bleibt gleich.
7. Job 3 erwirbt B. Seine Konfiguration entspricht B. Der ehemalige A-Block
   ist wieder auswählbar; seine Reservierung verändert Job 3 nicht.
8. Nach Job 3 steht der Zähler wieder auf null.

Die wartenden Aufrufe werden **nicht** als echte RTOS-Ausführung fortgesetzt:
Die Probe stoppt vor dem Delay, verwirft diesen Aufrufrahmen und versucht nach
nativen Freigaben mit einem frischen Rahmen erneut zu veröffentlichen. Sie
behauptet keine gemessene Wartezeit, tatsächliche Task-Umschaltung oder reale
Pixel-Fertigstellung. Eine Testfreigabe relinquiert nur den modellierten Besitz.

## Weitere Gegenproben

- **64 Belegungsszenarien:** Die Rollen „aktuell“, „vorbereitet“ und „weiterer
  Arbeitsblock“ sind jeweils leer oder einer von drei Blöcken. Der native
  Selektor wählt genau den ersten unbenutzten Block; bei Vollbelegung liefert
  er null/Fehlschlag. Der Besitzerinhalt bleibt dabei unverändert.
- **Bedingtes Veröffentlichen:** Argument 0 ersetzt keinen vorhandenen aktuellen
  Block. Bei bisher leerem Current setzt es ihn, behält aber den Staging-Zeiger.
  Argument 1 hat den anderen, oben geprüften Ersetzungsvertrag.
- **Zählergrenzen:** Die niedrigen Erwerbs-/Freigabefunktionen verhindern weder
  Überlauf 65535→0 noch Freigabe ohne Erwerb 0→65535. Diese absichtlich ungültigen
  Aufrufe sind als Negativbefunde festgehalten. Echte Aufnahmepfade müssen
  Erwerb und Freigabe korrekt paaren; das Labor verweigert doppelte Freigaben.

Die Interruptfunktionen setzen nur das lokale PSW-Bit `0x800`. Daraus wird kein
Schutz vor allen CPUs, Interrupts oder beliebigen konkurrierenden Aufrufern
abgeleitet. Insbesondere ist die low-level Erwerbsroutine selbst keine neue
vollständige Transaktion.

## Was der neue Code noch nicht macht

Der Laborcompiler füllt den ausgewählten Block mit eigenen, schreibgeschützten
Vorlagen. Er ersetzt nicht die komplette native Erzeugung dieser Bildparameter.
Die Daten passen einschließlich der vollen HSL-Leseenden und der Tonkurve in
den ausgewählten 4184-Byte-Block; außerhalb der drei vorgesehenen Bereiche
bleiben die Bytes erhalten.

WB wird bisher separat vor dem Packen vorbereitet. Das Experiment belegt,
dass diese Werte bei einem ausstehenden Farbprofilwechsel nicht nachträglich
verändert werden. **Eine atomare Auswahl eines ganzen Rezepts mit Farbe, WB,
Tonwerten und Körnung ist damit noch nicht implementiert.**

Körnung, Live-View, Sensorverarbeitung, JPEG-Ausgabe, LUT-Cachewechsel auf echter
Hardware, Menüeinträge, nichtflüchtige Speicherung und Recovery bleiben offen.
Die Originalfirmware auf dem Datenträger wird nicht geändert; kein Kamerazugriff.

## Nächster konkreter Eingriff

Die Presetwahl muss den realen Erzeuger der Bildparameter speisen, sodass WB,
Farb-/Tonwertblock und später der Kornpfad aus derselben Auswahl stammen.
Als Einstieg dienen der native Parameterproduzent `0x6047fd3d` und sein
Besitzer-/Vorbereitungsweg um `0x6048327a`. Erst anschließend soll eine
zusätzliche Auswahl im Kameramenü an diese gemeinsame Quelle gebunden werden.
Die vorhandenen drei Verarbeitungsblöcke dürfen dabei nicht als freie
Benutzerprofil-Speicherplätze umgedeutet werden.

```sh
python3 -m e120_lab.preset_publication \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/preset-publication-new.json
```

Der Bericht enthält die ausgeführten Schritte, Grenzen, Quell-/Emulatorhashes
und ausdrücklich den einzigen modellierten Service: die Labor-Allokation.
