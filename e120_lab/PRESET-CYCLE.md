# E120: automatische Übernahme am Metadaten-Aufrufpunkt

Stand: 31.10.2026. [Implementierung](preset_cycle.py),
[nativer Adapter](asm/preset_auto_prepare.s),
[Prüfbericht](evidence/preset-cycle.json).

## Warum nicht jeder Prepare-Aufruf ein neues Preset übernimmt

Ein vorhandener Job kann mehrfach vorbereitet werden. Insbesondere hat der
interne Worker `0x604864dd` eigene Prepare-Aufrufe. Eine globale Interception
des Prepare-Einstiegs würde diese mit einer neuen Auswahl verwechseln können.

Stattdessen ändert der Adapter genau den direkten Aufruf bei `0x604f2db5`
innerhalb des Parameterkonverters `0x604f2866`. Die normale Prepare-Funktion
`0x604860e4` selbst bleibt unverändert. Der gepinnte Code enthält sieben direkte
Konverter-Aufrufe, denen jeweils ein neuer Jobkonstruktor vorangeht:

| Konstruktor-Aufruf | Konverter-Aufruf |
| --- | --- |
| `0x604ed8f2` | `0x604ed905` |
| `0x604f32db` | `0x604f32ee` |
| `0x604f8ee4` | `0x604f8ef7` |
| `0x604fdd06` | `0x604fdd19` |
| `0x604fdeeb` | `0x604fdf01` |
| `0x604fdfa4` | `0x604fdfb6` |
| `0x604ff3f8` | `0x604ff40b` |

Der Konverter erhält das Bildkontextobjekt, dessen Feld +192 den Job und +188
die Metadaten bezeichnet. Er füllt die Jobparameter und erreicht danach den
interceptierten Prepare-Aufruf. Der Prüfbericht überprüft die direkten
Aufrufziele und bewahrt die Bytes zwischen jedem Konstruktor-/Konverterpaar.
Das ist eine statische Inventur der direkten Referenzen, keine Ausführung
aller sieben vollständigen Methoden und kein Ausschluss indirekter Aliasse.
Eine konkrete Kamerafunktion oder Aufnahmeart wird daraus nicht geraten.

## Verhalten des Adapters

Bei einer gültigen privaten v2-Quelle ruft der Adapter automatisch
`snapshot_take`, anschließend `snapshot_apply_wb` und dann die originale
Prepare-Funktion auf. Die Tests rufen Take/Apply/Drop dafür nicht mehr direkt.
Weitere interne Prepare-Aufrufe behalten dieselbe Bildkopie, auch wenn der
globale Quellenbesitzer inzwischen B statt A veröffentlicht hat.

Aktuell zugelassen sind der geprüfte gewöhnliche Schlüssel 3 und Grainy Film I
(`0x01010068`). Private Quellen in anderen Schlüsseln oder im nicht geprüften
Parameter-Sondermodus werden vor der originalen Vorbereitung mit `0x9ec2`
abgewiesen. Dasselbe gilt für den Headerpfad, der die WB-Berechnung auslässt.
Ohne private Quelle wird der normale Prepare-Aufruf unverändert ausgeführt.

Fehlgeschlagene Kopierallokation lässt keinen gehaltenen Quellenzähler zurück.
Eine bereits angelegte Kopie wird bei nachfolgender Ablehnung freigegeben.
Falls die originale Vorbereitung einen Fehler zurückgibt, entfernt der Adapter
die eigene Kopie und gibt den ursprünglichen Fehler weiter. Die
[gezielte Fehlerprüfung](PREPARE-ERRORS.md) hat in diesem zuvor unqualifizierten
Zweig eine Überschreibung des gespeicherten Fehlers durch die Rücksprungadresse
gefunden und korrigiert. Sie prüft die Bereinigung und Fehlerweitergabe mit
eingespeisten Prepare-Rückgabewerten, nicht jeden tatsächlichen Fehlerauslöser
oder jeden teilweise aufgebauten internen Prepare-Zustand.

