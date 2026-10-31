# E120: Paketvorbereitung und verbleibender Kameraschritt

**Aktualisierte Zielvorgabe:** Dieses Ein-Parameter-Paket bleibt technischer
Vorlauf. Jakob-zett möchte zuerst umfassende Profilregler einschließlich Körnung
und anschließend drei zusätzliche Profile. Es enthält keine der gewünschten
Fuji-inspirierten Rezepturen. Aktuell: [Reglerinventar](CONTROL-SURFACE.md).

Der historische Kandidat dieser Etappe ist ein **kleiner experimenteller Firmware-Testbuild**
für eine E-M10 Mark II auf Originalversion 1.4. Ein neuer HSL-Editor oder eine
Filmrezept-Verwaltung sind nicht enthalten. Das Ziel dieser Etappe ist ein
reproduzierbares, nativ geprüftes Paket für den ersten späteren Kameratest.

## Der endgültige Datenedit dieser Etappe

| Merkmal | Wert |
| --- | --- |
| Stockdatei | `OLY_E_120_1400_0000_0000.BIN` |
| Main-Hash | `309682c05a96d3079ebcae598169d487fea7f8b2531d8ae99445d63e80ea7a39` |
| Tabelle / Record | `0x605eeff0` / Record 2 |
| Runtime-Feld / dekodierter Offset | `0x605ef038` / `0x5ce018` |
| Lightness-Feld | −64 → −39, `c0 ff` → `d9 ff` |
| Encodierter Datenbyte-Edit | Offset `0x5ce03b`, `3f` → `26` |
| Prüfsummenbyte | Offset `0x145fffc`, `81` → `68` |
| Paketumfang | Main-only, 21.364.736 Bytes, Modell `1200`, Build `1400`, Typ `0100` |

Code und Komponentenmetadaten bleiben unverändert. Eine zweite, unabhängige
Konstruktion aus dem unveränderten encodierten Original und genau diesen
beiden Byte-Edits muss dieselbe Paketdatei ergeben.

Der **frühere Record-0-Edit 32→57 ist verworfen**. Der vollständige native
LUT-Writer kopiert ihn in Modus 2 / Variante 1 zusätzlich in den letzten
LUT-Bereich, bei Zieloffset 10152. Ob das ISP diesen überlangen Transferanteil
visuell nutzt, ist unbekannt. Der neue Edit liegt außerhalb aller geprüften
LUT-Quellbereiche; er braucht keine Annahme, dass Hardware diesen Anteil ignoriert.

## Geschlossene und offene Befunde

Die zuvor fehlende Zeigertabelle bei `0x615dff78` ist Teil der regulären
Startinitialisierung. Native Instruktionen erzeugen den Leseauftrag
`0x404af000 → 0xa15dc540`, Länge `0x1f4cc`. Die zugehörigen Bytes stammen im
verifizierten Main aus `0x601d0000…0x601ef4cc`. Dadurch ist die vollständige
Dirty-Masken-Konfiguration mit `0xffffffff` nun ausführbar, ohne Nulltabellen
oder künstliche Zeiger zu ergänzen.

Die Native-Probes bestätigen:

- 20 vollständige Konfigurationen des neuen Kandidaten.
- 40 vollständige Koeffizienten-/LUT-Uploads, zwei Bänke und beide Cachezustände;
  die LUT-Ausgaben bleiben bytegleich zum Original.
- 448 Kombinationen aller 56 gespeicherten Selector-Schlüssel. Die geänderte
  Koeffiziententabelle wird in diesem Raster nur bei Key 3 / Variante 0
  konsumiert; der alternative Selector 3 weicht auf eine andere Tabelle aus.
- 22 zusätzliche Gain- und Wiederverwendungsprüfungen.
- Die echte E120-Update-Routine akzeptiert Kandidat und Stock-Main bei
  identischem Build 1400. Sämtliche Backend-Aufrufe werden abgefangen.
- Der Validierungsmodus fordert keine Schreiboperation an. Eine veraltete
  Prüfsumme, ein falsches Modell und ein injizierter Backend-Fehler werden als
  Fehlerfälle geprüft.

Der native Updater wurde auch mit ausgeblendeter Farbtabelle ausgeführt und
erreichte seinen abgefangenen Backend-Aufruf. Das beweist Unabhängigkeit
**nach Eintritt in diese Funktion**, nicht einen unabhängigen Rettungsstart
nach beschädigter Hauptfirmware.

Die SD-Client-Strings enthalten `DCOLYMP` sowie `E120????BIN` und getrennte
andere Updatefamilien. Physischer Tasteneinstieg, reale NAND-Programmierung,
Bootfähigkeit nach Installation und sichtbare Bildwirkung wurden nicht
getestet. Die vorhandene Originaldatei ist daher keine garantierte Rettung
für jeden Fehlerzustand.

## Evidenz und Reproduktion

- [Startinitialisierung](evidence/full-initialization/report.json)
- [Konfiguration, Uploads und verworfener Kandidat](evidence/release-qualification/report.json)
- [Vollständiger Selector-Audit](evidence/profile-audit.json)
- [Wiederverwendung und Gains](evidence/release-stability.json)
- [Native Paketvorprüfung](evidence/package-preflight/report.json)
- [Begrenzte Wiederherstellungs-Evidenz](evidence/recovery-scope.json)
- [Disassembly-Fenster und Hashes](evidence/package-address-map.json)

Die Prüfungen speichern Berichte; erst `build_package` erzeugt die Binärdateien.
Es prüft die Pass-Resultate, alle beteiligten Quellhashes und die Gleichheit
der zu bauenden Bytes mit den nativ geprüften Paketidentitäten.

```sh
python3 -m e120_lab.qualification \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/qualification-new
python3 -m e120_lab.profile_audit \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/profile-audit-new.json
python3 -m e120_lab.release_stability \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/stability-new.json
python3 -m e120_lab.preflight \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/preflight-new
python3 -m e120_lab.build_package \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --preflight generated/preflight-new/report.json \
  --qualification generated/qualification-new/report.json \
  --profiles generated/profile-audit-new.json \
  --stability generated/stability-new.json \
  --out generated/review-package-new
```

Die native Vorprüfung verarbeitet die echten 21-MB-Komponenten und führt
jeweils etwa 132 Millionen Instruktionen aus; sie dauert entsprechend länger
als die kleinen Kontrollfälle. Kein Backend schreibt auf eine Kamera.

## Noch benötigte Kamerainformation

Jakob-zett konnte den installierten Firmwarestand noch nicht nennen. Vor einem
Main-only-Update muss **Originalversion 1.4** bestätigt werden, weil die
anderen beiden Komponenten nicht mitgeliefert werden und sich zwischen 1.3
und 1.4 mindestens eine davon unterscheidet. Eine unbekannte Version ist
kein bestätigter kompatibler Ausgangszustand.

Die Version steht laut [offiziellem Handbuch, Seite 98](https://download.omsystem.com/pages/inst/em10m2/manual_em10m2_ENU.pdf)
unter Firmware im Setup-Menü. Das kann ohne Anschluss abgelesen werden.
Erst danach lässt sich der konkrete erste Hardwareversuch planen. Der Auftrag
umfasst bisher Vorbereitung bis vor das Laden, keine ausgeführte Installation.
