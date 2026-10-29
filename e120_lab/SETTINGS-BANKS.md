# E120: native Speicherbank-Kopien und Record-Längen

Die [Save-/Reload-Fortsetzung](SETTINGS-COMMIT.md) prüft inzwischen die
zusammenhängende native Vorbereitung und Validierung um eine ausdrücklich
modellierte RAM-Transfergrenze. Sie ist weiterhin kein physischer Speichertest.

[Probe](settings_banks.py), [Ergebnisse](evidence/settings-banks.json).
Keine Kamera oder dauerhafte Speicherung; alle veränderlichen Nutzdaten sind
synthetische Markierungen in begrenzten RAM-Puffern.

## Deklarationen mit Originalcode gelesen

Der originale Record-Parser `0x600760d6` liest ab `0x600fb9f0` einen
zusammenhängenden Suffix der Stock-Records und registriert 584 Einträge in
einem explizit leeren Testverzeichnis. Die Payload-Zeiger verweisen dabei auf
unveränderte ROM-Standarddaten. Drei Einträge werden exakt geprüft:

| Record | Deklarierte u32-Elemente | Stock-Payload |
| --- | ---: | --- |
| `0x85d4` | 18.540 | `0x600fb9f4` |
| `0x8b54` | 1.030 | `0x6010dd64` |
| `0x8b64` | 2.060 | `0x6010ed80` |

Das ist eine native Record-Parsing-Probe, kein vollständiger Mode-Store-Boot
und kein Abbild von Jakob-zetts gespeicherten Kameraeinstellungen.

## Kopiervertrag

Die originalen Bankfunktionen `0x602cb9ad` und `0x602cb9e9` kopieren
**2.056 u32-Wörter**, aufgeteilt in zwei Teile zu je 1.028 Wörtern.
Neun markierte Bank-Fixtures werden jeweils geladen, gesichert und erneut
geladen: 27 Fälle. Die skalaren Leser/Schreiber und die CPU0-Adressumwandlung
laufen nativ. Andere Banken, Quelle und Schutzbereiche bleiben unverändert.
Die Anzahl der Testbanken ist kein Nachweis für neun auswählbare Kameraprofile.

Die deklarierten Längen sind größer als die Kopierbereiche: Im Saved-Payload
bleiben nach neun Bankstrides 36 Wörter, im Active-Payload vier Wörter.
Die Probe bestätigt ihre Erhaltung. Ihre weitere Verwendung ist unbekannt;
**sie sind nicht als freier Erweiterungsspeicher qualifiziert**.

## Grenzen und Aliasing

Neun zusätzliche Zell-Lesefälle prüfen erste/letzte IDs, beide Teile sowie
Grenzwerte. IDs 1028 und 65535 ergeben im untersuchten Reader 0. Ein
Test mit Teilindex 2 adressiert dagegen bereits den Beginn der nächsten Bank.
Ein vermeintlicher dritter Teil wäre deshalb kein zusätzlicher Profilplatz.

Die Kopien validieren keine Fotoparameter und aktualisieren nicht automatisch
den wirksamen Aufnahmezustand. Noch fehlen GUI-/Callback-Abhängigkeiten,
Übergabe an Aufnahmesnapshots, Reset, Migration, Store-Prüfsumme und tatsächliche
dauerhafte Speicherung. Rückkehr aus der RAM-Kopie wird nicht als erfolgreicher
Kamera-Save ausgegeben.

## Prüfsumme und Typprüfung

[settings_checksum.py](settings_checksum.py) führt den originalen
Prüfsummenschreiber `0x60075015` und Validator `0x60074fb8` auf synthetischen
Puffern von 64, 512 und 131.072 Bytes aus. Nur die diagnostische Textausgabe
wird ausgelassen. Der Schreiber verändert allein das Prüfsummen-Halbwort;
die gesamte Halbwortsumme wird modulo 65.536 null. Richtiger Typ/Prüfsumme
werden akzeptiert, eine geänderte Payload mit alter Prüfsumme sowie ein falscher
Typ werden abgewiesen.

Nach erneuter Prüfsummenberechnung akzeptiert dieser Validator auch die
geänderte synthetische Payload. Das bestätigt ausdrücklich **keine semantische
Gültigkeit eines Settings-Stores**: Record-Inhalt, Profilzuordnung, Migration
und dauerhafte Speicherung sind weitere Verträge. Es wird kein importierbares
Settings-File erzeugt. [Prüfbericht](evidence/settings-checksum.json).

```sh
python3 -m e120_lab.settings_checksum \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/settings-checksum-new.json
```

```sh
python3 -m e120_lab.settings_banks \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/settings-banks-new.json
```
