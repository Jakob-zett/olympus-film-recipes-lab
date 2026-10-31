# E120: eigene Farb- und Tonwertdaten pro Bildauftrag

Stand: 31.10.2026. [Implementierung](preset_transport.py),
[nativer Prüfbericht](evidence/preset-transport.json).

## Bedeutung für das Kameraziel

Der originale E120-Code kann eine eigene Farb-/Tonwertbeschreibung aus einem
Bildauftrag übernehmen. Diese Probe verbindet den nativen Erwerb eines solchen
Zeigers, den unveränderten Request-Packer, die vollständige untersuchte
Farbkonfiguration und die originalen Register-/LUT-Schreiber. Drei getrennte
Testblöcke enthalten eigene H/S/L-Werte, Tonkurven und WB-Verschiebungen.

Das ist eine Firmware-Integrationsprobe, keine Mac-Bildbearbeitung. **Es gibt
weiterhin keine zusätzlichen Menüeinträge, gespeicherten Kamerapresets oder
installierbare Firmware.** Datenblöcke und übergeordnete Besitzerobjekte werden
im Labor bereitgestellt; ihre wirkliche Erzeugung und Veröffentlichung in der
Kamera sind der nächste Integrationsschritt.

## Originaler Datenweg

| Schritt | Originalcode / Datenfeld |
| --- | --- |
| Besitzer des eigenen Parameterblocks | Job +5228 |
| Aktuell veröffentlichter Block im Besitzer | Besitzer +14648 |
| Referenzzähler | Besitzer +14668, 16 Bit |
| Erwerb und Anbindung | Ausschnitt `0x60498d90..0x60498da5`, Aufruf `0x604831a1 → 0x6048325c` |
| Gebundener Block am Job | Job +13332 |
| Native Übernahme in den Request | `0x60486f99..0x60486fa2`, Request +960 |
| Eigene HSL-Tabelle | Block +16, Verbraucher `0x604b974d → 0x604b922d` |
| Eigene Schluss-Tonkurve | Block +8, Verbraucher `0x604b9ebf` |
| Freigabe und Zeigerlöschung | Ausschnitt `0x60498dab..0x60498dbe`, Aufruf `0x604831ab → 0x6048326d` |

Der Erwerb erhöht den Zähler von 0 auf 1; der separate Freigabeausschnitt senkt
ihn auf 0 und löscht Job +13332. Der umschließende Aufnahmeaufruf dazwischen
wird nicht als ausgeführt oder abgeschlossen dargestellt. Insbesondere wird
kein Pixelauftrag künstlich als erfolgreich gemeldet.

Nur die beiden tatsächlich gelesenen Besitzerbereiche sind gemappt. Es wird
kein komplett nullgefülltes Besitzerobjekt als echter Initialisierungszustand
vorgegeben. Speicheradressen `0x1b...` gehören ausschließlich zur Testumgebung.

## Umfang des Parameterblocks

Der Block ist mehr als ein HSL-Zeiger. Ein erster bewusst enger 20-Byte-Versuch
stoppte beim Lesen von Block +28 in `0x604b80f2`. Für den anschließend geprüften
Kind-0-Verbraucher sind 29 Bytes bereitgestellt:

- +0: gemeinsamer RGB-Kurvenzeiger, mit originalem Selektor `0x604b8098`
  bestimmt. Ungleiche drei Ausgangskurven werden ausdrücklich abgewiesen.
- +8: private Tonkurve, 256 Halbwerte. Im Versuch monoton und in 0…1023.
- +16: private Farbtabelle, **3088 Bytes** einschließlich der tatsächlichen
  überlangen LUT-Transferenden.
- +24/+26: zwei rohe Werte, nativ mit `0x604b8b8e` bestimmt.
- +28: geprüftes Quellformatbit für die verwendeten Formate `0x0100/0x0200`.

Andere Bytes sind in diesen Verbrauchertests unbenutzt. Das qualifiziert nicht
alle ursprünglichen Produzenten, Formate oder eine allgemeine neue Datenstruktur.
Spätere Untersuchung: +4/+12/+20 sind native Generationskennungen, die der
[Cache-Vergleich](PRESET-CACHE.md) tatsächlich benötigt. Der weitere Bereich
ab +29 wird ebenfalls nativ gelesen. Die frühe 29-Byte-Probe darf deshalb
nicht als vollständiger Parameterblock für alle Bildverarbeitungsstufen gelten.

Die eigenen Tabellen sind schreibgeschützt in der Testumgebung. Änderungen
aller **33 H/S/L-Felder der elf nichtleeren Records** erreichen die Konfiguration.
Auch Records 0/1 sind hier einbezogen: Die Original-ROM-Tabellen bleiben
unverändert, sodass deren früher beobachteter Überlapp mit benachbarten
LUT-Transfers nicht durch diese Edits beschädigt wird. Record 11 hat weiterhin
leere Geometrie; er wird nicht als zusätzlicher Farbsektor beworben.

