# E120: echter äußerer Aufrufweg und korrigierte Einstiege

Stand: 31.10.2026. [Probe und Kandidat](preset_capture_order.py),
[zusätzlicher Maschinencode](asm/preset_outer_route.s),
[nativer Bericht](evidence/preset-capture-order.json).

## Wichtige Korrektur des bisherigen Integrationsstands

Die frühere Körnungsprobe hat ihre Bausteine in einer ausdrücklich vorbereiteten
Reihenfolge aufgerufen. Beim Einstieg über den übergeordneten Originalcode zeigt
sich: **Ein gewöhnlicher interner Modus 3 läuft am bisherigen Grain-Routing-Hook
vorbei — sogar wenn im Labor bereits ein Preset gebunden wurde.**

Das widerlegt nicht die geprüfte Mischerrechnung, Farb-/Tonwertübertragung oder
WB-Arithmetik. Es zeigt aber, dass diese funktionierenden Bausteine noch nicht
an einem vollständig belegten echten Aufnahmeweg hingen. Die älteren Berichte
bleiben Nachweise ihrer begrenzten Tests, keine funktionierende Kamerafirmware.

Die neue Probe korrigiert die Routing-Position für bereits gehaltene Presets
und verlegt den WB-Aufruf auf den tatsächlich vom untersuchten normalen
Dispatcher benutzten Erwerbsweg. Eine ausreichend frühe Presetübernahme für
Körnung und ihre komplette Lebensdauer sind weiterhin offen.

## Der tatsächlich ausgeführte Klassifikator

Der Originalcode bei `0x6048699f` entscheidet zuerst nach den Metadaten des Jobs:

| Eingang im Test | Aufgerufener Originalweg |
| --- | --- |
| Gruppe 0, interner Modus 3 | `0x60498dc3 → 0x6049a6aa` |
| Grainy Film, Gruppe 1 | `0x6048815f → 0x604892ee` |

Die alte Erweiterung saß erst bei `0x604892ee`. Im normalen Zweig wurde sie
somit gar nicht ausgeführt. Zwei negative Regressionszeugen zeigen dies mit
und ohne vorab gehaltenes Preset. Das Ergebnis bleibt Modus 3 und hat bei
Job-Byte 23 =0 die Einträge `0x6049a171`, `0x6049a1d1`, `0x60487fde`.

Der ursprüngliche Konstruktor schreibt bei `0x60485d9d` außerdem ausdrücklich
null in Job +13332. Ein eigener nativer Ausschnitt bestätigt dieses Löschen.
Die anschließende Klassifikation wird im Konstruktor bei `0x60486043` aufgerufen.
Damit darf eine schon vorhandene Bindung an dieser Stelle nicht aus unseren
früheren separat vorbereiteten Testjobs als gegeben angenommen werden.

## Früheres Routing: korrigierter, aber noch bedingter Kandidat

Ein zusätzlicher 129-Byte-Block greift jetzt am Klassifikator `0x6048699f` ein.
Der alte innere Routing-Hook wird für diesen Kandidaten zurückgenommen.

**Voraussetzung bleibt ein korrekt gehaltenes eigenes Preset.** Die Erweiterung
liest nicht ersatzweise einen globalen aktuellen Zeiger, wenn dem Job diese
Referenz fehlt. Das wäre genau der ungeschützte Mischzustand, den wir vermeiden
müssen. Ohne Bindung bleibt der Originalweg erhalten.

Bei vorab gebundenem Testpreset mit Korn-Gain >0 wechselt die Metadatengruppe
vor der echten Verzweigung. Originalcode wählt anschließend die drei
Grainy-Film-Einträge. Abhängig vom ausdrücklich variierten Job-Byte 23 kommt
`0x60487fde` als weiterer Eintrag hinzu. Das Byte wird hier nicht als eigenständig
steuerbarer GUI-Schalter bezeichnet; es beeinflusst auch Größenverarbeitung.

Acht Gegenproben erhalten die Originalauswahl: fehlende Bindung, Gain 0,
gewöhnliche Modi, beide unmarkierten Grainy-Film-Varianten und nicht unterstützte
Formatbits. Die Referenzzähler und Presetdaten bleiben durch das Routing gleich.

## Originaler Dispatcher läuft bis zur Zwischenpuffer-Anforderung

Nach der korrigierten Klassifikation läuft die native Schleife `0x604863fe`
weiter, ohne die einzelnen Jobs von außen in der gewünschten Reihenfolge
aufzurufen. Sie erreicht:

1. `0x60488920` bei Listenindex 0;
2. `0x6048c10a` bei Listenindex 1;
3. die originale Allokationsanforderung `0x604826c0` aus diesem Worker.

Der native Worker erzeugt in diesen Eingaben eine Beschreibung mit Format
`0x0302`, Stride/Breite 4608, Höhe 3456 und fordert **31.850.496 Bytes** mit Tag
`0x1010` an. Die Größe entspricht 4608×3456×2. Diese Werte stammen aus dem
Originalcode, nicht aus einem als erfolgreich vorgegebenen Allokatorresultat.

