# Drei unabhängige Rezeptdefinitionen

[Dateiformat/Compiler](recipe_bank.py), [nativer Import und Auswahl](recipe_bank_native.py),
[Maschinencode](asm/recipe_bank.s), [Formatprüfungen](test_recipe_bank.py).
[Nativer Prüfbericht](evidence/recipe-bank-native.json),
[186 Werkzeug-/Unit-Tests](evidence/checks-recipe-bank.json).

Der gespeicherte Lauf besteht: drei private IDs, alle drei materialisierten
Bildstände und 26 beschädigte Bankfälle. Zusätzliche Fälle prüfen ungültige
IDs, einen HSL-Überlauf, einen belegten Staging-Zeiger und die Ablehnung
beschädigter Daten vor Zugriff auf ungemappte Besitzerzeiger. Die eigene
native Bankimplementierung umfasst 1100 Bytes. Im gemeinsamen Emulatorzustand
werden 5.159.182 Instruktionen ausgeführt.

Die bisherige SourceOwner-Veröffentlichung besitzt drei wechselnde
Arbeitsblöcke. Diese sind keine drei Benutzerprofile: Ihre Adressen werden
wiederverwendet. Das neue Bankformat hält dagegen drei getrennte Definitionen
mit stabilen privaten IDs 1..3. Diese IDs gehören nur zur Bank-API und werden
nicht als neue Olympus-Property-Werte verwendet.

Der nachfolgende [Read-only-Import](BANK-IMPORT.md) verbindet inzwischen die
originalen Datei-Anfragen und den nativen Router mit dieser Bankprüfung und
Auswahl. Medieninhalt und RTOS-Zustellung bleiben Modelle; physischer
Kamera-Dateizugriff und dauerhafte Speicherung sind damit nicht freigegeben.

## Pointerfreies Dateiformat

`E1BK`, Version 1, hat genau 1984 Bytes: einen Header von 64 Bytes und drei
Records von je 640 Bytes. Es enthält keine RAM-Zeiger oder nativen Curve-/LUT-
Adressen. Ein Record besteht aus:

- privater ID und eindeutigem Namen mit maximal 31 druckbaren ASCII-Zeichen;
- zwei WB-Shifts, Korn-Gain und 33 H/S/L-Deltas für die elf bisher qualifizierten Records;
- 256 monotonen Tonkurvenwerten im Bereich 0..1023;
- ausdrücklich nullgesetzten Reservebytes.

Der Header bindet die Daten an den bekannten ursprünglichen E120-1.4-Main-Hash,
nennt Formatgröße, Recordzahl und Revision und enthält eine CRC32. Die CRC
erkennt Übertragungs-/Dateikorruption; sie ist keine kryptografische
Authentifizierung. Auch bei nachgerechneter CRC werden unzulässige Struktur,
IDs, Namen, Wertebereiche und Tonkurven abgewiesen.

Die Revision ist ein Formatfeld, kein bereits implementierter atomarer
Speicherzähler. Kamera-Dateisystem, Migration, Stromausfall und physische
Save/Reload-Vorgänge sind nicht qualifiziert. Die erzeugte `.lab-bank`-Datei
ist ein lokales Testartefakt, keine Olympus-Settings-Datei oder Firmware.

## Native Übernahme

Der Firmware-Prüfer läuft ohne gemappten Vendor-Main und ohne externe Services
als eigenständiger MN103-Code. Das erzwingt, dass die Prüfung keinen
ungeprüften Template-/Zielzeiger verwendet. Er prüft den vollständigen Inhalt
vor der Materialisierung.

Die Auswahl erhält von ihrem vertrauenswürdigen Aufrufer Bankpuffer, tatsächlich
gelesene Bytezahl, private ID sowie getrennte native SourceOwner für die
unveränderte Basis und den Ausgabeblock. Diese Zeiger kommen nicht aus der
Datei. Der Aufrufer muss den korrekt ausgerichteten Bankpuffer während des
Aufrufs unverändert und vollständig lesbar halten.

Nach der Bankprüfung wird die Basis nativ gehalten. WB und Korn der Basis
müssen neutral sein; alle HSL-Additionen werden vor Schreibzugriffen auf
16-Bit-Überlauf geprüft. Die Basis selbst muss beim Initialisieren aus den
qualifizierten Stockdaten bereitgestellt werden. Diese Boot-Anbindung fehlt
noch; im Test erfolgt die Bereitstellung über den vorhandenen Laborcompiler.

