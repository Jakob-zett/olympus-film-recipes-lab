# E120: native Freigabe, zwei gehaltene Reservierungen und Wiederverwendung

[Probe](grain_reservation_lifetime.py),
[Ergebnisse](evidence/grain-reservation-lifetime.json).

Die Prüfung der ersten Korn-Quellreservierung ist um native Freigabe,
Wiederverwendung und zwei gleichzeitig gehaltene Reservierungen erweitert.
Die Calls laufen seriell auf getrennten Test-Stacks; echte nebenläufige
Tasks werden nicht behauptet. Das enge [Exklusionsmodell](GRAIN-NATIVE-RESERVATION.md)
bleibt Voraussetzung. **Allokationszeiger und Rückgewinnung der Blöcke werden
nicht als Modell-Erfolg vorgegeben.**

## Native Descriptoren und Header

Zwei originale Builder-Präfixe erzeugen die zugehörigen Descriptoren. Sie
werden nach Rückkehr des ersten Reservierungswrappers nicht kopiert oder durch
ersetzte Handles nachgebildet. Die Freigabefunktion `0x60482b6f` erhält jeweils
denselben nativ erzeugten Descriptor und leert ihn an Ort und Stelle.

Die beiden logischen Job-IDs werden nativ registriert. Dabei ist ihre
Zuordnung nicht linear: ID 1 liegt bei `0x6188ef18`, ID 2 bei `0x6188ef68`.
Die Job-Header verwenden weiterhin explizite Callback-Paare; die vollständigen
Job-Konstruktoren und realen Capture-Owner sind nicht Teil der Probe.

Für den zweiten lebenden Puffer erreicht die Firmware den ursprünglichen
Split-Header-Store `0x605095d7`. Vor Bereitstellung weiterer 64 Byte Header-RAM
werden Poolbasis, Blockgröße, freier Bereich, gewählte Adresse und fehlende
Überlappung mit der ersten Reservierung geprüft. Bereits vorhandene Header
werden bei Wiederverwendung nicht vom Host neu gefüllt.

Bild-Nutzdaten bleiben ungemappt. Die pausierten äußeren Builder-Aufrufe
werden nicht als vollständig durchlaufen ausgegeben.

## Geprüfte Folge

Sechs Fälle kombinieren die internen Formatwerte 2, 3 und 4 mit Anfangsfüllung
`0xa5` bzw. `0x5a`. In jedem Fall laufen diese Operationen:

| Schritt | Native Beobachtung | Freie Blöcke |
|---|---|---:|
| A reservieren | Zeiger `0xb6a8be40`, 49 Blöcke | 4047 |
| B reservieren | Zeiger `0xb6846040`, weitere 49 Blöcke; keine Überlappung | 3998 |
| A freigeben | A-Descriptor wird geleert; B-Descriptor und sein belegter Header bleiben gültig | 4047 |
| A erneut freigeben | bereits leerer Descriptor; kein Backend-/Exklusionsaufruf und keine Zähleränderung | 4047 |
| B freigeben | alle Testblöcke zurückgewonnen | 4096 |
| A erneut reservieren | derselbe obere Bereich wird nativ wiederverwendet | 4047 |
| A abschließend freigeben | vollständiger freier Bereich wiederhergestellt | 4096 |

Nach dem Freigeben beider Puffer und nach der letzten Freigabe beschreibt der
native freie Header bei `0xaaed1c00` wieder den zusammenhängenden Bereich
`[0,4096)` mit Freizustand 0. Die Probe prüft somit nicht nur einen Gesamtzähler.

Insgesamt bestehen **18 Reservierungen und 18 echte Rückgewinnungen** in den
positiven Fällen sowie sechs No-op-Prüfungen für leere Descriptoren. Andere
Pool-Descriptoren dürfen sich nicht verändern. Software-Sperrbytes und das
begrenzte Exklusionsmodell müssen nach jeder abgeschlossenen Operation frei sein.

## Wichtige Gegenprobe: leer ist nicht automatisch freigegeben

Eine zusätzliche private Fixture reserviert A korrekt und entfernt danach
absichtlich seinen Job-Callback. Der originale Free-Wrapper leert trotzdem
den 84-Byte-Descriptor. Der Pool bleibt jedoch bei 4047 freien Blöcken, und
der native Header kennzeichnet die 49 Blöcke weiter als belegt. Es wird kein
Backend-Freigabepfad ausgeführt.

Daraus folgt für die Integration: **Das Nullsetzen des Descriptors oder ein
unauffälliger Wrapper-Rückgabewert beweist keine Rückgewinnung.** Die gültige
Callback-Bindung und die tatsächliche Poolbilanz müssen erhalten bleiben.
Diese absichtlich ungültige Fixture ist kein Fehler- oder Leakbericht über
eine reale Kamera. Ihre verbliebene Reservierung existiert nur im privaten
Emulatormodell.

## Grenzen

Die reservierte Quellgröße bleibt in allen Fällen `0x240400`; andere Größen,
Allocator-Klassen und beliebige Fragmentierungsfolgen werden nicht verallgemeinert.
Zieltextur, Resource-Transfer in die Nutzdaten, ISP-Pixel, echte parallele Clients
und vollständige Cache-/Bildjob-Completion bleiben offen.

Die vorher dokumentierten Annahmen zu Exklusion, Callback-Headern, Diagnose-
Flags und Resource-Verzeichnisbytes gelten weiter. Es werden keine neuen
Profile, Kornstärke-Einheiten oder kameraseitige Ladefähigkeit behauptet.
Kein Kamerazugriff, Firmwareexport oder Flash-Vorgang.

## Reproduktion

```sh
python3 -m e120_lab.grain_reservation_lifetime \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-reservation-lifetime-new.json
```

Der Bericht enthält alle nativ gewählten Bereiche, Rückgaben, Split-Header,
Modellaufrufe und die Gegenprobe. Die
[allgemeinen Offline-/Host-Tests](evidence/checks-grain-reservation-lifetime.json)
stehen separat.
