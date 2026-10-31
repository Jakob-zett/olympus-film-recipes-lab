# E120: feste Presetkopie im Bildauftrag

Stand: 31.10.2026. [Native Implementierung](asm/job_owned_preset.s),
[Probe und Adapter](job_owned_preset.py),
[Prüfbericht](evidence/job-owned-preset.json).

## Was die neue Kopie löst

Die [Speichererweiterung](JOB-LIFECYCLE.md) stellt einen ausdrücklich reservierten
32-Byte-Bereich am Bildauftrag bereit. Darin wird jetzt eine **eigene 4184-Byte-
Kopie** des Presetblocks verwaltet. Die Quelle wird während Validierung/Kopie
nativ referenziert und danach wieder freigegeben. Farben, Tonkurve, WB-Shifts
und weitere enthaltene Rezeptdaten bleiben anschließend in der privaten Kopie.

Damit kann der globale Presetstand wechseln und sogar seinen alten Arbeitsblock
für neue Daten wiederverwenden, ohne die bereits erstellte Bildkopie zu verändern.
Der ursprüngliche Besitzer bleibt in dieser Probe bis zum Ende der Jobs am Leben;
dessen vollständige externe Lebensdauer wird daraus nicht neu abgeleitet.

**Die automatische Einbindung in alle Aufnahmezyklen ist noch offen.** Capture,
WB-Anwendung und zyklusweises Drop sind hier native Funktionen an ausdrücklich
gewählten Testgrenzen. Ein echter Packer- und Destruktoradapter ist bereits
verbunden. Das ist kein fertiges Kamerapreset oder ladbares Paket.

## Native Funktionen und Besitz

- `snapshot_take`: prüft einen markierten privaten Quellblock, erwirbt eine
  Originalreferenz, allokiert 4184 Bytes, kopiert den Block und veröffentlicht
  den initialisierten privaten Tail zuletzt. Eine wiederholte Übernahme liefert
  dieselbe Kopie, ohne erneut Current abzufragen oder zu allokieren.
- `snapshot_apply_wb`: übernimmt die beiden WB-Shifts aus der Kopie. Danach
  berechnet die vollständige originale Prepare-Funktion die Gainvektoren.
- `snapshot_get`: liefert den zum Bildauftrag gehörenden Block.
- `snapshot_drop`: stellt bei Bedarf die vorherigen WB-Quellwerte wieder her,
  leert den privaten Tail und gibt genau die eigene Kopie frei. Wiederholtes
  Drop gibt nichts doppelt frei.

Die Quellenprüfung akzeptiert nur die bekannten Arbeitsblöcke des originalen
Besitzers und den privaten `E1PR`-Header mit geprüften Shifts/Version/Länge.
Eigene HSL-/Tonzeiger müssen in diesem Block liegen; der gemeinsame RGB-Kurven-
zeiger muss im geprüften ROM-Bereich liegen und ausgerichtet sein. Ein erkannter
`E1GR`-Zusatz wird ebenfalls geprüft. Nicht markierte alte Quellen bleiben
unverändert. Diese Prüfung ersetzt keine spätere vollständige Presetdatei-
Validierung; die Quelle ist bislang ein vom Laborcompiler erzeugter Block.

Der Quellzähler wird nur für die Kopie gehalten, nicht für den ganzen Bildlauf.
Sein Überlauf wird abgewiesen. Der kurze lokale Erwerb maskiert Interrupts;
beim längeren Kopieren sind sie wieder freigegeben. Neue Kopien werden bei
bereits deaktivierten Interrupts abgewiesen. Eine Mehrkern-/RTOS-Qualifikation
ist das noch nicht.

## Tatsächlicher Test gegen einen gemischten Presetstand

1. Der native Quellenbesitzer veröffentlicht A; B wird bereits vorbereitet.
2. Die Kopie von A wird nach 128 Bytes angehalten — der WB-Header ist bereits
   kopiert, die Farbtabellen noch nicht.
3. Auf einem getrennten Teststack versucht der Original-Publisher B zu übernehmen.
   Er wartet wegen der gehaltenen Referenz; die Quelle bleibt bytegleich.
4. Die Kopie läuft nativ zu Ende und lässt die Quellreferenz wieder los.
5. B wird veröffentlicht. Eine weitere Veröffentlichung verwendet auch den alten
   A-Arbeitsblock für neue Daten. Die private Bildkopie bleibt vollständig gleich.
6. Der echte normale Stufenausschnitt `0x6049a20a..0x6049a21f` erwirbt jetzt den
   neuen globalen Stand und überschreibt Job +13332. Der native Packer-Adapter
   setzt vor dem ursprünglichen Packen wieder die private A-Kopie ein.
7. Originale Descriptor-Kopie, Operation-Record-Zuordnung und Farbkonfiguration
   verarbeiten weiter A. H/S/L-Werte und eigener Tonzeiger gehören zu A; B hat
   bewusst andere Farbwerte, WB-Shifts und eine andere Tonkurve.
8. Die normale Stufenfreigabe zählt ihre globale Referenz zurück, ohne die
   private Kopie zu beschädigen.

Der Publisher-Versuch hält vor dem RTOS-Warten; er wird nach der Kopie mit einem
frischen Aufrufrahmen wiederholt. Es wird kein echter Scheduler simuliert.
Die Farbkonfiguration verwendet explizite vollständige Update-Flags und
synthetische Basisgains, keine physisch gemessenen E120-Pixel.

## Kennungen der Tabellen