Der originale Slot-Selektor liefert einen freien Zielblock. Der Zusatzcode
kopiert die vollständige Basis, setzt die internen Zeiger neu und übernimmt
HSL-Deltas, WB, Korn und Tonkurve aus genau einem Bankrecord. Die nativen
Zusatzparameter außerhalb dieser Felder bleiben erhalten. Erst nach dieser
Vorbereitung werden alte Auswahl, Veröffentlichung und neue Auswahl über die
bereits geprüften Funktionen umgeschaltet.

Beschädigte Banken, ungültige IDs, ein nicht neutraler oder überlaufender
Basiszustand und ein bereits belegter Staging-Eintrag dürfen die wirksame
Auswahl nicht verändern. Ein Fehler in der späteren ursprünglichen
Modusumschaltung ist damit noch keine vollständig qualifizierte Transaktion
mit Rücknahme sämtlicher Kameraeinstellungen.

## Verbindung zur Aufnahme

Der Test lädt die lokal gespeicherte Bank erneut, wählt die drei IDs nativ und
erfasst jeweils ein Bild über den ursprünglichen Producer-Einstieg. Die
Verarbeitung der älteren Bilder erfolgt erst, nachdem die dritte Definition
gewählt wurde. So müssen drei getrennte Bildstände erhalten bleiben, obwohl
die Veröffentlichungsplätze wiederverwendet werden.

Die Definitionen heißen ausdrücklich Test A/B/C. Es sind keine abgestimmten
Classic-Chrome-, Classic-Negative- oder Acros-Rezepte. Der v1-Bankumfang bildet
die bisherigen begrenzten v2-Regler ab; insbesondere HSL-Deltas -17/0/17 sind
weiterhin Forschungswerte und keine vollständige fotografische Bedienoberfläche.
Weitere verlangte Regler, B&W-/Kornoptionen und Look-Abstimmung bleiben offen.

Menüintegration, ausgewählte ID über Neustarts, Kamera-Dateizugriff und sichere
physische Speicherung sind nachfolgende Schritte. Die erfolgreichen
Konfigurationsstufen bleiben Diagnosegrenzen mit den bisherigen Heap-, Cache-
und Pixel-Fixtures; kein fertiges Kamera-JPEG oder Ladepaket wird behauptet.

```sh
python3 -m unittest e120_lab.test_recipe_bank -v
python3 -m e120_lab.recipe_bank_native \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/recipe-bank-native-new
```

## Engere Bootstrap-Prüfungen

Ein erster Gesamtlauf endete schon beim unveränderten Helper-Loader an einem
lokalen Zeitlimit. Der originale [Kopierloop](evidence/helper-copy-bounded.json)
benötigt nur 24 Codebytes; die zwei [Startdaten-Ausschnitte](evidence/startup-data-bounded.json)
benötigen 36 beziehungsweise 37 Bytes. Diese Bereiche werden nun exakt statt
mit dem gesamten 21-MiB-Main gemappt. Instruktionen, Kopiergrenzen, Ladeparameter
und Ergebnisbytes werden weiter nativ geprüft; unerwartete Zugriffe außerhalb
der kleinen Ausschnitte würden fehlschlagen. Die resultierenden Helper- und
Startdatenhashes stimmen mit den früheren Prüfungen überein. Das erhöht keine
Zeitlimits und ersetzt keine Firmware-Ausführung durch einen Erfolgstub.

## Vorbereitung und Veröffentlichung getrennt

Die erweiterte Implementierung umfasst 1344 Bytes und exportiert zusätzlich
`bank_stage`, `bank_commit` und `bank_cancel`. [Transaktionsnachweis](PRESET-TRANSACTION.md).
Die bisherigen unmittelbaren Auswahlfälle sind mit dem neuen Code im
[aktuellen Drei-Preset-Lauf](evidence/complete-three-profiles.json) erneut geprüft.
Die früheren Berichte oben behalten ihre ursprünglichen Codehashes und ihren
jeweiligen Umfang; sie werden nicht rückwirkend als neue Läufe ausgegeben.
