# Olympus E-M10 II / E120 – Offline-Firmware-Labor

Stand: 1. November 2026. Lokaler Forschungszweig `experiment/e120-offline-hsl`.
Ausgangspunkt: [fishcu/oly_fw_analysis](https://github.com/fishcu/oly_fw_analysis/tree/539fcf1fa9eda5fdef8ede4deeab94a4691d94c3),
Commit `539fcf1fa9eda5fdef8ede4deeab94a4691d94c3`.

**Aktueller Arbeitsplan:** [Ein vollständiger Myset-Presetablauf bis zum Kameratest](e120_lab/EXECUTION-PLAN.md).
Integration, Bildparameter, Speicher/Laden und Gegenprüfung werden parallel
bearbeitet. Körnung bleibt Bestandteil des ersten Testrezepts. Die unten
aufgeführten Etappen sind historische Einzelbelege und keine kumulative
Kameratest-Freigabe.

**Desktop-Look-Test (22.11.):** Der [Look-Test](e120_lab/LOOK-TEST.md) vergleicht
die Olympus-Entwicklung mit Fujis offiziellen LUTs auf derselben RAW. Classic
Chrome ist überwiegend schon mit vorhandenen Reglern erreichbar; HSL verfeinert.
Classic Negative braucht vor allem tonwertabhängige Tönung, nicht HSL.
Idealisierte Modelle an einem Foto, keine Kamerawerte.

**Späte Auswahl und private Rückkehr:** Der [späte Adapter](e120_lab/MYSET-LATE-ADAPTER.md)
führt den Original-Shortcut-Pfad mit übersprungenem Core aus und aktiviert
erst nach passendem Handoff und Bank-Readback. Der
[Return-Adapter](e120_lab/MYSET-RETURN-ADAPTER.md) prüft A → B → A sowie ID 0
und erhält bereits erfasste A-/B-Daten nach Stop. Erfolgreicher früher Abschluss
beziehungsweise ursprünglicher Settings-Restore sind dabei ausdrücklich
Testvorbedingungen. Die drei Teile sind noch nicht als vollständiger Kamera-
UI-Hook verbunden; es gibt weiterhin keine Freigabe zum Aufspielen.

**Neuer Anschluss-Prototyp:** Der [frühe Myset-Adapter](e120_lab/MYSET-EARLY-ADAPTER.md)
verwendet echte Runtime-Aufrufe und das originale C0/16-ABI. Für Keys 53–55
ist Pending vor dem Stock-Core belegt; neue Captures und Wiedereintritt werden
abgewiesen. Der tatsächlich inhibierte Original-Core wird ausgeführt und nativ
abgebrochen, ohne die vorherige Auswahl zu verlieren. Keine erfolgreiche
Originalanwendung wird simuliert. Der Adapter ist noch nicht im Kamera-Kandidaten
installiert; später Abschluss, vierter Myset und Rückkehr bleiben offen.

Der [Fokus-Empfänger](e120_lab/FOCUS-RECEIVER.md) ist eingegrenzt. Er benötigt
eine größere gültige Take-Konfiguration; das beobachtete Payloadwort ist kein
einfacher Richtungswert und erhält keine erfundene Erfolgsantwort.

**Aktuelle Originalgrenze:** Die [beiden Recording-Setter](e120_lab/FILENAME-MEMORY.md)
für Filename-Memory und vier Custom-Bytes sind für die beobachteten Kontexte
0/1 nativ geprüft. Der verbundene Lauf erreicht danach
`api_rec_Update_FocusRingDirection` (Ziel `0x68`, Kommando `0x16`) und hält
vor dieser bislang nicht qualifizierten Anfrage. Weiterhin kein vollständiger
Myset-Rücklauf, kein Kamera-Zugriff und kein aufspielbares Preset.

**Neuester verbundener Lauf:** Der [Dienstverbund](e120_lab/MYSET-SERVICES.md)
führt Display-Dispatch, Handler und Antwortaufbau im selben Zustand aus;
RPC-Transport und Task-Vorfilter bleiben erklärte Modelle. Der Fall ohne
weitere Eingaben, der originale Benachrichtigungs-FIFO und ein nativ wirkungsloser
Blitz-Abschaltbefehl sind zusätzlich abgegrenzt. Zwei RAM-Ausgaben werden erst
nach echten Originalstores lesbar. Unbekannte Eingaben bleiben ungemappt.
Der vollständige Vorstufenaufruf ist weiterhin offen, aktuell bei `0x6004261c`.
236 Werkzeug-/Unit-Tests bestehen; keine Kameratest-Freigabe.

**Neuester Integrationsstand:** Ein [einziger Firmware-Startaufruf](e120_lab/EMBEDDED-START.md)
übernimmt nun die eingebettete Grundlage und Bank. Neun Fehlerfälle, erneuter
Start, Wiedereintritt und ein nach vollständigem Runtime-Abbau weiterverarbeitetes
Kornbild bestehen. Der Code ist tatsächlich mit Seed und Bank verlinkt;
ein Kamera-Ereignis ruft ihn noch nicht automatisch auf.
Der [Myset-Lauf mit nativ gespeicherter Current-Bank](e120_lab/MYSET-DISPLAY-RPC.md)
schließt fünf Belichtungsaufrufe ab und erreicht danach eine synchrone
Display-Anfrage. Empfänger, Kommandohandler und Antwortaufbau sind inzwischen
eingegrenzt und separat nativ geprüft. Ihre gemeinsame Transport-/Antwortfolge
ist noch nicht verbunden; der gesamte Myset-Aufruf bleibt unvollständig.

**Ergebnisse der parallelen Umsetzung:** Eine [feste neutrale Grundlage](e120_lab/BASELINE-SEED.md)
ersetzt für den Preset-Basisaufbau die bisherige Aufnahmeauftrag-Fixture.
Vier Format-/Farbraumfälle und ein gebundenes Farb-/WB-/Ton-/Kornrezept
bestehen auch nach [isolierter MULQU-Korrektur](e120_lab/MULQU-QUALIFICATION.md).
Ein [größerer Link-Kandidat mit eingebetteter Bank](e120_lab/evidence/expanded-bundle.json)
läuft durch originale Ladeanforderung, zwölf Konstruktoren und Ready-Publikation;
physische Platzierung und automatischer Rezeptstart bleiben offen.
Die [Myset-Rückkehrprüfung](e120_lab/MYSET-HOOK-CONTRACT.md) zeigt, weshalb
Core-Status null allein kein ausreichender Erfolgspunkt ist. Zwei begrenzte
[Fortsetzungen](e120_lab/EXPOSURE-SLOT-STATE.md) erreichen drei vollständig
geschriebene Ausgabeblöcke, aber noch keinen Rücklauf: aktueller Stopp
`0x6059cfaf`, `full_prestage_returned=false`. Weitere Zustandsnachbauten werden
nicht automatisch fortgesetzt. Kein installierbares Preset und kein Kameratest.

**Kernel-Exklusion nativ weitergeführt:** Die [Original-Sperr-/Restorefolge](e120_lab/KERNEL-EXCLUSION.md)
läuft jetzt unter einem ausdrücklich deklarierten CPU0-Task ohne anstehenden
Wechsel. Verschachtelung, Interrupt- und Bootpfad sowie Fehler-/Wechselgrenzen
sind getrennt geprüft. Der verbundene Lauf erreicht `0x6058aae0` mit wieder
freigegebenen Dispatch-/Gatezuständen; dort fehlt noch `0x618a1d18`.
Ein vollständiger Myset-Aufruf oder echter Kamera-/RTOS-Zustand ist nicht belegt.

**Originalablauf bis zur Kernelschutzfunktion:** Der [TakeFcs-Aufbau](e120_lab/EXPOSURE-STATE.md)
ist um Original-Trace-Reset, 392 Objektbytes, 28 Record-Bindungen und den
32-Byte-Nachbarbereich ergänzt. Die Teilprüfungen bestehen. Der verbundene
Myset-Lauf erreicht jetzt `0x60088483` und hält am noch unbekannten Kernelmarker
`0x8ff003fc`. Bootphase und laufender Task dürfen dort nicht gleichgesetzt
werden. Ein vollständiger Myset-Abschluss ist weiterhin nicht belegt.

**Neue Grenze und geprüfte private Rückkehr:** Mit dem ausdrücklich modellierten
Start-Löschauftrag erreicht der Myset-Core nun den Konfigurationsring bei
`0xa1c47c84`. Dessen [Originalinitialisierer und Getter](e120_lab/EXPOSURE-STATE.md)
sind in zwei Reset- und zwölf Getter-Fällen geprüft. Der verbundene Lauf erreicht
nach dem zusätzlich geprüften Software-Ladestatus nun den nächsten offenen
Statuszugriff bei `0xa1c2db94`. Für die Rückkehr ist zusätzlich
[Prepare-ID 0](e120_lab/PRESET-TRANSACTION.md) implementiert, um nur die private
Rezeptbindung zu lösen und Bank/Bildkopien zu erhalten. Der native Integrationstest
dieser Erweiterung besteht mit 1.745.497 Instruktionen und ohne eigene Speicherlecks.
Das qualifiziert die private API, noch keinen abgeschlossenen Myset-Anschluss.
Laden/Start und alle 21 Gate-Fälle bestehen erneut für diesen Code.
Auch die bisherige Prepare-/Commit-/Fehlerfolge besteht als Regression
mit 2.718.325 nativen Instruktionen und ohne eigene Allokationsreste.
Die aktualisierte Bereichsprüfung bestätigt weiterhin 47 Rohmuster,
33 begrenzte Einordnungen und 14 offene Fälle; keine physische Speicherfreigabe.

**Belichtungsfunktion jetzt betreten:** Der [native Initialisierer](e120_lab/EXPOSURE-STATE.md)
bindet 127 Records; zwei Speicherfüllungen ergeben identische gültige Daten.
321 vom begrenzten Aufbau nicht initialisierte Bytes bleiben unzugänglich.
Der durchgehende Myset-Lauf erreicht nach 11.353.371 Originalinstruktionen
ein noch fehlendes Nachrichtenfeld bei `0x618aa1a4`; die Belichtungs-Sperre ist
dabei noch gehalten. Der Paketabsender ist eingegrenzt, Übergabe und voller
Myset-Abschluss sind offen. Kein erfolgreicher Abruf und keine Ladefreigabe.

**Myset-Ereignisbindung:** Die [UI-/Vorstufenprüfung](e120_lab/MYSET-UI-ROUTE.md)
zeigt einen frühen Einstellungswechsel vor dem Steuerkommando. Die Vorstufe
sichert Bank 0 und lädt Bank 5; die originale Belichtungs-Neuberechnung bleibt
offen. Äußere Null-Rückläufe und das Shortcut-Flag können trotz innerer Ablehnung
auftreten. Ein bereits aktiver Shortcut kann außerdem den späten Core-Aufruf
überspringen. Diese Grenzen müssen vor einer Rezeptaktivierung berücksichtigt
werden; die Myset-Anbindung ist noch nicht installiert und kein Kameratest freigegeben.

**Capture während des Wechsels:** Der [originale Producer-Eingang](e120_lab/TRANSACTION-CAPTURE.md)
weist neue ungebundene Bildaufträge während Auswahl, Pending, Finish, spätem
Fehler und Stop ab. Bereits erfasste Rezeptkopien und frühere Fehler bleiben
erhalten. Getrennte Interleave-Stacks, ursprüngliche Prepare-Fehlerweitergabe,
normaler Drei-Preset-Betrieb und die erweiterte S2-Platzierungsprüfung bestehen.
Der vollständige Myset-/Shutter-/UI-Anschluss fehlt weiterhin.

**Vorbereiteter Rezeptwechsel:** [Prepare/Commit/Cancel](e120_lab/PRESET-TRANSACTION.md)
trennt das Vorbereiten von der Aktivierung. Ein tatsächlich gesperrter Original-
Myset-Aufruf lässt sich abbrechen, ohne den alten Look zu ersetzen. Leser und
Schreibsperre blockieren die Veröffentlichung; ein später Aktivierungsfehler
wird als eigener Zustand erkannt und kann ausdrücklich aufgeräumt werden.
Die APIs sind noch nicht als Myset-Hook installiert. Der neue Transaktionslauf,
der bisherige Drei-Preset-Lauf und die Startprüfung bestehen.

**Verbundener Runtime-Dateiimport:** Ein [einziger Firmware-Aufruf](e120_lab/RUNTIME-BANK-IMPORT.md)
liest, prüft und übernimmt die Rezeptdatei in die eigene Bank. Auswahl läuft
nach Entfernen des Lesepuffers; erfasste Bilder werden nach Entfernen von Bank
und Ownern korrekt konfiguriert. Fehler, Reentry und ein unklarer Close-Ausgang
sind geprüft. Dateiinhalt/RTOS-Zustellung bleiben Modelle, Kameraereignis und
physische SD-Zuordnung fehlen; keine dauerhafte Kamera-Speicherung behauptet.

**Eigene Rezeptbank im RAM:** Die [Laufzeitbank](e120_lab/OWNED-RECIPE-BANK.md)
wird vor und nach dem Kopieren geprüft und bis zum Stop selbst gehalten.
Auswahl bleibt nach Änderung des Eingabepuffers korrekt; erfasste Bilder bleiben
nach dem Freigeben von Bank und Ownern verarbeitbar. Der native Lauf besteht.
Das ist noch keine dauerhafte Kamera-Speicherung oder automatisch beim Start ausgelöste Importkette.
Der [originale Take-Reset und Query 10](e120_lab/TAKE-STATE.md) sind separat
geprüft; der deklarierte Resetwert führt den Myset-Rückweg bis zur weiterhin
offenen Belichtungs-Neuberechnung, nicht bis zu einem vollständigen Abruf.

**Myset-Abruf weiter verfolgt:** Die [originalen Recall-Wege](e120_lab/MYSET-RECALL.md)
sichern den Rückkehrzustand in Bank 0, erhalten ihn beim Shortcut-Wechsel
und laden ihn beim Zurückschalten. Kopien und Grenzen sind bytegenau geprüft.
Der Testaufbau verwendet dafür jetzt originale Settings-Arbeitsbereiche:
freie Hostadressen hatten einen Store-Klassifizierer verfälscht. Vollständige
Rückkehr, Aufnahmezustands-/Belichtungs-Callbacks und die Rezeptanbindung
sind noch offen; Property 41 allein ist kein Abschlussereignis.

**Neue Verwaltung / Bedienrichtung:** Der [native Start-/Stop-Lebenszyklus](e120_lab/PRESET-RUNTIME.md)
legt beide Arbeits-Owner an, erzeugt die Grundlage, wählt Bankrezepte und räumt
bei Fehlern oder Stop auf. Bereits erfasste Bilder werden nach Zerstörung beider
Owner weiterhin mit ihren eigenen Werten verarbeitet. Die Bedienung soll an
[Mysets](e120_lab/MYSET-INTEGRATION.md) anschließen; 48 originale Zuordnungsfälle
sind geprüft, ein tatsächlicher Myset-Wechsel mit Rezeptaktivierung aber noch nicht.

**Neue kameraseitige Grundlage:** Der [native Basisaufbau](e120_lab/NATIVE-BASELINE.md)
erzeugt jetzt den kompletten 4184-Byte-Ausgangsblock über Originalselektoren,
eigene Kopierroutinen und native Veröffentlichung. Python liefert diesen
Payload im verbundenen Test nicht mehr. Vier Format-/Farbraumvergleiche,
17 Eingangs-/ABI-Fälle und der anschließende Drei-Preset-Lauf bestehen.
Ein tatsächlicher Aufnahmeauftrag, Task-/Startanschluss und vollständige
Owner-Lebensdauer auf der Kamera müssen noch angeschlossen werden.

**Neuester Integrationsstand:** Das [gemeinsame Modul](e120_lab/COMPLETE-BUNDLE.md)
verlinkt die eigenen Routinen einschließlich der privaten Rückkehr-API
in einen 7644-Byte-Codeblock mit expliziter Registry.
Vier vorgeschaltete Prüfungen verhindern Aufrufe vor Abschnitt-3-Bereitschaft.
Der originale Ladeaufruf und die Konstruktorliste bestehen im begrenzten nativen
Test; der Transfer bleibt modelliert. Ein weiterer Lauf entfernt alle neun alten
Labor-Codeblöcke und bestätigt Import, Auswahl, Bildzuordnung, Prepare und erste
Farbstufe sowie fünf Importfehler ausschließlich am neuen verlinkten Code.
Inzwischen besteht zusätzlich der Drei-Preset-Lauf am neuen Ladeort: beide
Korn-Presets erreichen ihre drei Konfigurationsstufen, das dritte den Weg ohne
Korn; zuvor erfasste Bilder behalten ihre eigenen Werte. Die erweiterte
Speicherprüfung klassifiziert 33 von 47 Rohmustern; 14 bleiben offen.
Physischer Speicher, vollständiger Boot, Menü, dauerhafte Speicherung und JPEG-
Ausgabe bleiben unqualifiziert. Es wird kein Firmware-Container exportiert.

**Vorangegangener Anschluss:** Der [Read-only-Import](e120_lab/BANK-IMPORT.md) verbindet
die originalen Datei-Wrapper und den FILECLBK-Router mit Bankprüfung,
Auswahl, Capture und erster Farbstufe in einem gemeinsamen Emulatorzustand.
Die gelesenen Staging-Bytes werden direkt weiterverwendet. Dateiinhalt und
RTOS-Zustellung bleiben Modelle; kein Kameramedium wurde angesprochen.
188 Werkzeug-/Unit-Tests und die nativen Import-/Fehlerfälle bestehen.
Ein unklarer Close-Ausgang wird festgehalten und blockiert erneuten Import;
seine physische Recovery bleibt offen. Menü, Start-/Reload-Ereignis,
physische SD-Zuordnung, dauerhafte Writes und Kamera-Testfreigabe fehlen.

**Rezeptbank:** Eine [separate Bank für drei Definitionen](e120_lab/RECIPE-BANK.md)
enthält private IDs, Namen und die bisherigen begrenzten Rezeptwerte in einem
1984-Byte-Format ohne RAM-Zeiger. Firmware-Code prüft die Daten, materialisiert
die gewählte Definition und verbindet sie mit der automatischen Erfassung.
Alle drei Bildstände bleiben nach Auswahl der dritten Definition getrennt.
186 Werkzeug-/Unit-Tests sowie der native Banklauf sind bestanden. Es handelt
sich weiterhin um Testdefinitionen, keine abgestimmten Fuji-Looks. Kamera-
Dateizugriff, dauerhafte Speicherung auf der Kamera und Menüintegration fehlen.

**Capture-Anschluss:** Die [native Auswahl und automatische Erfassung](e120_lab/PRESET-SELECTION.md)
hält eine gewählte Rezeptquelle und übernimmt sie am originalen Producer-Eingang
ohne ausdrücklichen Bind-Aufruf pro Bild. A/B, normale Olympus-Moduswechsel,
Auswahl- und Capture-Fehler sowie der gewöhnliche Weg ohne Korn sind geprüft;
181 Werkzeug-/Unit-Tests sind zusätzlich bestanden. Die Auswahl wird noch über
eine Labor-API aufgerufen. Zusätzliche Menüeinträge, dauerhafte Benutzerprofile,
vollständiger Auslösevorgang, weitere Restore-Wege, physische Platzierung und
Kameratest-Freigabe fehlen weiterhin.

**Vorangegangener Verarbeitungsnachweis:** Die [bildgebundene Rezeptkopie](e120_lab/CAPTURE-RECIPE.md)
ist über den [neuen Prepare-Anschluss](e120_lab/IMAGE-JOB-BRIDGE.md) mit der
ursprünglichen Verarbeitung verbunden und im Emulator geprüft. Die
ursprüngliche Metadatenvergabe und endgültige Freigabe verwalten ihre Zuordnung
automatisch. Die vollständigen bisherigen v2-Farb-/Tonkurven-/WB-/Korn-Daten
werden zunächst über einen ausdrücklichen Bind-Aufruf am Bild erfasst und
danach am originalen Prepare-Aufruf automatisch in die Jobkopie übernommen.
Eine Leserreferenz schützt die Bildkopie auch bei Freigabe/Wiederverwendung
während dieser Übernahme. Beide Rezepte erreichen im gemeinsamen Testzustand
die drei nativen Farb-/Korn-Konfigurationsstufen mit ihren eigenen Werten.
179 Werkzeug-/Unit-Tests sind zusätzlich bestanden. Automatische Rezeptwahl
am Capture-Producer, weitere Aufnahmewege, neue Menüeinträge, dauerhafte Speicherung und
physischer Lade-/Wiederherstellungsnachweis fehlen weiterhin. Es gibt kein
installierbares Kamerapreset. Die folgenden Abschnitte dokumentieren die
einzelnen Entwicklungsetappen und deren jeweiligen Prüfungsumfang.

**Absicherung des Capture-Anschlusses:** Ein bestätigter
[Fehler bei der Prepare-Fehlerweitergabe](e120_lab/PREPARE-ERRORS.md) ist
korrigiert: Der ursprüngliche Fehlercode überlebt jetzt die Bereinigung.
15 gezielte native Grenzfälle prüfen Einzeladapter, verlinktes Bundle und
Bild-zu-Job-Caller einschließlich reproduzierter Gegenproben des alten Codes.
Die [ART-Variante](e120_lab/ART-VARIANT.md) wird außerdem über Property 362
und ihren originalen Capture-Producer übernommen; der aktualisierte
Bild-zu-Job-Verbund besteht damit erneut für beide Rezepte. Die danach ergänzte
automatische Erfassung ist oben verlinkt; Menü, Speicherung und physische
Erprobung bleiben offen.

**Wichtiger aktueller Integrationsbefund:** Der [äußere Firmware-Aufrufweg](e120_lab/CAPTURE-ORDER.md)
zeigt, dass normale Bildjobs den früheren Körnungseinstieg umgehen. Ein neuer
129-Byte-Prototyp korrigiert die Verzweigungsposition für bereits gehaltene
Presets; die WB-Erweiterung ist an den tatsächlich benutzten normalen Erwerbsweg
verlegt und dort geprüft. Eine frühere, über alle Teilaufträge gültige
Presetbindung bleibt für Körnung erforderlich. Die bisherigen Bausteintests
sind daher weiterhin kein durchgehender Kamerapreset- oder Ladebeleg.

**Aktuelle Grundlage für die Bildbindung:** Der [vollständige Job-Lebenszyklus](e120_lab/JOB-LIFECYCLE.md)
bestätigt eine echte Jobgröße von 14888 Bytes; ältere isolierte Fixtures waren
24 Bytes größer. Ein separater Kandidat reserviert und initialisiert nun
ausdrücklich 32 zusätzliche Bytes. Constructor, Prepare und Destructor behalten
ihre Originaldaten und geprüften Fehlerpfade. Für ART ist zusätzlich die bereits
bei der Konstruktion beginnende Texturvorbereitung zu berücksichtigen; kalte
Caches werden nicht als erfolgreich verarbeitet ausgegeben. Die neue
Speicherreserve enthält noch keine aktive Presetbindung.

**Eigene Presetkopie:** Die [neue Snapshot-Etappe](e120_lab/JOB-OWNED-PRESET.md)
nutzt den reservierten Tail für eine eigene 4184-Byte-Kopie. Globale Wechsel
und Wiederverwendung des alten Arbeitsblocks verändern sie nicht. Packer- und
Destruktoradapter sind nativ geprüft; neue Kopien erhalten originale Tabellen-
Generationskennungen. Capture/Drop werden noch an expliziten Testgrenzen
aufgerufen. Automatische Aufnahmebindung und die Verbindung mit der vollständigen
ART-Lebensdauer sind weiterhin offen.

**Presetwechsel im originalen Cache:** Die [neue Cache-Probe](e120_lab/PRESET-CACHE.md)
verwendet den vollständigen nativen Kontextbinder und das echte Job-Begleitobjekt.
Bei unverändertem Preset bleiben dessen Farbwerte erhalten; ein neues Preset an
derselben Speicheradresse wird über seine neuen Generationskennungen erkannt.
Die absichtliche Wiederverwendung alter Kennungen erzeugt dagegen nachweislich
alte HSL-Werte. Beide Ausgabebänke sind geprüft. Das verbindet weiterhin nur
die gewöhnlichen Farbverarbeitungsgrenzen, keinen vollständigen Aufnahmeweg.
Die [korrigierte Struktur v2](e120_lab/PRESET-LAYOUT.md) bewahrt außerdem die
99 Bytes mit nativen Zusatzparametern ab Descriptor +29 und verschiebt unsere Header
nach +128/+140. Die alte Aufteilung überschnitt sich mit einem weiteren
Verbraucher und wird deshalb abgewiesen. Die neue Körnungskonfiguration verwendet diese Struktur; der gemeinsame
automatische Aufnahmezyklus bleibt noch anzubinden.

**Körnung an der eigenen v2-Kopie:** Die [neue Integration](e120_lab/JOB-OWNED-GRAIN.md)
verwendet direkt den originalen Grainy-Film-I-Konstruktor und dessen Hilfsressourcen.
Farbe, Zwischen-/Schluss-Tonkurve und Korn-Gain werden in den drei geprüften
Konfigurationsstufen aus der privaten Kopie übernommen. Globales Umschalten
ändert laufende A-Daten nicht; nach dem ausdrücklichen Zykluswechsel kommen
B-Daten an. Der echte native Run ist durch seinen Allokationsfehler und
anschließendes Finish/Destroy geprüft. Ein erfolgreicher vollständiger
Pixelauftrag, automatische Zyklusbindung und Benutzer-Auswahl bleiben offen.

**Automatische Übernahme an einem nativen Aufrufpunkt:** Der
[neue Metadaten-Adapter](e120_lab/PRESET-CYCLE.md) übernimmt die v2-Kopie beim
Prepare-Aufruf des Parameterkonverters. Interne erneute Prepare-Aufrufe behalten
die bereits erfasste Auswahl. Zwei aufeinanderfolgende Jobs verwenden im Test
dieselben Speicheradressen; die originale Kontextbereinigung löscht zuerst die
Quelle und danach Job/Kopie. Private Rezeptauswahl, Metadatenherkunft, andere
Aufnahmewege und erfolgreiche Pixelverarbeitung bleiben noch anzubinden.

**Zusammenhängender Platzierungskandidat:** Der [neue Firmware-Bundle-Test](e120_lab/FIRMWARE-BUNDLE.md)
linkt den gesamten bisherigen Zusatzcode in 2100 Bytes ab `0x60662000` und
prüft eine Erweiterung der Abschnitt-3-Ladegrenze um 4096 Bytes. Der ursprüngliche
Konstruktor scheitert zunächst ohne geladenen Abschnitt; nach dem erklärten
Transfer der angeforderten Dateibytes laufen die Presetprüfungen an den neu
verknüpften Adressen. Physische Speicherfreiheit, Cachepflege und Bootfähigkeit
sind damit noch nicht freigegeben. Es wird keine Updatedatei ausgegeben.

**Verweise auf die Erweiterungsseite:** Die [neue Referenzprüfung](e120_lab/BUNDLE-REFERENCES.md)
trennt Instruktions- und komprimierte Bildbytes von echten Adressfeldern.
18 Muster sind so eingeordnet, ein Treffer ist der erwartete Lade-Endwert;
sieben Payload-Fälle bleiben offen. Das ist weiterhin keine Freigabe des
Speicherbereichs gegen alle indirekten Zugriffe oder spätere Schreibvorgänge.

**Ladefunktion bis zur Rückkehr:** Die [neue Ladeprüfung](e120_lab/LOADER-COMPLETION.md)
führt Callback, Leseaufteilung, Leseindikator und Diagnosehistorie nativ aus.
Original und Erweiterung verwenden dieselben ersten beiden Teilaufträge;
nur der letzte wächst von 4096 auf 8192 Bytes. Die Daten werden unabhängig
vom Rückgabewert geprüft. NAND-Transfers, RTOS-Zustellung und physische
Cache-/Boot-Eigenschaften bleiben ausdrücklich unqualifiziert.

**Auswahl und Erfassung:** Die [neue Modus-Brücke](e120_lab/MODE-CAPTURE.md)
verfolgt bestehende öffentliche Auswahlwerte bis zum erfassten nativen
Verarbeitungsschlüssel, einschließlich des Grainy-Film-I-Wegs. Spätere
Current-Änderungen verändern den alten Metadatenpuffer nicht. Die zweite
Komponente der Moduswahl wird an diesem Producer jedoch nicht übernommen;
eine private Presetkennung braucht deshalb einen eigenen qualifizierten
Übergabekanal. Neue Menüeinträge oder freie Speicher-IDs sind noch nicht angelegt.

**Lebensdauer des aufgenommenen Bildes:** Die [neue Handle-Probe](e120_lab/CAPTURE-HANDLES.md)
vergibt zwei Bildobjekte über die originale Speicherverwaltung und erfasst darin
getrennte Moduswerte. Teilweises Aufräumen erhält Metadaten und Gültigkeit;
vollständige Freigabe löscht die Gültigkeit. Bei erneuter Vergabe werden
Bildnummer, Metadatenadresse und Ressourcenkennung wiederverwendet, während
alte Nutzdaten im Speicher bleiben. Die zusätzliche Presetzuordnung muss diesen
Lebenszyklus deshalb ausdrücklich berücksichtigen. Eigene Zuordnungsdaten,
Rezeptproducer, Menüauswahl und dauerhafte Speicherung bleiben zu implementieren.
Der native Ablauf und die [175 Werkzeug-/Unit-Tests](e120_lab/evidence/checks-capture-handles.json)
sind getrennt protokolliert; beides ist weiterhin keine Kameratest-Freigabe.

**Aktuelle Zielvorgabe:** Zuerst die für Rezepte relevanten Regler einschließlich
Körnung erschließen, danach drei zusätzliche Profile. Vorhandene Olympus-Modi
sollen erhalten bleiben. Classic Chrome, Classic Negative und Acros sind
Zielrichtungen; es wurden noch keine entsprechenden Rezepte oder Menüeinträge
angelegt. Das frühere Ein-Parameter-Paket ist nur technischer Vorlauf.
Siehe [Anforderungen](e120_lab/PROFILE-REQUIREMENTS.md) und
[Reglerinventar](e120_lab/CONTROL-SURFACE.md).

**Aktueller Fokus vom 31.10.: Kameraseitige Presets.** Desktop-Lookarbeit ist
zurückgestellt. Die [neue Integrationsprobe](e120_lab/PRESET-TRANSPORT.md)
verbindet getrennte Farb-/Tonwertdaten und WB-Verschiebungen mit dem originalen
E120-Bildauftrag. Im Emulator werden drei Testblöcke, die vollständige
untersuchte Farbkonfiguration, beide Registerbänke und der Rückwechsel zu Stock
geprüft. Menüauswahl, dauerhafte Speicherung und die Verbindung mit Körnung
fehlen noch; das ist kein fertiges oder installierbares Kamerapreset.

**Fortsetzung:** Die [native Veröffentlichung und Lebensdauer](e120_lab/PRESET-PUBLICATION.md)
prüft jetzt den originalen Besitzer-Konstruktor, zwei offene Bildaufträge und
einen ausstehenden Wechsel. Alte Aufträge behalten ihren Block; erst nach der
letzten Freigabe kann der neue veröffentlicht werden. Die 64 Slot-Gegenproben
prüfen die Belegungsauswahl. Diese Arbeitsblöcke sind keine gespeicherten
Benutzerprofile. Die gemeinsame Auswahl aller Rezeptparameter bleibt offen.

**Neuer Maschinencode-Prototyp:** [WB an den übernommenen Presetblock binden](e120_lab/PRESET-BIND.md).
Eine 450-Byte-Erweiterung berechnet Hauptbild-/Thumbnail-WB aus demselben
gehaltenen Block wie Farbe und Tonkurve. Ein absichtlich mitten in der
Übernahme versuchter Wechsel bleibt bis zur Freigabe blockiert. Der Eingriff
läuft nur im Emulator und betrifft bisher einen Verarbeitungsweg. Körnung,
absolute WB-Auswahl, Menü/Speicherung und Kameraplatzierung bleiben offen.

**Körnung am Presetstand:** Die [neue Körnungsintegration](e120_lab/PRESET-GRAIN-BIND.md)
wählt im Emulator den ursprünglichen Drei-Job-Weg für nichtnull Korn-Gains,
erhält Farbe im Mischer und wählt die Preset-Tonkurve in der Schlussstufe.
Null bleibt im normalen Jobweg. Native Besitzerlinks und ein wartender
Presetwechsel sind geprüft; 240 skalare Mischerproben bestätigen die Rechnung.
Die tatsächliche äußere Aufnahme-Reihenfolge und Bild-/Masken-Lebensdauer sind
noch offen. Kein Kamera-JPEG, keine freie Korngröße und kein ladbares Paket.

**Priorisierung vom 30.10.:** Der Ausbau lohnt für Jakob-zett nur bei überzeugender
Nähe zu den Fuji-Vorbildern. Aktuell werden deshalb gezielte Farbänderungen
und kontrollierbare Körnung geprüft; zusätzliche Profilplätze allein sind
kein ausreichender Meilenstein. Neue Ergebnisse: [getrennte H/S/L-Koeffizienten
und Nebenwirkungen](e120_lab/COLOR-AXES.md), [Kornmischer unabhängig von der
Tonkurvenauswahl](e120_lab/GRAIN-TONE-INDEPENDENCE.md). Beide sind native
Konfigurationsnachweise, noch keine gerenderten oder visuell bewerteten Looks.

**Neue Desktop-Etappe:** [Originale Olympus-Pixelbausteine](e120_lab/WORKSPACE-PIXELS.md)
laufen jetzt isoliert mit E120-Farbdaten und identischem Kornasset. 204.800
skalare Farbkorrekturen und drei native Körnungs-Testbilder sind geprüft.
Das ist noch keine vollständige E120-RAW-Verarbeitung oder Fuji-Abstimmung.

**Echte Aufnahme:** Die [helle E120-RAW-Referenz](e120_lab/DAYLIGHT-ORF.md)
ist inzwischen vollständig durch OM Workspace entwickelt. Eine unveränderte
Kontrollkopie liefert identische Pixel; zwei reine Metadaten-Testkopien zeigen
reproduzierbare Farbparameterwirkung. Der gespeicherte T-Block stimmt vollständig
mit einem Block der geprüften Firmware 1.4 überein. Interner Rendererpfad,
Kameragleichheit und Fuji-Abstimmung bleiben gesondert zu belegen.

**Fuji-Zielreferenzen:** [Offizielle Farb-LUTs und echte Kornvergleiche](e120_lab/FUJI-REFERENCES.md)
sind lokal geprüft. Jakob-zett priorisiert einen sehr ähnlichen, überzeugenden Look;
identische Fuji-Pixel oder sämtliche interne Fuji-Algorithmen sind nicht nötig.
Die Referenzen ersetzen noch keine passende Olympus-Eingangsaufbereitung.

**Farbkörnung:** Ein [kombinierter E120-Laborprototyp](e120_lab/GRAIN-COLOR.md)
schaltet die feste Chromaausgabe nur in den geprüften Grainy-Film-Bildpfaden ab
und erhält die beiden Farbkanäle im Kornmischer. 56 Konfigurationen und eine
Gegenprobe mit originaler Desktop-Arithmetik bestehen. Kameraplatzierung,
vollständige Aufnahme und getrennte Profilbindung sind noch offen.

**Früherer technischer Kandidat:** Ein vorhandener Lightness-Koeffizient in Record 2 wird
von −64 auf −39 geändert. Vollständige Farbkonfiguration, Koeffizienten-/LUT-
Uploads, alle 56 Selector-Schlüssel und die native Update-Annahme sind in der
[Paketvorbereitung](e120_lab/DELIVERY.md) zusammengeführt.

**Der frühere Record-0-Kandidat 32→57 ist verworfen.** Sein Byte wurde auch
im überlangen LUT-Transfer eines benachbarten Modus gelesen. Die neue Position
vermeidet diesen Bereich. Die älteren PoC-Berichte dokumentieren die Entwicklung
und sind keine Grundlage für das Kamerapaket.

Nach ausdrücklicher Freigabe wurden E120 1.4 und PEN-F 3.1 vom offiziellen
OM-Server bezogen und vollständig gegen die erwarteten Hashes geprüft.
Keine Kamera wurde angesprochen. Die neue Build-Stufe erzeugt ausschließlich
ein lokales Review-Paket mit Kandidat, passender Stock-Hauptkomponente und Hashes.
Vor einem Kameratest bleibt der installierte Firmwarestand 1.4 zu bestätigen.

Der Build ist ein technischer Ein-Parameter-Test, noch kein Filmrezept-Editor.
Sichtbare Bildwirkung, kompletter Aufnahme-/Preview-Lebenszyklus, physische
Programmierung und unabhängige Wiederherstellung sind nicht kameraseitig geprüft.

## Einstieg

- [Aktueller Parameterumfang und offene Regler](e120_lab/CONTROL-SURFACE.md)
- [Anforderungen an drei zusätzliche Profile](e120_lab/PROFILE-REQUIREMENTS.md)
- [Native Standardregler und ART-Körnung](e120_lab/evidence/control-surface/report.json)
- [Native Job-Auswahl für ART-Körnung](e120_lab/evidence/grain-job-selection.json)
- [Originale Körnungsquelle und native Vorbereitung](e120_lab/GRAIN-SOURCE.md)
- [Prüfbericht zur Körnungsquelle](e120_lab/evidence/grain-source.json)
- [Native Fortsetzung bis zur Verarbeitungskontext-Bindung](e120_lab/evidence/grain-dispatch.json)
- [Kontextbindung und Bit-Suchinstruktions-Diagnose](e120_lab/evidence/grain-context.json)
- [Abgesicherte Instruktionskorrektur](e120_lab/INSTRUCTION-MODEL.md)
- [Native Körnungsvorbereitung bis vor Hardwareübergabe](e120_lab/evidence/grain-prepare.json)
- [Registerübergabe mit expliziter Poolvoraussetzung und Gegenproben](e120_lab/evidence/grain-upload.json)
- [Native Löschanforderung für den Pool](e120_lab/evidence/pool-startup.json)
- [Rauschfilter bis zum Konfigurationsverbraucher](e120_lab/NOISE-FILTER.md)
- [Schwarzweißfilter, Tonung und Tonkurven](e120_lab/MONO-TONE.md)
- [Weißabgleich: Quellparameter und berechnete Gains](e120_lab/WB-TRANSPORT.md)
- [75 native WB-Shift-Fälle bis zum Bildauftrag](e120_lab/evidence/wb-shift.json)
- [Prüfung einer geteilten Körnungs-Mischer-Konstante](e120_lab/GRAIN-CONSTANT.md)
- [Begrenzte Koeffizientenvariation im Emulator](e120_lab/GRAIN-ISOLATED.md)
- [18-Byte-Eingriff mit identischem Rücksprungzustand](e120_lab/GRAIN-DETOUR.md)
- [Platzierungskandidat im nativen Abschnitt-3-Ladebereich](e120_lab/GRAIN-PLACEMENT.md)
- [Native Abschnitt-3-Initialisierung mit platziertem Code](e120_lab/SECTION3-INITIALIZERS.md)
- [Grainy-Film-Varianten und unterschiedliche Schluss-Tonkurven](e120_lab/GRAIN-VARIANTS.md)
- [Korntextur-Cache, Schlüssel, Größenwahl und Referenzlebensdauer](e120_lab/GRAIN-CACHE.md)
- [Nativer Reservierungs-Callback und Fehlerpfade der Kornvorbereitung](e120_lab/GRAIN-ALLOCATION-CLIENT.md)
- [Native Quelltextur-Reservierung unter begrenzter Sperrannahme](e120_lab/GRAIN-NATIVE-RESERVATION.md)
- [Native Freigabe, Zwei-Puffer-Isolation und Wiederverwendung](e120_lab/GRAIN-RESERVATION-LIFETIME.md)
- [Native Quell-/Zielpuffer und Originaltextur bis zum Pixelauftrag](e120_lab/GRAIN-NATIVE-BUFFERS.md)
- [Native Modusauswahl und Grenzen zusätzlicher Profilspeicher](e120_lab/SETTINGS-SCHEMA.md)
- [Bank-Kopien, Record-Längen und geschützte Randbereiche](e120_lab/SETTINGS-BANKS.md)
- [Native Settings-Prüfsumme und Typprüfung](e120_lab/evidence/settings-checksum.json)
- [Save-Vorbereitung, Zähler und RAM-Wiederladen](e120_lab/SETTINGS-COMMIT.md)
- [Aktuelle Records und Lebensdauer zusammengesetzter Moduswerte](e120_lab/CURRENT-SETTINGS.md)
- [Registrierter Edit-Pfad und Abhängigkeitsgrenze](e120_lab/REGISTERED-EDIT.md)
- [Zusätzliche Record-Domäne und nächste Laufzeitabfrage](e120_lab/EDIT-DOMAINS.md)
- [Native Bitabfrage und zwei Edit-Fortsetzungen](e120_lab/RUNTIME-QUERY.md)
- [Native Reset-Initialisierung und bestätigter E120-Store-Typ](e120_lab/EDIT-RESET.md)
- [Moduswechsel bis zur Vorbereitung des Parameter-Refresh](e120_lab/EDIT-REFRESH.md)
- [Diagnoseschalter und Parameterübergabe bis zur Betriebssystemgrenze](e120_lab/EDIT-TRACE.md)
- [Rücklauf des Modus-Setters unter begrenzter Sperrannahme](e120_lab/EDIT-ROUNDTRIP.md)
- [Getrennte Parameterquellen, aktive/inaktive Edits und Wiederherstellung](e120_lab/MODE-PARAMETERS.md)
- [Modusparameter über Metadaten bis zum nativen Bildauftrag](e120_lab/SETTINGS-REQUEST.md)
- [Tonwert, NR und Mono-Parameter über unterschiedliche Consumer-Pfade](e120_lab/SETTINGS-TONE-MONO.md)
- [WB-Auswahl und gespeicherte Shifts bis zu den Request-Gains](e120_lab/SETTINGS-WB.md)
- [Native Arbeitskopien, Kontext-Isolation und Rückkopierrichtung](e120_lab/STAGED-SETTINGS.md)
- [Bedienung und Reproduktion](e120_lab/README.md)
- [Aktuelle Paketvorbereitung](e120_lab/DELIVERY.md)
- [Hinweise zum Review-Paket](e120_lab/REVIEW-PACKAGE.md)
- [Kandidaten-Qualifikation](e120_lab/evidence/release-qualification/report.json)
- [Native Paketvorprüfung](e120_lab/evidence/package-preflight/report.json)
- [448 Selector-Szenarien](e120_lab/evidence/profile-audit.json)
- [Technische Befunde, Unterschiede und Meilensteine](e120_lab/FINDINGS.md)
- [Historischer nativer PoC](e120_lab/NATIVE-POC.md)
- [Historischer Pipeline-PoC](e120_lab/PIPELINE.md)
- [63 native Szenarien mit E120-Request-Größe](e120_lab/evidence/native-picture-mode-1116/report.json)
- [Pipeline-Szenarien und Fehlerkontrollen](e120_lab/evidence/pipeline-stage/report.json)
- [Nativer Ladeauftrag für den betroffenen Abschnitt](e120_lab/evidence/loader-request.json)
- [Offizielle Eingaben und Prüfbelege](e120_lab/evidence/official-inputs.json)
- [Werkzeug](e120_lab/lab.py) und [Tests](e120_lab/test_lab.py)
- [Extrahierte E120-Quellenbelege](e120_lab/evidence/catalog/report.json)
- [Ausgeführter Lightness-PoC](e120_lab/evidence/lightness/report.json)
- [Ausgeführter Hue-PoC](e120_lab/evidence/hue/report.json)
- [Aktuelles Testprotokoll](e120_lab/evidence/checks-grain-color.json)
- [Qualifikation des Emulators](e120_lab/evidence/engine-qualification.json)
- [Testprotokoll der ersten synthetischen Etappe](e120_lab/evidence/checks.json)

## Lizenzumfang

Die neu geschriebenen Quellen und Dokumentation unter `e120_lab/` sowie diese
Einstiegsdatei stehen unter der [MIT-Lizenz](e120_lab/LICENSE). Das ist keine
Neulizenzierung des geklonten Projekts: Upstream hat **keine globale Lizenz**
für seine ursprünglichen Python-Werkzeuge und Texte. Unser Labor importiert
`tools/oly_container.py` aus dieser separat bezogenen Arbeitskopie. Vor einer
Veröffentlichung als gebündeltes Open-Source-Paket muss diese Abhängigkeit
lizenziert oder durch eine eigenständige, lizenzierte Implementierung ersetzt
werden. Andere Upstream-Komponenten behalten ihre jeweiligen Lizenzen.
Die numerischen Quellenbelege bleiben als Upstream-Evidenz gekennzeichnet.
Es wurde nichts auf GitHub veröffentlicht oder zu einem Remote gepusht.
