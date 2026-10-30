# E120: erste Korntextur-Reservierung mit nativer Adresswahl

[Probe](grain_native_reservation.py), [begrenztes Sperrmodell](memory_exclusion.py),
[Modell-Gegenprüfungen](test_memory_exclusion.py),
[native Ergebnisse](evidence/grain-native-reservation.json).

Der Originalcode reserviert nun in der Offline-Fixture den ersten
Quelltextur-Puffer und liefert seinen Zeiger selbst. Poolauswahl, Blockzahl,
Header und Rückgabe entstehen durch native Ausführung. Der Host stellt nur
zwei begrenzte Header-Speicherbereiche bereit; er schreibt keinen erfolgreichen
Allokationswert und keinen Rückgabezeiger vor.

**Voraussetzung bleibt ein ausdrücklich modellierter kritischer Abschnitt.**
Reale Interrupts, Tasks und Hardware-Sperren werden nicht ausgeführt. Der
strengere [Callback-Test ohne dieses Modell](GRAIN-ALLOCATION-CLIENT.md)
bleibt als eigener Nachweis erhalten.

## Welche Teile modelliert werden

Vier bekannte Eintrittspunkte werden nur mit den geprüften Callsites,
Argumenten und der passenden Reihenfolge angenommen:

| Operation | Eintritt | geprüfter Rücksprung | Modell |
|---|---|---|---|
| Exklusion betreten | `0x60088483` | `0x6050c134` | opaker Sicherungswert `0x2400` |
| Gate anfordern | `0x6007265b` | `0x6050c143` | Erfolg 30 oder explizite Ablehnung 0 |
| Gate freigeben | `0x6007274e` | `0x6050c171` | begrenztes Freigabemodell |
| Sicherungswert wiederherstellen | `0x600884cc` | `0x6050c179` | prüft denselben opaken Wert |

Das Gate-Argument muss `0x1e18001e` und die Wartevorgabe 0 sein. Nach einer
abgelehnten Anforderung wird ausschließlich der alternative Restore-Pfad
bei Rücksprung `0x6050c14f` akzeptiert. Andere Aufrufer, Argumente,
Reihenfolgen oder Sicherungswerte werden abgewiesen. Sechs Host-Testmethoden
prüfen diese Grenzen. Der Wert `0x2400` ist ein Modell-Zeuge; daraus wird
kein gemessener CPU-/Taskzustand abgeleitet.

Der Allocator selbst, seine Adresswahl, Verwaltungsdaten und der Job-Callback
werden nicht als Service-Erfolg ersetzt.

## Native Pool- und Headerwahl

Am ersten Header-Store `0x60509379` werden die vom Originalcode bereits
berechneten Werte gelesen und gegen den zuvor nativ aufgebauten Pool geprüft:

| Feld | Beobachteter Wert |
|---|---|
| Pool-Descriptor | `0xa1c2b4e8` |
| Poolbasis | `0xaaed1c00` |
| native Blockgröße | 48.640 Bytes |
| Blockanzahl | 4096 |
| angeforderte Nutzgröße | `0x240400` = 2.360.320 Bytes |
| erster reservierter Block | 4047 |
| reservierte Blöcke | 49 |
| Header der Reservierung | `0xb6a8be00` |
| Header des verbleibenden freien Bereichs | `0xaaed1c00` |
| nativer Rückgabezeiger | `0xb6a8be40` |

Erst nach diesen Prüfungen werden jeweils **64 Byte Header-RAM** an den
beiden nativ gewählten Adressen bereitgestellt. Beide Adressen müssen innerhalb
des deklarierten Pools liegen. Die Header beginnen mit dem Originalwert
`0x12345678`; Blockindex, Blockanzahl und Belegungsfeld werden nativ geschrieben.

Der zurückgegebene Datenzeiger liegt 64 Byte hinter dem Reservierungsheader.
Die Nutzdaten selbst bleiben **ungemappt**. Das ist eine logische Reservierung
im Modell, keine physische Speicherbereitstellung oder fertige Korntextur.

## Positive und negative Fälle

Sechs positive Fälle kombinieren interne Formate 2, 3 und 4 mit den
Anfangsmustern `0xa5` und `0x5a`. Der gesamte Allokationswrapper kehrt zum
originalen Builder-Callsite zurück, mit Status 0, wiederhergestelltem Stack
und gesicherten Registern. Beide Descriptor-Zeigerfelder enthalten den nativ
berechneten Wert. Nur der ausgewählte Pool-Descriptor verändert sich;
die anderen zuvor konstruierten Descriptoren bleiben gleich. Nach zwei
modellierten Exklusionszyklen sind die Software-Sperrbytes wieder null.

Drei Gegenproben prüfen:

- **Hardware-Gate abgelehnt:** Der originale Code stellt den Sicherungswert
  wieder her und erreicht den Warteaufruf. Keine Header werden bereitgestellt,
  der Pool bleibt unverändert und der Ausgabezeiger null.
- **Software-Gate bereits belegt:** Der originale Code erreicht seinen
  Wartepfad ohne Hardware-Gate-Modellaufruf. Der Pool bleibt unverändert.
- **Header-RAM fehlt:** Der erste originale Header-Store endet mit einem
  Speicherfehler an der erwarteten Adresse. Der Ausgabezeiger ist weiterhin
  null; die Software-Sperre ist am Haltepunkt noch gesetzt. Das ist keine
  abgeschlossene Fehlerbereinigung und kein reales Speicherleck auf einer Kamera.

Kein Wartefortschritt und keine erfolgreiche Bildverarbeitung werden in den
Gegenproben vorgetäuscht.

## Weiterhin offene Schritte

Geprüft ist die **erste frische Quelltextur-Reservierung**. Zieltextur-
Reservierung, Freigabe, Wiederverwendung, parallele Clients und vollständige
Builder-Completion fehlen noch. Die registrierten Job-Metadaten, Diagnose-
Flags und Resource-Verzeichnisbytes behalten die zuvor dokumentierten
Fixture-/Transferannahmen. Ein weiteres Diagnose-Dump-Flag ist explizit auf
null gesetzt; es ist kein nachgewiesener vollständiger Bootzustand.

Die Ergebnisse liefern noch keine Kornstärke-/Größeneinheiten, Pixelwirkung,
neuen Profile oder Kameraladefreigabe. Kein Kamerazugriff, Firmwareexport
oder Flash-Vorgang.

## Reproduktion

```sh
python3 -m e120_lab.grain_native_reservation \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-native-reservation-new.json
python3 -m unittest e120_lab.test_memory_exclusion -v
```

Der Bericht enthält die Headergrenzen, nativen Rückgaben, Modelleingriffe,
Negativfälle und Quell-/Emulator-Hashes. Die
[allgemeinen Offline-/Host-Tests](evidence/checks-grain-native-reservation.json)
stehen separat von den nativen Reservierungsfällen.

Die [Lebensdauerprobe](GRAIN-RESERVATION-LIFETIME.md) ergänzt native Freigabe,
zwei gehaltene Quellreservierungen, Bereichszusammenführung und Wiederverwendung.
Die Bedingungen des Exklusionsmodells gelten weiter; Zieltextur und Pixel
bleiben außerhalb dieser Prüfungen.