Die Ausführung hält **vor** der Allokation. Die Vorbedingungen für Startindex,
Fehlerstatus und Token sind explizite Laborwerte; die komplette Prepare-Funktion
wurde davor nicht ausgeführt. Die native Referenz bleibt bis zu diesem Halt
gehalten. Das ist kein Nachweis fertig erzeugter Zwischenbilder, Textur,
JPEG-Ausgabe oder der späteren Freigabe des gesamten Korn-Jobs.

## WB an den echten normalen Erwerbsweg verlegt

Die ursprüngliche WB-Erweiterung griff beim speziellen Wrapper `0x60498d8a`
am Call `0x60498d9a`. Der hier tatsächlich erzeugte normale Jobplan verwendet
stattdessen den zweiten Worker `0x6049a1d1` und erwirbt seinen Parameterblock
bei **`0x6049a214`**.

Der neue Kandidat stellt den alten speziellen Call wieder her und lässt den
unveränderten 450-Byte-WB-Code vom normalen Erwerbs-Call aus laufen. Die native
Kette wird vom äußeren Klassifikator über die Iteration bis hinter diesen
Erwerb ausgeführt; eine separate Host-Bindung davor entfällt.

| Vergleich | Vorherige Erweiterung | Neue Position |
| --- | --- | --- |
| Aufgerufener Erwerbsweg | normaler Originalweg, alter Hook nicht erreicht | derselbe Originalweg mit WB-Erweiterung |
| WB-Shifts nach Erwerb | vorgegebene Eingangs-Werte +6/−6 | Preset-Werte −2/+3 |
| Hauptbild-Gains | 640 / 376 / 256 / 256 | 460 / 374 / 256 / 256 |
| Referenzen direkt nach Erwerb | 1 | 1 |

Die Gains bleiben synthetische, zuvor geprüfte Eingaben. Die Zahlen sind keine
Sensorkalibrierung oder ein fertiges Filmrezept.

Diese normale, **späte** Stufenbindung löst den frühen Bedarf der Körnungs-
Klassifikation noch nicht. Sie zeigt aber, wo die normale Verarbeitung den
Block tatsächlich übernimmt und wo der WB-Eingriff nachweislich ausgeführt wird.

## Fehlende Vorbedingungen nicht durch erfolgreiche Bilder ersetzen

Der Native-Lookup `0x604810e3` liefert für Größen-Selektor 0 keinen Datensatz.
In der entsprechenden Null-Fixture stoppt sowohl alter als auch neuer Kandidat
beim Nullzugriff in `0x604877c2`. Das ist ein ungültiger Testeingang, kein neu
entdeckter physischer Kameraabsturz. Für Selektor 1 liefert der Originalcode
4608×3456 und ein weiteres rohes Datenwort 772; eine GUI-Zuordnung wird daraus
nicht geraten.

Mit diesem nichtnull Datensatz erreicht die normale Fortsetzung eine echte
Operation-Token-Anforderung bei `0x60482c79`. Hier wird ausschließlich ein
**Reservierungsfehler (Rückgabe 0)** eingespeist. Danach laufen die originalen
Fehler- und Freigabepfade weiter:

- Fehlercode `0x9ec6` kehrt zum ursprünglichen Dispatcher-Caller zurück;
- der Besitzerzähler steht wieder auf 0;
- Job +13332 ist wieder null;
- Stack und gesicherte Register sind wiederhergestellt.

Dies gilt für die vorherige und die korrigierte WB-Position. Es ist ein belegter
Fehlerfall, keine native RTOS-Reservierung und keine vorgetäuschte erfolgreiche
Bildverarbeitung. Erfolgsende, Abbruch und alle anderen Fehlerpfade sind damit
noch nicht vollständig qualifiziert.

## Verbleibender zentraler Integrationspunkt

Für ein ganzes Körnungspreset muss die Firmware den Presetstand **vor** der
normal/ART-Klassifikation erfassen und bis zum Ende der relevanten Teilaufträge
behalten. Danach braucht sie passende Freigaben auf Erfolg, Fehler und Abbruch.
Die bereits vorhandenen späteren Erwerbs-/Freigabe-Wrapper dürfen dabei weder
doppelt zählen noch den noch benötigten Job-Zeiger löschen.

Das ist mehr als das Verschieben eines Aufrufs. Die neue frühere Verzweigung
behebt die Auswahlposition, liefert aber ausdrücklich noch keine vollständige
Besitzlösung. Ungebundene echte Eingaben aktivieren deshalb noch kein neues
Körnungspreset. Menü, Speichern, Kameraplatzierung und physische Erprobung folgen
erst mit einer belastbaren Aufnahmekette. Kein Firmwarepaket und kein Kamerazugriff.

## Reproduktion

```sh
python3 -m e120_lab.preset_capture_order \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --build-dir generated/capture-order-new-build \
  --out generated/capture-order-new.json
```

Der Bericht enthält die negativen Zeugen des alten Einstiegs, die tatsächlichen
Call-Reihenfolgen, Größen-/Allokationsanforderungen, den expliziten Fehlerfall,
Grenzen und Quell-/Emulatorhashes. Ältere Belege werden nicht überschrieben.
