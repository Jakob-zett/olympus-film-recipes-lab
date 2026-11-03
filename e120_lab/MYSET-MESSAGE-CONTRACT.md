# Begrenzter Myset-/Belichtungs-Nachrichtenvertrag

**Neueste Fortsetzung:** [Snapshot](myset_snapshot_continuation.py),
[Objektdefaults](myset_object_defaults_continuation.py),
[Grenzbericht](evidence/myset-object-defaults.json).
Der qualifizierte Startup-Clear-Effekt für die exakten Snapshotbereiche
schließt den früheren Read `0x618a9e4a`. Danach wählt der originale Getter
den bereits unregistrierten Software-Fallback bei `0x6182d70c`. Dessen
Original-ROM-Kopie und Ableitung erzeugen die drei512-Halfwords; der
Registrierungsstatus `0xa1bffdb4` bleibt nachweislich0. Ein registriertes
Live-Objekt wird nicht durch diese Defaults ersetzt.

Der UI-Core stoppt anschließend bei `0x605a2079` am Read `0x618a8028`.
Current raw2, ACTIVE raw0 und die gehaltene Exposure-Semaphore26 bleiben
belegt. Kein vollständiger Myset-/UI-Return und keine Queue-Zustellung.

**Verbundene Fortsetzung vom 3. November:** [Werkzeug](myset_live_message_probe.py),
[Grenzbericht](evidence/myset-live-message.json). Der originale UI-Core
`0x602991f1` wird mit Kennung53 bis zur Exposure-Eintrittsgrenze ausgeführt.
Das originale Senderpaket wird dort durch den ursprünglichen Handlerprefix
auf einem getrennten Stackfenster in denselben Zustand übernommen. Der aktive
Stack, alle Register und die Sperrzustände bleiben dabei erhalten.

Danach läuft die originale Exposure-Fortsetzung unter dem bereits qualifizierten
CPU0-Kernelkontext weiter. Sie stoppt beim Read `0x618a9e4a` im Kopierhelfer
`0x47001cbc`. Exposure-Semaphore26 bleibt mit Aufrufer `0x605b32ba` gehalten.
Current enthält Rohmodus2, ACTIVE Rohmodus0. Der Core ist nicht zurückgekehrt;
weder vollständiger UI-/Bankabschluss noch Queue-Zustellung sind dadurch belegt.

Stand: 2. November 2026. [Werkzeug](myset_message_contract.py),
[Bericht](evidence/myset-message-contract.json).
Sechs deklarierte Eingangsvarianten bestehen. Kein vollständiger Myset-Abruf.

Der originale Sender `0x6023d243` fordert genau 40 Bytes an. Nur diese Allokation
wird als Heap-Vertrag mit zwei 16-Byte-Randmarkierungen modelliert. Der Sender
schreibt ausschließlich Paketbyte 36/37. Alle anderen Paketbytes behalten `0xa5`;
die Randmarkierungen bleiben unverändert. Der Aufruf verwendet die zum Original-
Return passende Registermaske `[a2]` und Framegröße 24.

| Modusquelle | Untermodus | Flags | Byte 36 | Byte 37 |
|---:|---:|---:|---:|---:|
| 2 | 2 | 0 | 2 | 0 |
| 2 | 1 | 0 | 1 | 0 |
| 1 | 0 | 0 | 1 | 0 |
| 1 | 0 | `0x100` | 3 | 0 |
| 2 | 2 | `0x2000` | 2 | 1 |
| 1 | 0 | `0x2100` | 3 | 1 |

Diese Werte stehen in ausdrücklich deklarierten Quellfeldern `0x6184831c`,
`0x61848334` und `0x61848338`. Ihre tatsächliche Erzeugung während einer Aufnahme
wird hier nicht behauptet.

Die Ausführung stoppt vor der ersten Queue-Funktion `0x601c85c3`. Originale
Register und der über Register a0 adressierte 16-Byte-Envelope werden geprüft:
Queue 101, Länge 16, a1=`0xffffffff`, Typ `0x400` und Zeiger auf das 40-Byte-Paket.
Die Queue wird nicht betreten. Weder Zustellung noch ein Acknowledgement werden
modelliert. Die Empfänger-/Dispatch-Lebensdauer ist damit weiterhin offen.

Genau das vom Sender geschriebene Paket geht in einem getrennten nativen
Ausschnitt an `0x605aeeb3`. Der Prefix mit Originalmaske `[a2]`, Frame16 schreibt
Byte36 nach `0x618aa1a4` und Byte37 nach `0x618aa1bc`. Er stoppt vor der folgenden
Verzweigung bei `0x605aeec6`. Das übrige Zielobjekt bleibt unverändert. Dies ist
kein Handler-Return. Der Getter `0x605b49af` ruft weitere Record-Funktionen auf;
er wurde nicht als einfacher Feld-Read oder Erfolg modelliert.

Nächste begrenzte Myset-Probe: den belegten Paket-/Prefix-Vertrag an den bereits
initialisierten Belichtungszustand anschließen und an dessen nächster echten
Grenze stoppen. Eine Queue-Zustellung oder ein vollständiger Core-Rücklauf darf
dabei nicht durch einen Host-Wert ersetzt werden.

## Lokaler Anschluss und Getter

[Integrationswerkzeug](myset_message_integration.py),
[Bericht](evidence/myset-message-integration.json). Die Quellfälle 2/2/0 und
1/0/0x2100 laufen jetzt im ursprünglichen Belichtungs-Initialisierungszustand
auf Firmware-Defaults. Vor dem Handler stehen beide Zielbytes auf `0xa5`;
danach enthalten sie nachweislich die Senderwerte. Der originale Getter
`0x605b49af` wird mit der aus `ret [],4` abgeleiteten Maske0/Frame4 aufgerufen.
Beide Aufrufe kehren mit erhaltenem SP und gesicherten Registern zurück.

Das ist ein lokaler Daten-/Gettervertrag. Der `RecMemLock` des Settings-Labors
wird nicht als Belichtungs-Semaphore26 ausgegeben; eine solche Live-Sperre wurde
nicht betreten. Ebenso fehlen vollständiger Handler, Queue-Zustellung und
Myset-Core-Rücklauf. Eine spätere Fortsetzung im echten pausierten Core muss
dessen Sperr- und Registerzustand erhalten.

```sh
PYTHONPATH=. python3 -m e120_lab.myset_message_integration \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/fresh-myset-message-integration
```

```sh
PYTHONPATH=. python3 -m e120_lab.myset_message_contract \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/fresh-myset-message-contract
```
