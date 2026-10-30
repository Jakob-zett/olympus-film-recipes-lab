# E120: vollständiger Rücklauf des Modus-Setters unter enger Sperrannahme

[Native Ablaufprobe](edit_roundtrip.py), [begrenztes Sperrmodell](rec_mem_lock.py),
[Ergebnisse](evidence/edit-roundtrip.json), [Negativtests des Modells](test_rec_mem_lock.py).

## Was jetzt geprüft wird

Der Originalcode des öffentlichen E120-Modus-Setters `0x6029c270` läuft in der
Offline-Fixture erstmals bis zum Aufrufer zurück. Dabei werden die
Abhängigkeiten und der registrierte Parameter-Refresh ausgeführt. **Zwei
Semaphor-Warte-/Freigabepaare pro Moduswechsel sind ausdrücklich modelliert**;
das Betriebssystem wird damit nicht als nativ initialisiert behauptet.

Zwei unabhängig aufgebaute Zustände mit Query-Bit 9 gleich 0 bzw. 1 führen
jeweils auf demselben Speicherzustand die Folge **1 → 3 → 1** aus:

- Sechs Setter-Aufrufe kehren mit wiederhergestelltem Stack und unveränderten
  gesicherten Registern zurück. Das beobachtete Rückgaberegister enthält 111;
  es wird nicht als dokumentierter allgemeiner Erfolgsstatus interpretiert.
- Die nativen Current-Paare sind `(2, 0) → (5, 1) → (2, 0)`.
  Der originale öffentliche Getter übersetzt sie zurück zu 1, 3 und 1.
- Pro Aufruf wird der vorbereitete Block aus 19 öffentlichen Parametern
  erfasst. Der Parameter-Refresh kehrt zurück; anschließend werden alle
  **114 Parameterwerte** insgesamt über den originalen öffentlichen Getter
  ausgelesen und mit dem jeweiligen vorbereiteten Wert verglichen.
- Zusätzlich werden rohe Current-Werte nativ gelesen und mit den LIVE-Zellen
  verglichen. ACTIVE- und gespeicherte Bankdaten bleiben unverändert.
- Jeder modellierte Sperraufruf erhält seine zugehörige Freigabe. Kein
  gehaltener Semaphor bleibt nach einem Setter-Aufruf übrig.

Diese Aussagen betreffen Funktionsaufrufe in der beschriebenen Fixture,
keine ausgeführte Kamera-GUI, Aufnahme oder nichtflüchtige Speicherung.

## Öffentlicher Wert und Rohwert

Der Refresh ruft über die originale Dispatch-Tabelle selbst öffentliche
Setter auf. Eine direkte Gleichsetzung des vorbereiteten Werts mit einem
Record-Byte wäre deshalb falsch. Beispielsweise entspricht Property 105 in
diesen Fixtures dem öffentlichen Wert 1, während Current und LIVE den
Rohwert 0 enthalten. Der originale öffentliche Getter liefert wieder 1.
Die Probe prüft sowohl diese Rückübersetzung als auch die rohe LIVE-Konsistenz.
Es werden daraus keine neuen Reglernamen oder visuellen Eigenschaften abgeleitet.

## Präzise Modellgrenze

Das Modell lässt ausschließlich Semaphor **100** an zwei geprüften
Aufrufpaaren passieren:

| Verwendung | Rücksprung nach Wait-Wrapper | Rücksprung nach Release-Wrapper |
|---|---|---|
| geschützter Initialisierungsabschnitt | `0x604f9c10` | `0x604f9c36` |
| `rec_mem`-Zustandsaktualisierung | `0x604fa161` | `0x604fa201` |

Zusätzlich prüft es die eigentlichen Wrapper-Rücksprünge, die gespeicherten
Stack-Rücksprünge, ID 100, das Warteargument `0xffffffff` und die Reihenfolge.
Andere IDs, Aufrufer, Warteargumente, widersprüchliche Frames, verschachtelte
Anforderungen und Freigaben ohne passende Anforderung werden abgewiesen.
Sechs Host-Testmethoden prüfen diese Grenzen einschließlich negativer Fälle.

Angenommen werden konfliktfreier Erwerb und erfolgreiche Freigabe mit
Rückgabewert 0. Reale Wartezeiten, andere Tasks, Interrupts und das Verhalten
bei Konkurrenz sind nicht modelliert. Es gibt keinen allgemeinen
„Betriebssystem erfolgreich“-Hook und keine Modellantwort für Bildverarbeitung.
Die [strengere Probe ohne Sperrmodell](EDIT-TRACE.md) bleibt erhalten und
stoppt weiterhin am nicht initialisierten Thread-Kontext.

## Nativer Initialisierungsabschnitt

Vor den Edits läuft `0x604f9c02` bis **vor** `0x604f9c36` unter derselben
Sperrannahme. Der Originalcode setzt das Mode-Byte bei `0xa1c27de4` und den
Zeiger bei `0xa1c27de8` zurück; drei dazwischenliegende Padding-Bytes werden
nicht verändert. Anfangsfüllungen `0xa5` und `0x5a` decken ungewollte
Nullvorgaben auf. Der anschließende Initialisierungs-Refresh wird nicht
vorweggenommen; der offene Initialisierer-Stack wird vor dem ersten Edit
verworfen. Es wird kein vollständiger Speicherverwaltungsstart behauptet.

## Bedeutung für zusätzliche Profile

Der Ablauf für bestehende öffentliche Modi ist damit unter klaren
Umgebungsannahmen durchgängig prüfbar. Das ist die Grundlage, um spätere
Erweiterungen auch auf Moduswechsel und Rücklesen zu testen.

**Drei zusätzliche Profile, ihre Menüeinträge, getrennte persistente Slots,
Aufnahme-Snapshots sowie Kornstärke/-größe sind hierdurch noch nicht
implementiert oder qualifiziert.** Es gibt weiterhin keine visuelle
Fuji-Gleichwertigkeitsbehauptung und keine Ladefreigabe. Kamera, Datenträger
und Firmware-Upload wurden nicht angesprochen.

## Reproduktion

```sh
python3 -m e120_lab.edit_roundtrip \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/edit-roundtrip-new.json
python3 -m unittest e120_lab.test_rec_mem_lock -v
```

Der native Bericht enthält die genauen Modelleingriffe sowie Hashes von
Firmware, Quellen und Emulator. Die allgemeinen Offline-/Host-Tests sind
separat in [checks-edit-roundtrip.json](evidence/checks-edit-roundtrip.json)
aufgeführt.