Die Descriptor-Wörter +4, +12 und +20 sind keine allgemein freien Felder.
Der originale Producer-Abschnitt `0x60480020..0x6048003c` trägt dort die Ergebnisse
von drei nativen Generationserzeugern ein:

| Teil | Funktion | Descriptorfeld |
| --- | --- | --- |
| RGB-Kurve | `0x6047b80c` | +4 |
| Tonkurve | `0x6047b83a` | +12 |
| HSL-Tabelle | `0x6047b7de` | +20 |

Jede neue private Kopie erhält jetzt Kennungen aus genau diesen Funktionen.
Die neue Probe führt auch den originalen Producer-Abschnitt als Gegenkontrolle
aus. Die Zähler überspringen beim Überlauf null; die originalen Lock-Funktionen
und `bset`/`bclr`-Instruktionen laufen unter dem deklarierten freien Test-Gate.
Die Zähler-Anfangswerte sind explizite Fixtures, keine Behauptung eines kompletten
Bootzustands.

Das vermeidet dauerhaft identische Nullkennungen bei wechselnden Daten.
Die Erzeugung richtiger Kennungen allein beweist noch keinen vollständigen
Hardware-LUT-Refresh. Die nachfolgende [Cache-Probe](PRESET-CACHE.md) führt
inzwischen den vollständigen nativen Kontextbinder, den Vergleich mit dem
Job-Begleitobjekt, die Farbkonfiguration und beide Bank-Schreiber aus. Sie
bestätigt den A/B-Wechsel und weist alte HSL-Werte bei absichtlich alten
Kennungen nach. Aufnahmezyklen, ART und Hardware-Ausführung bleiben offen.

## Freigabe und Fehlerfälle

Der Original-Destruktor wird am Job-Free-Call `0x604860cb` ergänzt. Er hat dort
seine normalen Ressourcen und das Begleitobjekt bereits behandelt; der Adapter
entfernt zusätzlich die eigene Presetkopie und lässt den ursprünglichen Job-Free
laufen. Kein globaler Quellenzähler wird dabei nochmals heruntergezählt.

Geprüft sind außerdem:

- erneute Übernahme innerhalb desselben Zyklus ohne neue Allokation/Kennungen;
- explizites Drop und erneute Übernahme mit **derselben Heap-Adresse**, jetzt
  aber neuen B-Daten und neuen Kennungen;
- fehlgeschlagene Snapshot-Allokation: kein geänderter Job, keine Kopie und
  kein gehaltener Quellzähler;
- ungültige WB-/Versions-/Zeigerwerte und ein voller Quellzähler: Abweisung
  ohne teilweise angewendete Daten;
- fehlender Besitzer und unmarkierte Quelle: keine Kopie und bytegleicher
  originaler Request;
- Drop und Destruktor ohne doppelte Freigabe.

Malloc/Free sind weiterhin begrenzte Host-Heap-Modelle. Die nativen Routinen,
Kopiervorgänge, Zähler und Originalfehlerpfade werden ausgeführt; physische
Heap-/Cache-Eigenschaften und Kamera-JPEGs werden nicht behauptet.

## Was für den Gesamtauftrag noch verbunden werden muss

Der richtige automatische Beginn und das Ende eines **Aufnahmezyklus** sind
noch festzulegen und nativ zu prüfen. Ein Job kann wiederverwendet werden;
Create/Destroy und einzelne Prepare-/Finish-Aufrufe dürfen nicht pauschal mit
einem neuen Foto gleichgesetzt werden. Auch ART-Hilfsressourcen und deren
Freigabe sowie die Erkennung der privaten Kopie durch die Kornkonfiguration
müssen in denselben Ablauf integriert werden.

Die Quelle muss außerdem aus dem tatsächlich zum Bild gehörenden Presetstand
kommen. Die neue Kopie verhindert spätere Vermischung, ersetzt aber keine
korrekte Auswahl vor der Verarbeitung. Konkrete nächste Producer-Anker sind:

- `0x604f2a84..0x604f2aa0`: Parameter +5192 wird abhängig von Metadata-Byte
  +18475 und einem erzeugten Besitzer bei Kontext +196 belegt.
- `0x604f7b09`: erzeugt diesen Besitzer mit dem originalen 14672-Byte-Konstruktor
  und befüllt dessen Parameter aus dem übergebenen Kontext/Metadaten.
- `0x60537a99..0x60537aa5`: ein anderer Konverter übernimmt Quellfeld +1184
  nach Parameter +5192.

Diese Stellen sind noch keine bewiesene GUI- oder Aufnahmezuordnung. Insbesondere
wird dem getesteten Bytewert 7 keine geratene Menübezeichnung zugeordnet.

Menüauswahl, gespeicherte Definitionen, Aufnahmeintegration, Codeplatzierung und
Wiederherstellung bleiben Teil des aktiven Gesamtziels. Kein Kamerazugriff,
kein Firmware-Export und keine Ladefreigabe.

**Zusätzliche Integrationsgrenze:** Die Aufteilung mit privaten Headern bei
+32/+44 ist nur für die bisherigen Farb-/WB-Proben qualifiziert. Der native
weitere Verbraucher `0x604b4b24` liefert Descriptor +29 an eine andere
Konfigurationsstufe. Damit liegen die Header in einem dort gelesenen Bereich.
Vor einem vollständigen Vorbereitungslauf muss dessen Struktur bewahrt und
unser Zusatzformat entsprechend geändert werden; siehe [Cache-Probe](PRESET-CACHE.md).

```sh
python3 -m e120_lab.job_owned_preset \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --build-dir generated/job-owned-new-build \
  --out generated/job-owned-new.json
```
