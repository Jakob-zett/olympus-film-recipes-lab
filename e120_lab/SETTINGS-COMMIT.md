# E120: Save-Vorbereitung und Wiederladen im RAM-Modell

**Typpräzisierung:** Der tatsächliche E120-Mode-Store-Typ ist inzwischen als
`0x2c` aus der Originaldeklaration bestätigt und erneut geprüft:
[aktueller Bericht](evidence/settings-commit-e120-type.json).
Der frühere Typ `0x54` unten war eine generische synthetische Fixture,
keine Identifikation des E120-Mode-Stores. Siehe [Quellenbeleg](EDIT-RESET.md).

[Probe](settings_commit.py), [Ergebnisse](evidence/settings-commit.json).

Sechs Fälle verbinden den originalen Save-Vorbereiter `0x60074ead`,
Zähler-/Prüfsummenfunktionen und Loader `0x60074e13`. Die Store-Objekte und
Nutzdaten sind synthetisch, mit Typwert `0x54`; sie sind keine vollständigen
Kamera-Settings-Dateien. Ein bzw. zwei Backing-Zeiger sind explizite Szenarien,
kein Nachweis für die physische Redundanz des E120-Mode-Stores.

## Ausgeführter Ablauf

- Unveränderte Nutzdaten lösen keinen Transfer aus und verändern den
  Arbeitsbuffer nicht.
- Geänderte Nutzdaten erhöhen den Zähler von 7 auf 8. Die native Funktion
  berechnet die Prüfsumme und wählt bei zwei Backings den anderen Zeiger.
- Die Ausführung hält bei `0x60073b90` an. Quelle, Ziel, Größe und Flags werden
  geprüft. Nur an dieser Grenze wird eine vollständige RAM-Kopie oder ein
  Fehler modelliert; der tatsächliche Speicher-Service wird nie ausgeführt.
- Anschließend validiert und lädt der originale Loader die bereitgestellten
  RAM-Abbilder. Erfolgreich modellierte Transfers liefern die neuen Bytes;
  im Fehlerfall bleiben die Backings unverändert und der Loader erhält die
  vorherigen gültigen Bytes. Der Fehlercode 1 wird vom Save-Vorbereiter
  weitergereicht.
- Ein Fall verwendet 131.072 Bytes, die übrigen 512 Bytes. Die vollständigen
  wiederhergestellten Buffer werden verglichen.

Die Modellgrenze erlaubt keine Aussage über partielle Flash-Schreibvorgänge,
Stromausfall, reale Abnutzung oder eine physische Recovery-Prozedur.

## Zählerauswahl und Fehlergrenze

Vier zusätzliche Selektor-Fälle zeigen:

| Backing 0 | Backing 1 | Native Auswahl |
| ---: | ---: | --- |
| 7 | 7 | 254: abgewiesen |
| 7 | 10 | 254: abgewiesen |
| 0 | 4294967295 | Backing 0 |
| 4294967295 | 0 | Backing 1 |

Gleiche oder in der Probe nicht aufeinanderfolgende Zähler sind also nicht
einfach „zwei gültige Kopien, nimm irgendeine“. Der Überlauf von `0xffffffff`
auf 0 wird dagegen erkannt.

Der äußere Loader berechnet bei dem abgewiesenen Gleichstandsfall zunächst
einen Zeigerzugriff außerhalb des 28-Byte-Testobjekts. Die Probe stoppt dort
am Lesefehler und bestätigt, dass der Arbeitsbuffer unverändert ist. Sie
vergrößert den gemappten Bereich nicht, um den Fehler zu verstecken. Ob diese
Adresse auf echter Hardware lesbar wäre und welche übergeordneten Fehlerpfade
greifen, ist nicht belegt; ein physischer Absturz wird nicht behauptet.

## Noch kein Profil-Save

Geprüft sind Bytevergleich, Zähler, Prüfsumme, Auswahl und native RAM-Kopie
um die explizite Transferannahme herum. Record-Vollständigkeit, neue Profil-IDs,
Migration, GUI-/Callback-Kette und Aufnahme-Snapshots bleiben offen. Es wurde
kein importierbares Settings-File und keine geänderte Firmware ausgegeben.

```sh
python3 -m e120_lab.settings_commit \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/settings-commit-new.json
```
