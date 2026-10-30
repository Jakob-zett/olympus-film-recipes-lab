# E120: Modusparameter bis zu den Feldern des Bildauftrags

[Probe](settings_request.py), [Prüfbericht](evidence/settings-request.json).

Drei zuvor getrennt geprüfte Abschnitte sind jetzt in einer Offline-Probe
verbunden: modusspezifische öffentliche Edits, originale Metadaten-Lese-/
Kopierabschnitte und der native E120-Packer. Damit ist für Schärfe, Kontrast
und Sättigung der konkrete Datenweg bis zum 1.116-Byte-Auftrag geprüft.
**Die vollständigen Aufnahme-Caller und der ISP werden dabei nicht ausgeführt.**

## Zuordnung

Die Quell-Properties gelten hier für den bestehenden öffentlichen Modus 1.
Alle Offsets sind relativ zum jeweils genannten Objekt, keine Patch-Adressen.

| Regler | Modusquelle | Gemeinsame Property | Current-Record | Metadaten-Offset | Bildparameter-Offset | Request-Offset |
|---|---:|---:|---|---:|---:|---:|
| Schärfe | 121 | 7 | `0x8119` | 18442, 16 Bit | 5670, 8 Bit | 1058 |
| Kontrast | 120 | 8 | `0x82a9` | 18446, 16 Bit | 5671, 8 Bit | 1059 |
| Sättigung | 122 | 59 | `0x8889` | 18472, 16 Bit | 5673, 8 Bit | 1061 |

Die Property-/Record-Verknüpfungen stammen aus der nativen Tabelle bei
`0x603aa9e0`. Die Reglernamen und Bildparameter-/Request-Felder entsprechen
der zuvor geprüften [Standardparameter-Zuordnung](CONTROL-SURFACE.md).
Insbesondere ist Property **7 Schärfe** und Property **8 Kontrast**.

## Ausgeführte Originalabschnitte

Die drei Producer-Abschnitte lesen über die originale Record-Funktion
`0x60076b84` die vom öffentlichen Setter tatsächlich aktualisierten Records:

- `0x602370d6..0x602370ec`
- `0x60237180..0x60237196`
- `0x6023721c..0x60237232`

Sie schreiben ausschließlich die drei geprüften 16-Bit-Metadatenfelder.
Der übrige 20-KiB-Testpuffer muss unverändert bleiben. Seine Anfangsfüllung
ist je nach Testzustand `0xa5` oder `0x5a`.

Die Consumer-Abschnitte `0x604e3135..0x604e3151` und
`0x604e316f..0x604e317d` lesen denselben Puffer über eine explizite
Objektreferenz und schreiben die drei Bytefelder im Bildparameterblock.
Danach läuft der originale Packer `0x60486f63` mit dem bestehenden geprüften
E120-Request-Vertrag. Andere Job-Bytes dürfen durch die Consumer-Abschnitte
nicht verändert werden.

Die Probe setzt die lokalen Objektzeiger und Stack-Slots an den Abschnitts-
einstiegen ausdrücklich. Sie behauptet weder den Start noch die übrige
Ausführung der umschließenden Funktionen. Der rohe Bildmodus 2, Quellformat
`0x100` und alle nicht untersuchten Job-Felder sind weiterhin Testvorgaben.

## Gegenproben

Zwei unabhängige Query-Bit-Szenarien enthalten je drei Metadaten-Erfassungen
und vier Request-Erzeugungen: **sechs Erfassungen und acht Requests insgesamt**.
Die Quellwerte werden über den originalen öffentlichen Setter geändert.

1. Unterschiedliche positive Werte prüfen die richtige Reihenfolge von
   Schärfe, Kontrast und Sättigung.
2. Die Current-Einstellungen werden nach der ersten Erfassung geändert.
   Beim erneuten Verbrauch des alten Metadatenpuffers entsteht ein bytegleiches
   Request. Der Consumer liest diese drei Werte also aus dem angegebenen
   Metadatenobjekt, nicht erneut aus den inzwischen geänderten Current-Records.
3. Eine neue Erfassung übernimmt die Änderungen. Im Vergleich zum vorherigen
   Request dürfen ausschließlich die drei zugeordneten Bytes abweichen.
4. Negative Testwerte prüfen die Übertragung der unteren Bits durch
   Record → 16-Bit-Metadatum → Byteparameter → Request. Für Schärfe −1,
   Kontrast −2 und Sättigung 2 müssen die Request-Bytes `ff fe 02` entstehen.

ACTIVE- und gespeicherte Bankdaten bleiben während dieser Tests unverändert.
Die [enge Sperrmodellierung](EDIT-ROUNDTRIP.md) für die öffentlichen Edits
bleibt eine explizite Voraussetzung.

## Was die Puffer-Gegenprobe nicht beweist

Die Stabilität eines absichtlich getrennt gehaltenen Testpuffers ist **kein
Beweis eines vollständigen Aufnahme-Snapshots**. Eigentümer, Erfassungszeitpunkt,
Lebensdauer, nebenläufige Änderungen und andere Metadaten-Writer sind noch
nicht durchgängig verfolgt. Andere native Pfade können dieselben Felder
überschreiben, etwa über andere Quellobjekte oder zusätzliche Bildfunktionen.
Die drei ausgewählten Producer-/Consumer-Abschnitte gelten nicht automatisch
für alle Aufnahme-, Live-Guide-, ART- oder RAW-Entwicklungspfade.

Belegt ist der Datenfluss dieser drei Felder unter den genannten Bedingungen.
Nicht belegt sind JPEG-Wirkung, drei neue Profile, Menüauswahl, nichtflüchtige
Speicherung oder Kamerasicherheit. Es wurde keine Kamera angesprochen und
keine Firmware exportiert.

## Reproduktion

```sh
python3 -m e120_lab.settings_request \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/settings-request-new.json
```

Originalfirmware, Quellcode und Emulator werden im Bericht mit Hashes
festgehalten. Die [allgemeinen Offline-Tests](evidence/checks-settings-request.json)
bleiben separat von den nativen Feld- und Pufferprüfungen ausgewiesen.