WB-Verschiebungen werden vor dem Packen mit der originalen Routine berechnet
und als Hauptbild-/Thumbnail-Gains transportiert. Die Ausgangsgains sind
synthetisch. Die Probe belegt weder Kelvin-Zuordnung noch automatische
Weißabgleichsmessung oder eine fertige Verbindung zum Einstellungsmenü.

## Prüfungen

Drei Testvektoren × zwei Farbraumwerte × zwei Quellformate ergeben zwölf
geprüfte Kombinationen. Die Vektoren heißen bewusst `witness-1/2/3`, nicht
Classic Chrome, Classic Negative oder Acros; ihre Werte prüfen Datenwege.

- In jeder Kombination erreichen alle 33 rohen Farbkoeffizienten ihr erwartetes
  Ziel. Gegenüber einem Kontrolllauf mit demselben WB ändern sich nur diese
  Konfigurationsfelder; die private Tonkurve wird über denselben Zeiger gelesen.
- 24 Bankprüfungen kontrollieren beide Ziele: die Farbkoeffizienten stimmen
  exakt, alle 256 Tonwerte werden nativ als 32-Bit-Werte kopiert. Alle anderen
  LUT-Bytes bleiben im Vergleich zum passenden Kontrolllauf identisch.
- Zwölf native Freigaben prüfen Zeigerlöschung und ausgeglichenen Referenzzähler.
- Sechs Wechsel `A → B → Stock → C → A → Stock` verwenden denselben
  Konfigurationspuffer. Das Ergebnis stimmt jeweils mit einem frischen Lauf
  überein; beim Rückwechsel stimmt die gesamte Konfiguration mit Stock überein.
- Fehlender Parameterblock oder fehlende Farbtabelle führt zu einem echten
  Lesefehler im Emulator. Die Probe ergänzt diese Daten nicht stillschweigend.
- Ohne Aktualisierungsbit `0x10000000` wird die eigene HSL-Konfiguration nicht
  aufgebaut. Eine spätere Profilwahl muss Aktualisierung und Cache korrekt
  auslösen; einen Menüwechsel allein als ausreichend anzunehmen wäre falsch.

## Wichtige Grenzen

**Ein unveränderter eigener Block ist nicht identisch zum normalen Modus.**
Der eigene Tabellenweg wählt in `0x604b7aff` zusätzlich eine feste sechsachsige
Farbkorrektur. Die beobachteten Unterschiede liegen in Companion +108…131.
Sie werden berichtet und nicht aus dem Vergleich entfernt. Außerdem übernimmt
der eigene HSL-Builder die Koeffizienten direkt, ohne die normale
Gain-Interpolation. Das ist bei der späteren Rezeptabstimmung zu berücksichtigen.

Die LUT-Prüfungen verwenden ausdrücklich erzwungene Aktualisierung und kalte
Caches. Physischer Speicher, Stromausfallsicherheit, bestehende Benutzerprofile,
Nebenläufigkeit, echte Aufnahmen und Kamera-JPEGs sind nicht geprüft.

**Körnung ist noch nicht mit diesen Blöcken verbunden.** Der bisherige
[Farbkörnungs-Prototyp](GRAIN-COLOR.md) bleibt ein eigener Baustein. Daraus
folgt keine Aussage, dass alle Parameter bereits als Presetregler funktionieren.

## Nächste Firmware-Meilensteine

1. Den realen Erzeuger und die Veröffentlichung dieser Parameterblöcke
   erschließen: zulässige Lebensdauer, Besitz, Wiederverwendung und Cachewechsel.
2. Presetwahl, WB und die übrigen Einstellungen an denselben stabilen
   Einstellungsstand binden; alte Aufträge müssen ihren alten Stand behalten.
3. Farbige Körnung mit eigener Stärke/Tonwertbehandlung in denselben Aufnahmeweg
   einbinden. Größe separat prüfen; keinen universellen Regler behaupten.
4. Erst mit dieser Grundlage zusätzliche Menüauswahl und dauerhafte Speicherung
   umsetzen, bestehende Olympus-Modi erhalten und einen Chrome-Look abstimmen.
5. Physische Erprobung separat vorbereiten: aktueller Firmwarestand,
   vollständiger Ladeweg und Wiederherstellung. Ohne Freigabe kein Kamerazugriff.

## Reproduktion

```sh
python3 -m e120_lab.preset_transport \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/preset-transport-new.json
python3 -m unittest e120_lab.test_preset_transport -v
```

Die Probe verlangt das exakt geprüfte Originalabbild und schreibt lediglich
einen neuen Prüfbericht. Bestehende Ausgabedateien werden nicht überschrieben.