## Eigentümer werden in der Originalreihenfolge gelöscht

Die vollständige originale Bereinigung `0x604f322c` löscht den Quellenbesitzer
bei `0x604f3236` **vor** dem Job bei `0x604f326d`. Die private Kopie darf deshalb
bei ihrer Freigabe nicht nochmals auf den ursprünglichen Besitzer zugreifen.

Der Test führt diese Bereinigung aus und entfernt freigegebene Host-Regionen
sofort. Die beobachtete Reihenfolge ist Quellenbesitzer → Job-Begleitobjekt →
private Kopie → Job. Es bleibt keine modellierte Heap-Allokation übrig; die
Korncache-Referenz kehrt auf den Stand vor der Jobkonstruktion zurück.

Anschließend laufen im selben Emulatorzustand die originalen Konstruktoren
erneut und erhalten dieselben zuvor freigegebenen Adressen. Dabei bleiben die
globalen Generationenzähler und Konfigurationscaches erhalten. Der nächste
automatische Aufruf muss B mit anderen Farben, WB-Shifts, Korn-Gain und einer
anderen Schluss-Tonkurve übernehmen.

Die Originalbereinigung leert das Quellenfeld +196, aber nicht das Jobfeld +192.
Letzteres ist danach ein alter, freigegebener Zeiger. Es wird nicht als lebender
Job behandelt: Vor weiterer Benutzung ist ein neuer Konstruktor erforderlich.

## Tatsächlich ausgeführter Prüfumfang

- Native Prepare-Aufrufersequenz `0x604f2daa..0x604f2dbc`, einschließlich
  Statusstore im Kontext, Jobübernahme und dem neuen Adapter.
- Zwei automatisch gebundene Jobs A/B im selben Speicherzustand; A bleibt
  bei zwischenzeitlicher globaler Veröffentlichung von B unverändert.
- Pro Job die drei Konfigurationsstufen aus der Körnungsintegration. WB-Gains
  und die unterschiedlichen Schluss-Tonkurven werden zusätzlich geprüft.
- Native synchrone Worker-Sequenz `0x604f27e4..0x604f27f6` bis zum echten
  Allokationsfehler `0x9ec3`. In diesem Originalweg folgt auf diesen Fehler
  **kein** bedingungslos ausgeführtes Finish. Fehlerprotokollierung nach dieser
  Grenze wird nicht als ausgeführt ausgegeben.
- Vollständige native Kontextbereinigung mit frühem Freigeben der Quelle,
  erneute Konstruktion, zwei Ablehnungsfälle und bytegleicher kompletter Job
  bei fehlender privater Quelle gegenüber dem ursprünglichen Aufrufziel.

## Offene Verbindung zum Kameraziel

Der Test setzt nach dem Füllen der Metadaten ein. Die Herkunft der privaten
Rezeptauswahl und ihr Eintrag in den richtigen aufgenommenen Bildkontext sind
weiterhin Testeingaben. Menüauswahl, Speicherung und die gesamte native
Rezepterzeugung sind noch nicht angebunden. Außerdem ist nicht bewiesen, dass
alle gewünschten Kamera-Aufnahmearten diesen Konverterpfad benutzen.

Positive Konfigurationsstufen bleiben Diagnosegrenzen mit den erklärten
Zwischenbild-/Korncache-Fixtures. Erfolgreiche ISP-Ausführung, kalter Texturaufbau,
sichtbare JPEGs, physische Codeplatzierung und Wiederherstellung sind offen.
Dieser Anschluss ist kein ladbares Kamerapaket.

```sh
python3 -m e120_lab.preset_cycle \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --build-dir generated/preset-cycle-new-build \
  --out generated/preset-cycle-new.json
```

Kein Kamerazugriff, Firmware-Export oder Update.
