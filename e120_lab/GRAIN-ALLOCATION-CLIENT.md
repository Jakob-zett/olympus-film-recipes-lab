# E120: native Korn-Reservierungsanforderung über den Job-Callback

[Probe](grain_allocation_client.py),
[Ergebnisse](evidence/grain-allocation-client.json).

Der bisher modellierte erste Reservierungsschritt der Kornvorbereitung ist
jetzt bis zum Eintritt in den kritischen Abschnitt des tatsächlichen Speicher-
Backends verfolgt. Der Textur-Builder, der Allokationswrapper, der originale
Job-Callback und die vorgelagerten Registrierungs-/Diagnoseroutinen laufen
nativ. **Eine erfolgreiche Allokation oder ein Pufferzeiger wird nicht
modelliert; die Reservierung bleibt am ausgewiesenen Haltepunkt unvollständig.**

## E120-spezifische Callback-Bindung

Der native Wrapper bindet bei `0x604e6710` den Callback `0x604e2d3e`.
Operation 18 behandelt dessen Reservierungsanforderung; Operation 19 gehört
zum Freigabepfad. Die neue Probe liefert dem Job ausdrücklich dieses bekannte
Callback-/Metadatenpaar. Die vollständige Job-Konstruktion und der tatsächliche
Aufnahmebesitzer werden nicht als ausgeführt ausgegeben.

Die Registrierung `0x604e65dc` ordnet logische Job-IDs 1–9 neun **16-Byte-
Metadatenzeilen** bei `0x6188ef18` zu. Das ist ein E120-Vertrag und keine
Übernahme der anders aufgebauten PEN-F-Metadatenstruktur. Die Einträge sind
keine freien Profilplätze.

Fünf native Registrierungsfälle prüfen:

- ID 1 und ID 9 mit den richtigen Zeilenadressen;
- Ablehnung der IDs 0 und 10 mit `0x9c82`;
- Ablehnung eines Null-Ausgabezeigers mit `0x9c81`;
- Erhalt aller nicht zu schreibenden Metadaten-/Ausgabebytes.

Der zugehörige Owner-Zeiger ist in diesen Fixtures ausdrücklich null. Daraus
wird keine reale Capture-Ownership abgeleitet.

## Voraussetzungen und native Initialisierung

Die elf Abschnitt-3-Initialisierer bauen die bekannten Speicherdescriptoren
auf. Zusätzlich führt die Probe die originalen Routinen aus für:

- den 1208-Byte-Diagnoseverlauf bei `0xa1c26b4c`;
- die interne `btrace`-Einstellung mit deaktivierter Ausgabe;
- die vier Software-Sperrbytes bei `0xa1c2b734`;
- die Job-Metadatenregistrierung.

CPU 0, die bisherigen Resource-Flags und das Ausgabe-Flag bei `0x6188ee86`
mit Wert null bleiben explizite Testannahmen. Ein abgeschlossener physischer
BSS-/DMA-Clear oder vollständiger Boot wird nicht behauptet. Der Diagnose-
verlauf wird trotzdem vom Originalcode beschrieben; seine Aufrufe werden
nicht durch einen Stub ersetzt.

Die Resource-Verzeichnisbytes stammen aus dem bereits dokumentierten
Transfermodell mit exakten Bytes der offiziellen Firmwaredatei. Innerhalb der
neuen Builder-/Callback-Fortsetzung wird kein Service-Erfolg modelliert.

## Beobachtete Reservierungskette

Für die drei internen Formatwerte 2, 3 und 4, jeweils mit Anfangsmuster `0xa5`
und `0x5a`, entsteht derselbe erste Quelltextur-Antrag:

| Feld | Wert |
|---|---|
| Reservierungswrapper | `0x60482b37` |
| angeforderte Bytes | `0x240400` = 2.360.320 |
| Descriptor-Tag | `0x11100` |
| ausgewählter Callback | `0x604e2d3e` |
| erreichter Speicher-Backend | `0x6050bcc7` |
| unverändert weitergereichte Größe | `0x240400` |
| Backend-Klasse | 3 |
| nächster Haltepunkt | vor `0x60088483`, Rücksprungadresse `0x6050c134` |

Am letzten Punkt steht der Eintritt in einen kritischen Abschnitt bevor.
Es wird keine Antwort dieser Funktion und kein erfolgreicher Backend-Rücklauf
vorgegeben. Das Allokationszeigerfeld des Descriptors ist weiterhin null.
Der nachfolgende Zieltextur-Antrag wird noch nicht ausgeführt.

## Fehlerpfade bleiben unterscheidbar

| Gegenprobe | Wrapper-Rückgabe | äußere Builder-Rückgabe |
|---|---|---|
| Callback fehlt | `0x9ec3` | `0x9ec3` |
| Metadatenzeiger fehlt | `0x9e01` | `0x9ec3` |
| Metadateneintrag ist inaktiv | `0x9e01` | `0x9ec3` |

Diese Fehler entstehen absichtlich in unvollständigen Fixtures und werden
nicht als Fehler einer realen Kamera interpretiert. Sie zeigen, dass ein
äußerer Fehlercode allein die innere Ursache nicht eindeutig beschreibt.
Die nativen Aufrufe kehren mit wiederhergestelltem Stack und gesicherten
Registern zurück; es erscheint kein zugewiesener Pufferzeiger.

Eine vierte Gegenprobe lässt das Diagnose-Ausgabe-Flag ungemappt. Der
Originalcode stoppt dann genau beim Read von `0x6188ee86`. Die Probe füllt
die unbekannte Stelle nicht nachträglich mit einem Erfolgswert.

## Weiter offen

Die eigentliche Speicherreservierung, reale Exklusion/Nebenläufigkeit,
Pufferlebensdauer, Zieltextur-Allokation, Freigabe und Pixelverarbeitung sind
noch nicht qualifiziert. Die neue Etappe ersetzt daher nicht alle früheren
Allokationsmodelle. Sie liefert einen konkreten nativen Anschluss und
Fehlervertrag für ihre weitere Ablösung.

Neue Profile und unabhängige Kornstärke/-größe werden hierdurch nicht als
fertig ausgegeben. Kein Kamerazugriff, Firmwareexport oder Flash-Vorgang.

```sh
python3 -m e120_lab.grain_allocation_client \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-allocation-client-new.json
```

Fünf Registrierungsfälle, sechs native Allokationsgrenzen und vier Gegenproben
sind im Bericht mit Quell-/Emulator-Hashes festgehalten. Die
[allgemeinen Offline-Tests](evidence/checks-grain-allocation-client.json) stehen
separat.

Die [nachfolgende Reservierungsprobe](GRAIN-NATIVE-RESERVATION.md) modelliert
nur die geprüfte Exklusionsmechanik und lässt Pool-/Header-/Adresswahl nativ
laufen. Der hier beschriebene strengere Stopp vor der Exklusion bleibt erhalten.
