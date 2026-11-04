# E120: archivierte Planhistorie

Dies ist historische Dokumentation, kein aktueller Arbeitsauftrag. Maßgeblich sind EXECUTION-PLAN.md und READINESS.md.

Archiv des Plans vor der Bereinigung, SHA-256: 68dab05e548e281c8e8a51df74a6d6158cf10fd50a46c4041b13bedb02f7fbaf.

# E120 Plan bis zum ersten aussagekräftigen Kameratest

Stand: 4. November 2026. Priorität: die Zeit bis zu einem überprüfbaren
Gesamtablauf verkürzen. Vier parallele, lesende Subagentenprüfungen haben
Integration, Bildparameter, Testpaket und den kritischen Pfad untersucht.
Dieser Plan ist eine Arbeitsentscheidung, keine Freigabe eines Firmwarepakets.

## Aktueller Parallelstand am 4. November

Die Original-Slotinitialisierung, Diagnose-Reset und fünf Belichtungsaufrufe
bleiben verbunden. Der originale Journalschreiber hat den früheren Schreib-
Stopp geschlossen: Wert02 entsteht in einem nur schreibbaren Byte; die
native Semaphore54 wird erreicht, kein Erfolg geliefert.

Ein bytegenauer Klon dieses Zustands läuft zunächst bis zum Task-ID-Lesezugriff.
Der [qualifizierte per-Record-Schreiber](evidence/task-header-id.json) erzeugt
die ID aus dem ROM-Record, mit originalem Binder/Inputprefix und originaler
ADD28-/Writer-Komposition. Das ist kein vollständiger Taskstart. Nach seinem
[Anschluss](evidence/myset-task-id-lookup.json) führt der Original-Wait 268
weitere Instruktionen aus und stoppt bei `0x60031f6b`, Read32 `0x8ff00008`.
Das ist der nächste fremde CPU-Konfigurationsslot im Kernel-Gate-/Inboxpfad.
Der Originalzustand bleibt unverändert; im Klon ändern sich Stack/Gatebytes
und der neue native Task-ID-Ausgabebereich. Kein Wait-/Core-/Myset-Return.

Nächster enger UI-Vertrag ist Queue `0x92`, Command `0x1b`, Payload2,
Semaphore54 für `api_disp_Set_Disp_Color_Mode`. Nächste eng begrenzte Prüfung:
Herkunft/Bindung der fremden CPU-Konfiguration und ihres Inboxzustands. Keine
angenommene leere Inbox, kein Semaphorzähler und kein modellierter Peer darf
einen Original-Queue-/Empfänger-/Antwortnachweis ersetzen. Bei fehlendem
Startup-/Peervertrag stoppen; kein allgemeiner RTOS-Nachbau.

Eine neue bytegenaue Stock-Gegenprobe erreicht denselben numerischen Befehl
`0x60134383` wie A/B. Der zusätzliche A/B-Versuch mit nativ erfassten
Rezeptgruppen-Metadaten hat [ebenfalls keinen Konfigurationsabschluss](evidence/oem-recipe-metadata.json) erreicht.
Die unbekannte Instruktion darf deshalb weiterhin nicht durch einen
erfundenen numerischen Wert ersetzt werden. Diese zwei gezielten Kontrollen
schließen den Ansatz, nur die acht Rezeptgruppenfelder zu vervollständigen,
als Lösung dieser konkreten Grenze ab; andere Aufnahmefelder bleiben offen.

Der Original-Getter erklärt einen weiteren Platzierungstreffer: 18 bleiben
offen, physischer Speicherbesitz bleibt unbewiesen. Die bestehende Provenienz
enthält historische `e1209999.bin`-Modifikationen für exakt unsere Stock1.4.
Die originale Main-DATA-Startanforderung verbindet jetzt das Laufzeitarray
`0x615f949c` mit E120/G120/H120/W120. Die frühere Komponenten101-Hypothese ist
für diese Zuordnung verworfen. Repräsentierte Stock-Bytes ersetzen dabei den
Speicherdienst; physischer Einstieg und Recovery bleiben unbewiesen.

Die nachfolgenden Absätze dokumentieren zeitlich ältere Zwischenstände.
Maßgeblich sind die neueren Reports und [READINESS.md](READINESS.md).
Der [Format9-Review](../generated/E120-OEM-Review-fb6b2320ee2e-native-task-final/README.md)
bindet diese neuen Verträge und die historischen Grenzen. Alle 45 Dateien
und 114 Quellbindungen sind unabhängig zurückgelesen;
acht Review-Regressionstests bestehen. Elf Freigabeanforderungen bleiben
offen; kein Kamerapaket ist freigegeben. Diese Zielrunde ist Fortschritt durch
native Gegenproben und neue UI-Grenzen, kein Warte- oder Abschlussstatus.

## Verbindlicher nächster Schritt nach dem Upstream-Vergleich

**Neuester Abschluss: vollständiger Command22-Konverter.** Die vermisste
`OUTER+4`-Belegung wurde bei `0x604ed4e2..0x604ed528` gefunden und nativ geprüft.
Sie zeigt auf einen 8-Byte-Kontroll-/Statusdatensatz für einen echten Aufnahme-
Handle, nicht auf einen Request-Puffer. Beide A/B-Konverter und Prepare kehren
nun mit0 zurück. Rezept-WB-Gains und Quellshift-Wiederherstellung bestehen.
Der frühere Planpunkt zum Kontextzeiger ist damit für diesen Eingang erreicht.

Die anschließende Konfiguration auf denselben Jobs stoppt für A und B bei
`0x60134383`. AM33-2-Disassembly nennt FADD, die tatsächliche E120-Semantik und
das numerische ABI sind jedoch nicht bewiesen. Nächster begrenzter Vertrag ist
dieses Backend; keine geratenen IEEE-Werte, kein NOP und kein bloßer Wechsel
des Architekturnamens. Bisherige Einzel-Verbraucherprüfungen bleiben Teilnachweise.

Die UI-Fortsetzung hat den bekannten Snapshot-Clear-Effekt und die originalen
Defaults für den bereits unregistrierten Objektfall angeschlossen. Registrierung
bleibt unverändert0. Die nächste reale Grenze liegt bei `0x605a2079`, Read
`0x618a8028`; Current raw2, ACTIVE raw0, Semaphore26 gehalten. Kein Core-Return.
Die begrenzte Delivery-Recherche fand in den benannten Primärquellen weiterhin
keinen E120-Custom-Transportnachweis. Der [Readiness-Abgleich](READINESS.md) enthält
die aktuellen Grenzen; die Absätze darunter dokumentieren ältere Zwischenstände.

**Aktueller Parallelabschluss.** Der [Readiness-Abgleich](READINESS.md) bindet
die vier Arbeitsstränge an ihre tatsächlichen Grenzen. Der originale
Processing-Tabellenerzeuger berechnet 368 Bytes aus 69 Records; Q8-Oracle,
Quellkonstanz, vier Selektoren und Randmarken bestehen. Kandidat und bytegenaue
Stock-Firmware erreichen jetzt Prepare, stoppen danach jedoch beide im
gleichen Callback über den fehlenden Zeiger `OUTER+4`. Die bisherige Diagnose-
und Tabellenlücke ist damit eingegrenzt, der vorgelagerte Context-Builder fehlt.

Der verbundene UI-Core-Lauf übernimmt das originale Senderpaket, erhält
Stack/Register und hält die tatsächliche Exposure-Semaphore26 am nächsten
fehlenden Snapshot-Lesezugriff `0x618a9e4a`. Current enthält raw2, ACTIVE raw0;
der Core ist nicht zurückgekehrt. Der vorhandene Startup-Snapshot-Vertrag
ist der nächste gezielte Anschluss, kein Anlass für neue RTOS-Erfolgsmodelle.

Die erneute Platzierungsprüfung konnte keine der sieben übrigen Main-Deutungen
beweisen. Alle bleiben offen; die Gesamtzahl bleibt19. Der [Kamera-Testplan](E120-CAMERA-TEST-PLAN.md)
ist überprüft, garantiert jedoch weder einen lokalen E120-Kandidatentransport
noch physische Recovery. Hersteller-Stockupdate und modifizierte Dateizustellung
sind getrennte, noch zu belegende Verträge. Je nächster Hypothese höchstens
zwei gezielte Probes; keine geratenen Context-Pointer oder Kalibrierwerte.


**Aktuelle Arbeitsentscheidung nach der Timing-Prüfung.** Die [direkte Konfigurations-Neuberechnung](OEM-START.md) besteht die erste Rezeptanwendung, Wiederholung und Rückkehr zum ursprünglichen Grainy-Film-Zustand im selben Cache. Die vorherige Bereitschaft erst nach einer nativen Kennungsvergabe konnte für die erste Aufnahme zu spät kommen. Der aktuelle Kandidat benötigt diese Vergabe nicht. Der vollständige Refresh der unterstützten Grainy-Film-Anfragen betrifft auch die nativen Modi I/II. Deren Leistung und weitere Quellparameter bleiben Teil der Qualifikation.

Der aktuelle Main-Hash ist `fb6b2320ee2efe2c85ae71d5b6d6a410a5247602b7e737abdbca3475dceebede`. Native Paketprüfung und unabhängiger Review-Neuaufbau gehören zu diesem Hash. Nächste offene Arbeit bleibt der vollständige Capture-/Parameterkonverterpfad sowie die Bewertung des Myset-Abrufs. Der aktuelle Kamerastand 1.2, die Wahl der Spender-Modi, 19 ungeklärte lokale Speicherreferenzen und Recovery bleiben Freigabepunkte. Die historischen Entscheidungslisten darunter werden durch diesen Absatz ergänzt.


**Kamerastand inzwischen bestätigt.** Jakob-zett hat im Menü Firmware 1.2 abgelesen. Der untersuchte E120-Stand bleibt 1.4. Ein offizielles Update wurde als Möglichkeit angeboten, seine Durchführung steht aus. Die gehashten 1.4-Adressen passen erst nach bestätigtem Übergang oder nach einem eigenen 1.2-Port zur Kamera. Der vorhandene Mac verwendet macOS 27.0.1. Die aktuelle Herstellerliste für OM Workspace nennt macOS 13–15 und 26. Der Update-Rechner und der offizielle Ablauf werden vor einer Geräteaktion geklärt. [Erfasste Angaben](evidence/camera-test-context.json)

**Begrenzte Konverterproben abgeschlossen.** Der [vollständige Einstieg](OEM-CONVERTER-FRONT.md)
liefert jetzt eine reproduzierbare Grenze: native Header-Erzeugung und Job-
Konstruktion kehren zurück, der Konverter stoppt bei `0x6013424a` vor Prepare.
Der unbekannte Befehl wird nicht ersetzt. Die Metadaten sind teilweise noch
vergiftet; der arithmetische Zweig kann deshalb ein Fixture-Artefakt sein.
Die Heap-Service-Hypothese wurde durch zusätzliche Haltepunkte ausgeschlossen.
Die einmalige Gegenprobe mit dem originalen Reset von Metadaten +18598 umgeht
den unbekannten Befehl, erzeugt WB-Basiswerte und Matrix und stoppt danach an
einem fehlenden Scratch-Schreibbereich bei `0x61892ed8`. Prepare bleibt unerreicht.
Die nächste begrenzte Arbeit ist inzwischen durchgeführt: sechs originale
Adress-/Löschfälle bestehen. Die Fortsetzung mit genau der ausgewählten
102-Byte-Zeile erreicht den Task-ID-Getter aus `0x60509b6c`, weiterhin vor Prepare.
Ein erster Driver-Abbruch wurde durch eine reine Grenzerfassung ersetzt; die
Wiederholung liefert keinen unbekannten Dienstwert. Nächster gezielter Ansatz
ist die Einordnung dieses Aufrufers, höchstens zwei konkrete Probes ohne
allgemeinen RTOS-Nachbau. Die letzte Zielrunde ist damit Fortschritt: neue
native Eingrenzung und ein lokal erklärter Speicher-Rohworttreffer.
Die Task-Eingrenzung ist inzwischen durchgeführt: drei native API-Fälle
einschließlich zweier Kontext-Ablehnungen bestehen. Im Konverter werden sechs
Task-Abfragen nativ ausgeführt. Er erreicht danach die Diagnose `0x08010004`
aus `0x6050af83` für Kennung0. Bytegenaue Stock-Firmware mit originaler Jobgröße
erreicht dieselbe Grenze. Das ist Fortschritt, keine vollständige Äquivalenz.
Der Python-Name `ASSERT` war für den Logger zu eng: ein belegter Ausgabe-
Schalter erlaubt einen frühen nativen Return. Nächste begrenzte Arbeit sind
dieser Schalter/Return-Vertrag und höchstens eine Fortsetzung unter Beobachtung
der Diagnosecodes. Der berechnete Kennungsfehler darf nicht ersetzt werden.
Diese Probe ist inzwischen durchgeführt: drei native Rückkehrfälle und die
Formatter-Gegenprobe bestehen. Der erste Konverterlauf hielt wegen eines
überschriebenen Beobachters noch am alten Punkt; nach Driverkorrektur kehrt
der bekannte Logger nativ zurück und erhält die ursprünglichen Register mit
Status4. Der nächste Stopp ist ein 16-Bit-Lesezugriff auf `0xa1c18188` bei
`0x604f7ad2`, weiterhin vor Prepare. Der unterdrückte Diagnosezustand ist eine
deklarierte Laufzeitvariante, kein Kamera-Startdefault. Nächste begrenzte Arbeit:
Herkunft, Initialisierung und Bedeutung dieses Wertes belegen, danach höchstens
eine entsprechende Fortsetzung. Keine geratenen Kalibrier-/Bereitschaftswerte.
Weitere allgemeine RTOS-Rekonstruktion entfällt.
Die korrigierten Ausschnittnachweise und der unabhängige Review-Neuaufbau bleiben
gültig; ein vollständiger Aufnahmeerfolg wird daraus nicht abgeleitet.

**Myset-Parallelprüfung.** Die bereits vorhandene Belichtungsprobe hat ihren
Sperr-/Einstiegsvertrag qualifiziert, erreicht aber keinen vollständigen Abruf.
Ein weiterer enger Ansatz ist der originale Nachrichtenvertrag: Sender
`0x6023d243` (40-Byte-Paket, Queue 101, Byte36) → Handler `0x605aeeb3` für Typ
`0x400` → Feld `0x618aa1a4`. Erst der belegte Senderinhalt könnte die derzeit
fehlende Eingabe rechtfertigen. Kein Host-Nullwert und kein fingierter Queue-
Erfolg darf diesen Vertrag ersetzen. Der [lokale Nachrichtenvertrag](MYSET-MESSAGE-CONTRACT.md)
ist jetzt für sechs Fälle nativ geprüft: Paketbyte36/37, 40-Byte-Heap mit Rändern,
16-Byte-Envelope mit Typ0x400 und Handlerprefix bis zum tatsächlichen Feld-Write.
Queue-Zustellung, vollständiger Handler und Getter bleiben unqualifiziert.
Nächste Probe: dieses originale Paket an den vorhandenen Belichtungszustand
anschließen, ohne Queue-/Core-Erfolg zu erfinden.
Dieser lokale Anschluss besteht jetzt für zwei originale Senderpakete: der
Prefix ändert zuvor markierte Felder, der Getter `0x605b49af` kehrt mit originalem
ABI auf initialisierten Labor-Records zurück. Eine Live-Belichtungssperre26
wurde in dieser Probe nicht betreten; der vorhandene `RecMemLock` ist keine
solche Sperre. Queue-Zustellung und kompletter Myset-Core bleiben offen. Der
nächste Integrationsschritt muss im pausierten echten Core-/Exposurelauf erfolgen
und dessen vorhandene Sperre und Aufrufregister erhalten.

## Historische Zwischenstände

Die folgenden Absätze dokumentieren frühere Entscheidungen. Den aktuellen
Arbeitsstand und die offenen Voraussetzungen legen die Absätze darüber und
[OEM-START.md](OEM-START.md) fest.

**Aktueller Abschluss des Ladeversuchs.** Die [Startprüfung](OEM-START.md) enthält jetzt den nachgelagerten Kennungsentwurf. Seine elf Original-Konstruktoren erreichen das Ready-Bit ohne Bildverarbeitungssperren. Die Rezepte bleiben bis zur regulären Kennungsvergabe inaktiv. Der native Vergleich der ursprünglichen Producer-Register, der inaktive Modus und die aktivierten A/B-Verbraucher bestehen. Das vollständige Drei-Komponenten-Paket lässt sich im Speicher exakt auf das Original zurückführen. Ein unabhängig neu gebautes Review bindet Quellcode, vollständige Änderungsliste und Paketidentität.

Der exakte Drei-Komponenten-Kandidat ist inzwischen durch die originale E120-Updateprüfung im Validierungsmodus akzeptiert. Eine veraltete Main-Prüfsumme wird abgewiesen. Beide Läufe fordern null Speicher-Schreibvorgänge an. Der unabhängige Review-Neuaufbau bestätigt Main-, Code- und vollständigen Paket-Hash. Die fotografischen Testwerte und die Hardware-Freigabepunkte stehen im Review.

**Nächste begrenzte Entscheidungsproben.** Zuerst den ursprünglichen SourceOwner-/Parametererzeuger (`0x6047fd3d`, zweiter Erzeuger `0x60480047`) in seine echten Aufrufer einordnen und die Aktivierung vor dem ersten Rezept klären. Danach den vollständigen Myset-Abschluss und den vorderen Metadatenkonverter mit jeweils höchstens zwei gezielten Probes behandeln. Neue unbestätigte RTOS-Erfolge sind keine Fortsetzung dieses Plans. Die 20 verbleibenden lokalen Speicherreferenzen, physische Kohärenz und Recovery bleiben Anforderungen der Hardware-Freigabe.

Die vorläufigen Spender-Modi wirken auch außerhalb der Mysets. Ihre endgültige Wahl sowie die Verwendung derselben Modi in Myset 4 sind vor einem Kameratest zu klären. Kameraversion und aktuelle Recovery-Erreichbarkeit werden weiterhin als unbekannt geführt.

**Aktuelle Arbeitsvariante:** [vorhandene Picture Modes als Rezeptplätze](OEM-MODE-RECIPES.md),
separat auf `experiment/e120-oem-mode-reuse`. Die Original-Speicherfunktion
übernimmt zwei gültige Picture-Mode-Werte; native Bank-/Filter-/Kopier-/
Commit-Primitiven stellen sie für die Bildverarbeitung wieder her. Die neue
Auswahl braucht weder Zelle 931/Part 1 noch private Aufnahmetabelle oder
Commit-Publisher. Beide Looks erreichen ihre vier Verbraucher im
Konverterabschnitt `0x604f2d2a..0x604f2dbc`. Die frühere WB-Clear-Aussage war
ein Testbasisfehler: Der echte Parameterzeiger liegt bei Job +36. Die
Nullsetzung trifft Job +5740; der WB-Quellshift bei Job +5704 bleibt erhalten.
Die korrigierten Verbraucher- und Speicherwegproben bestehen erneut.

Die Wahl betrifft die Spender-Modi auch außerhalb von Myset. Eine endgültige
Modusbelegung und unveränderte Wirkung von Myset 4 bei gleicher Moduswahl
werden nicht behauptet. Der geschützte Marker-Ansatz bleibt separat erhalten.
Der volle normale Core wurde bis `0x605b3285` beobachtet: Bank schon geladen,
Current noch unverändert; kein erfundener Erfolg. Persistenzmedium, voller
UI-Abruf und der vordere Parameterkonverter bleiben offen.

**Jetzt zuerst:** OEM-Adapter, Verbraucher, Allokation und feste Definitionen
gemeinsam für Abschnitt 3 linken; Loadergrenze, Konstruktor-ABI, Taggenerator-
Voraussetzungen und Reload testen. Der frische Drei-Komponenten-Scan des
vorgeschlagenen Bereichs liefert 55 Rohworttreffer, davon 23 ohne vorhandene
lokale Erklärung. Statische Kapazität ist keine physische Freigabe. Dieser
Absatz aktualisiert die historischen Entscheidungslisten unten.

Der [Architekturvergleich](UPSTREAM-REUSE-REVIEW.md) enthält jetzt zwei konkrete
native Ergebnisse: direkte PEN-F-Zellübernahme kollidiert mit E120-Filtern;
ein anderer markierter Verweis übersteht hingegen originale Gather-/Save-/
Reload-Aufrufe. Seine semantische Speicherzulässigkeit und Bildübernahme sind
noch nicht bewiesen. Der Upstream-Hauptzweig wurde live abgeglichen und ist
weiterhin der bekannte Ausgangscommit.

Die [kleine Commit-Veröffentlichung](NATIVE-MARKER-COMMIT.md) ist jetzt nativ
gegen Stock geprüft: 80 Codebytes, gleiche Originaldaten/Rückgabe, Veröffentlichung
auch bei null geänderten Original-IDs. Das qualifiziert die Routine und ihren
Adapter, nicht den gesamten Myset-Aufrufer oder den Speicherbesitz.
Die [bildgebundene Erfassung](NATIVE-MARKER-CAPTURE.md) besteht inzwischen im
verbundenen Laborlauf: native Commit-Ausführung, Aufnahme A/B, Freigabe,
Wiederverwendung und Kopie in den originalen Job. Die originalen Metadaten-
und Job-/Companion-Ergebnisse stimmen mit Stock überein. Vollständiger
Aufnahmetrigger und Parameterkonverter bleiben ausdrücklich Ausschnittgrenzen.
Auch die [gemeinsame Verbraucherprobe](NATIVE-MARKER-RECIPES.md) besteht jetzt:
zwei feste Definitionen, frühzeitige Korn-Auswahl vor dem Konstruktor, HSL,
Ton, WB und Korn in denselben nativen Aufträgen; A/A/B/A und unmittelbare
Schlussstufenwechsel in derselben Bank. Der neutrale normale Modus ist gegen
entfernte Consumer-Hooks bytegleich. Die Stufen bleiben Diagnosekompositionen,
kein erfolgreich durchlaufender ISP-/JPEG-Auftrag.

**Nächste begrenzte Entscheidungen:** (a) Quelle der Auswahl und dauerhaftes
Myset-Speichern festlegen: Kandidatenzelle qualifizieren oder den vom Nutzer
angebotenen Ersatz eines vorhandenen Modus als belegte Abkürzung prüfen;
(b) den ausgelassenen Parameterkonverter hinsichtlich Überschreiben der frühen
Kornauswahl/Jobparameter eingrenzen; (c) Start und physische Platzierung für
die jetzt konkret bekannten Modulgrößen prüfen. Je Hypothese weiter höchstens
zwei gezielte Probes. Die offenen Besitz-/Reset-/Reload-Nachweise bleiben
Voraussetzung für jeden späteren Kamerakandidaten.

**Bedienentscheidung nach Nutzerhinweis:** Selten verwendete Wahlrad-/Modusplätze
dürfen als mögliche Vereinfachung untersucht werden. Bevorzugt wird zunächst
die vorhandene Myset-Zuordnung über „Mode Dial Function“, z. B. ART → Test-Myset.
Das [offizielle E-M10-II-Handbuch](https://learnandsupport.getolympus.com/sites/default/files/media/files/2018/04/E-M10_Markk_II_En.PDF)
beschreibt die Zuordnung auf S. 84/100. Sie erfordert für die Auswahl keinen
neuen Menüeintrag. Die native Ausführung dieser Wahlradroute ist im Labor noch
nicht geprüft. Daraus folgt keine freie Datenzelle und keine neue HSL-/Ton-/WB-/
Korn-Fähigkeit; daher kein erneuter Architekturwechsel allein wegen der Bedienung.
Die Einschränkung beim Speichern bereits zugewiesener Myset-Bedienelemente
(Handbuch S. 151) gehört zur späteren Save-/Recall-Prüfung. Physische
Wahlrad-Beschriftungen bleiben gleich. Kein OEM-Bildmodus wird jetzt ersetzt;
eine gezielte Ersetzung bleibt eine untersuchbare Alternative, wenn sie einen
konkreten technischen Engpass tatsächlich beseitigt.

1. **Marker-Besitz und Lebenszyklus klären.** Für den Kandidaten 931/Part 1
   verbleibende semantische/dynamische Leser, Default-/Reset-/Importpfade und
   dauerhaftes Reload prüfen. Filter-Abwesenheit nicht als freien Speicher
   deklarieren; 939 ist die nachgewiesene WB-Kollision, nicht 931.
2. **Einen kleinen Bildverweis qualifizieren.** Nativen Commit und Aufnahme-
   Besitzer/Snapshot nutzen; alte Aufnahme, neue Aufnahme und wiederverwendeter
   Besitzer müssen unterscheidbar bleiben. PEN-F-Offsets nicht übernehmen.
3. **Danach vier Parametergruppen über den kleinsten belegten Pfad verbinden.**
   HSL, Tonkurve, WB und Körnung bleiben Bestandteil des Ziels. Feste Definitionen
   sind eine erste Testvariante, kein Ersatz für die späteren Konfigurationsziele.
4. **Großen Runtime-Prototyp als Vergleich erhalten.** Kein weiterer Ausbau
   seiner Bank-/UI-/Return-Verwaltung ohne konkreten Nachweis, dass die native
   Kette die benötigte Aufgabe nicht übernehmen kann. Das Ziel bleibt aktiv.

Die Aktion-0-Korrektur ist abgeschlossen und begrenzt geprüft. Vollständiger
Originalerfolg, physische Platzierung, Inter-CPU-Verhalten, Kameraversion und
Recovery bleiben offen. Keine Kamera wird angesprochen oder geflasht.
Ältere Abschnitte dokumentieren die Entwicklung; diese Liste bestimmt die
nächste Arbeit.

## Ziel und erster Durchstich

Das Produktziel bleibt: eigene kameraseitige Rezepte mit umfassender
Feinabstimmung und überzeugender Nähe zu Classic Chrome, Classic Negative und
Acros. Bestehende Olympus-Modi und Myset-Daten bleiben erhalten. Neue
Menünamen sind für die gewünschte Myset-Bedienung nicht erforderlich.

Der erste Durchstich ist ein einziges Testrezept: Myset auswählen, ein Bild
mit eigener Farbsteuerung, Tonkurve, Weißabgleich und Körnung aufnehmen und
den vorherigen Zustand wiederherstellen. Körnung bleibt Bestandteil dieses
Meilensteins. Teiltests ohne Korn dienen nur der Fehlerisolierung.
Ein technisch funktionierendes Testrezept ist noch kein abgestimmter Fuji-Look.

## Historischer Ausgangspunkt zu Planbeginn

- Branch `experiment/e120-offline-hsl`, letzter Commit `8979e1a`; zusätzliche
  uncommittete Zustandsproben sind vorhanden und müssen separat eingeordnet werden.
- Native Bausteine für Rezeptbank, Auswahl, Bildkopien, Farb-/Ton-/WB-/Korn-
  Konfiguration und Freigabe existieren. Automatischer Start und Myset-Hooks fehlen.
- Das aktuelle Modul enthält 7644 Codebytes; vor der Registry bleiben nur
  36 Bytes. Eine zusätzliche eingebettete Bank benötigt eine neue Größenplanung.
- Die Platzierungsprüfung enthält 47 Rohmuster, davon 33 begrenzt eingeordnet
  und 14 offen. Offene Muster sind keine 14 bestätigten Speicherfehler.
- Der jüngste Myset-Vorstufenlauf stoppt bei `0x605a2079` mit einem Lesezugriff
  auf `0x618a8028`; `full_prestage_returned` ist weiterhin falsch.
- Der gespeicherte Prüflauf `checks-kernel-exclusion.json` gilt für seinen
  dokumentierten Quellstand. Er ersetzt keine Prüfung der aktuellen Änderungen.
- Originalfirmware im Labor: E120 1.4. Kameraversion und unabhängige
  Wiederherstellung bleiben unbekannt. Kein Bild aus modifizierter Kamera vorhanden.

Belege: [Gesamtmodul](COMPLETE-BUNDLE.md), [Myset-Ereignisfolge](MYSET-UI-ROUTE.md),
[Reglerinventar](CONTROL-SURFACE.md), [Validierungsgrenzen](../docs/safety/VALIDATION.md).

## Parallele Arbeitsaufteilung

| Spur | Verantwortungsbereich | Konkretes Ergebnis |
| --- | --- | --- |
| A Integration | Myset-Vorwechsel, Abschluss, Rückkehr, Startkontext | Kleinstmöglicher begründeter Hook-Vertrag und verbundener Test |
| B Bildparameter | Ein gemeinsamer Bildstand für Farbe, Ton, WB und Korn | Abnahmefälle und Liste der tatsächlich eingebundenen bzw. fehlenden Regler |
| C Laden und Speicher | Platzierung, Größenvarianten, Boot-/Reload-Verträge, Paket und Recovery | Entscheidung, ob ein Kandidat verantwortbar vorbereitet werden kann |
| D Gegenprüfung | Behauptungen, Testlücken, Fehlerfälle, kürzere Alternativen | Unabhängiger Befund zu jedem Integrationsmeilenstein |
| Hauptagent | Architekturentscheidungen, zusammenhängende Änderungen, Integration | Ein gemeinsamer Stand mit reproduzierbaren Ergebnissen |

Subagenten bekommen begrenzte Aufträge mit Eingaben, höchstens zwei entscheidenden
Experimenten pro Hypothese und einem konkreten Ergebnis. Sie ändern unterschiedliche
Dateien; gemeinsame Assembler-/Linker-/Runtime-Änderungen integriert der Hauptagent.
Native Emulatorläufe zunächst einzeln ausführen: parallele Analyse ist sinnvoll,
Speicherüberlastung durch mehrere schwere Läufe wäre ein Zeitverlust.

## Etappen und Abnahme

### 0 Ausgangspunkt sichern und Architektur entscheiden

Aktuelle Änderungen und ihre Evidenzhashes prüfen; einen reproduzierbaren
Ausgangsstand sichern. Historische Prüfreports nicht als aktuellen Erfolg ausgeben.
Eine kompakte Statusübersicht führt nur offene Entscheidungen und deren Belege.

A untersucht, ob sich eine begrenzte native Erfolgs-/Fehlergrenze für Myset
beweisen lässt. Alternative: eine Auswahl am fertig gebildeten Aufnahmeauftrag,
aber nur falls Rezeptidentität und Rückkehr dort eindeutig nachgewiesen werden.
Property 41, UI-Nullstatus und Shortcut-Flag allein sind keine Erfolgssignale.

C vergleicht die bestehende Dateiimportkette mit einer fest eingebetteten
Rezeptbank. Die eingebettete Variante ist bevorzugt, falls sie nachweislich
weniger Integrationsarbeit verursacht. Format, Codegröße und Platzierung müssen
gemeinsam geprüft werden; die 1984-Byte-Bank passt nicht in den 36-Byte-Rest.
Das bestehende Bankformat möglichst beibehalten, statt voreilig ein neues zu bauen.

Abnahme: schriftliche Entscheidung zu Hook, Startkontext, Bankquelle und
Speicherbedarf, jeweils mit Beleg oder einer konkret begrenzten offenen Hypothese.

### 1 Einen vollständigen nativen Steuerungsablauf verbinden

Start mit gültigem E120-Auftrag, Basisaufbau, Bankbereitstellung, Myset-Auswahl,
Bild-Schnappschuss und Rückkehr automatisch im verbundenen Test ausführen.
Die Rezeptaktivierung darf nicht auf einer nur scheinbar erfolgreichen
UI-Antwort beruhen. Die ursprüngliche frühe Einstellungsänderung mitbehandeln.

Abnahme: normaler Wechsel, wiederholter Aufruf, Rückkehr zum bisherigen privaten
Rezept oder Olympus-Zustand, verweigerter Wechsel und Fehler nach Teiländerung.
Alte Bilder behalten ihre Parameter. Fehler dürfen keinen halben neuen Look
als erfolgreich aktiv melden; nachgewiesene Wiederherstellung oder ein ausdrücklich
gesperrter Fehlerzustand ist erforderlich. Kein erfundener Erfolg externer Aufrufe.

Auch diese Etappe erhält einen harten Entscheidungsprüfpunkt: nach höchstens
zwei gezielten verbundenen Probes bewerten, ob der Hook-Vertrag tatsächlich
näher an seiner Abnahme ist. Falls lediglich neue Initialisierungsabhängigkeiten
auftauchen, die Route wechseln oder ihre derzeit fehlende Testbarkeit benennen;
keine automatische Fortsetzung der Zustandsnachbauten.

### 2 Farbe und Körnung im selben Bildpfad absichern

B bereitet diese Fälle parallel vor; der Hauptagent verbindet sie mit Etappe 1.
Nichtneutrale HSL-, Tonkurven-, WB- und Kornwerte müssen bis zu den jeweiligen
nativen Verbrauchern desselben Bildauftrags gelangen. Korn an/aus, Farbkanäle,
mehrstufige Verarbeitung, Pufferbesitz und Freigaben gemeinsam prüfen.

Zusätzliche Regler werden ausdrücklich klassifiziert: bereits profilgebunden,
nur als Olympus-Einstellung nutzbar, lediglich lokalisiert oder noch unbekannt.
Absolute WB-Auswahl, Schärfung, Rauschfilter, Mono-Filter/-Tonung, Korngröße und
weitere gewünschte Feinregler verschwinden nicht stillschweigend aus dem Ziel.

Abnahme: ein verbundener Ablauf mit einer nichtneutralen Definition und einer
Kontrollvariante, korrekte Bildisolation sowie benannte Hardwaregrenzen.
Dies belegt Parameterbesitz und das Erreichen der Verbraucher unter den
getesteten Annahmen; reale Ausführungsreihenfolge, Hardware-Pufferlebensdauer
und sichtbares Korn bleiben bis zu entsprechenden Beobachtungen offen.
Ein vollständiger ISP-/JPEG-Emulator ist keine Voraussetzung. Konfigurations-
transport wird weiterhin nicht als sichtbare Pixelwirkung bezeichnet.

### 3 Einen überprüfbaren Testkandidaten herstellen

C arbeitet ab Beginn parallel. Hook-/Bankentscheidung und endgültige Codegröße
müssen vor der finalen Qualifikation feststehen. Offene Speicherreferenzen
begründet klassifizieren, Ladegrenzen, Alignment, Cache-/DMA-Annahmen und
Lebensdauer prüfen. Inter-CPU-Zugriffe entweder ausschließen oder absichern;
CPU0-Labortests allein beweisen das nicht.

Abnahme: exakt gehashter Kandidat, vollständiger Stock-Diff, reproduzierbarer
Build, originale Eingriffsbytes, modellgeprüfte Lade-/Startfolge und ein
konkretes Test-/Rückkehrverfahren. Bekannte Blocker bleiben Blocker; Unsicherheit
wird nicht durch einen grünen Paketprüfsummencheck aufgelöst.

Der frühere Ein-Koeffizienten-Kandidat ist kein Ersatz für dieses Presetsystem.
Ein zusätzliches Flash-Experiment damit wäre nur bei einer konkreten,
entscheidungsrelevanten Fragestellung zu rechtfertigen.

### 4 Separat freigegebener Kameratest und Look-Abstimmung

Vor der Freigabe die tatsächliche Kameraversion feststellen und die Grenzen
des Rückkehrwegs klären. Eine vorhandene Stock-Datei garantiert keine Rettung
nach einem defekten Start. Bei unzureichender Wiederherstellung bleibt eine
Risikoentscheidung offen; mehr Emulatorläufe ersetzen diese Entscheidung nicht.

Erst nach ausdrücklicher Freigabe: eng begrenzte Aufnahmefolge mit kontrollierter
Belichtung und WB, Stock-Vergleich, Myset-Auswahl/Rückkehr und Korn an/aus.
Das erste echte JPEG entscheidet über Pixelwirkung. Danach einen Chrome-
inspirierten Look anhand heller/dunkler Bildbereiche, Hauttönen und Farben
abstimmen; anschließend weitere Regler und die anderen beiden Looks ausbauen.
Desktop-Referenzen dürfen unterstützen, sind aber kein eigener Hauptarbeitsstrang.

## Regeln gegen weitere Endlosschleifen

- Die erste Integrationsentscheidung erhält zwei Arbeitsblöcke von jeweils
  höchstens 90 Minuten aktiver Analyse-/Implementierungsarbeit. Das ist ein
  Prüfpunkt, keine Fertigstellungsprognose. Danach Fortschritt und Weg neu bewerten.
- Jeder neue Zustandsnachbau muss eine konkret benannte Hook-/Lebensdauerfrage
  beantworten. Nur die nächste unbekannte Adresse zu erreichen genügt nicht.
- Nach zwei entscheidungslosen Experimenten dieselbe Hypothese nicht weiter
  verfolgen: Alternative bewerten oder präzise benennen, welche Beobachtung fehlt.
- Keine vollständige Betriebssystem- oder ISP-Emulation als Selbstzweck.
  Erfolgspfad, relevante Fehler, Aufrufkontext und Bildbesitz dürfen dennoch
  nicht durch fiktive Nullzustände oder Erfolgsrückgaben ersetzt werden.
- Keine drei Looks abstimmen, bevor der erste tatsächlich kameraseitig anwendbar
  ist. Keine neuen Menüs oder SD-Persistenz als Vorbedingung des ersten Tests.
- Tests nach relevanten Änderungen ausführen; unveränderte Großprüfungen nicht
  für bloße Dokumentationsänderungen wiederholen.
- Fortschritt als erfüllte Abnahmekriterien melden, nicht als Zahl neuer Probes,
  ausgeführter Instruktionen oder unbegründeten Prozentwert.

## Nächste konkrete Arbeit

Zuerst Etappe 0 parallel bearbeiten. Danach wird genau eine Integrationsroute
umgesetzt. Falls keine Route den ersten verbundenen Ablauf ohne unhaltbare
Annahmen ermöglicht, folgt eine klare Machbarkeitsentscheidung statt weiterer
kleinteiliger Fortschrittsmeldungen. Ein verlässlicher Fertigstellungstermin
lässt sich vor dieser Entscheidung nicht angeben.

## Umsetzungsstand nach der ersten parallelen Runde

- Der [feste Selektor-Seed](BASELINE-SEED.md) erzeugt die neutrale Grundlage
  ohne echten Kamera-Aufnahmeauftrag. Vier Format-/Farbraumfälle und ein
  gebundenes Kornbild bestehen auch mit der korrigierten Engine.
- Der [erweiterte Link-Kandidat](evidence/expanded-bundle.json) enthält die
  Rezeptbank im Ladeabschnitt. Die originale Lade-/Konstruktorfolge, der neue
  Registry-Ort und das Ready-Bit sind begrenzt nativ geprüft. Damit ist diese
  Variante technisch weiter als eine reine Größenrechnung; automatischer
  Bankstart und physische Platzierung bleiben offen.
- Die [Rückkehrprüfung](MYSET-HOOK-CONTRACT.md) verwirft eine Aktivierung allein
  anhand des Core-Rückgabewerts. Ein geeigneter Abschlusszustand muss tiefer
  belegt werden; ein fertiger Myset-Hook wurde nicht eingebaut.
- Ein realer [Emulatorfehler](MULQU-QUALIFICATION.md) wurde isoliert korrigiert.
  Der Standard-Emulator bleibt unverändert. 47 Mikroproben und ausgewählte
  Originalpfade sind separat erneut qualifiziert.
- Zwei [Myset-Fortsetzungen](EXPOSURE-SLOT-STATE.md) erreichen die berechneten
  Ausgabekopien, aber keinen vollständigen Rücklauf. Der festgelegte Prüfpunkt
  ist damit erreicht: keine automatische weitere Kette von Initialisierern.

Arbeitsentscheidung: feste neutrale Basis und eingebettete Bank sind die
bevorzugte erste Variante. Der verbleibende kritische Schritt ist ein belegter
Start-/Myset-Abschluss mit tatsächlicher Rezeptaktivierung. Als nächstes ist
die tiefere Abschluss-/Ereignisfolge gezielt auf diese Grenze zu untersuchen;
ein weiteres Adress-Mapping allein erfüllt diesen Auftrag nicht. Alle offenen
Feinregler und die spätere visuelle Abstimmung bleiben im Produktziel erhalten.

## Konkreter Anschluss nach der Architekturprüfung

Der [eingebettete Start](EMBEDDED-START.md) ist jetzt eine ausführbare
Firmware-Funktion. Grundlage und Bank kommen ausschließlich aus dem neuen
Link; Owner-/Bankfehler, Wiedereintritt und Bereinigung sind nativ geprüft.
Automatisch wird sie noch von keinem Kameraereignis aufgerufen.

Die neue [Myset-/Display-Untersuchung](MYSET-DISPLAY-RPC.md) ersetzt das bloße
Weiterergänzen von Speicheradressen: Originale Diagnose-Resets und der
Take-Ereignismarker wurden als solche eingeordnet. Danach schließen fünf
Belichtungsaufrufe ab. Eine über Originalcode aus Current gespeicherte Bank
ändert die nächste Abhängigkeit nicht: Ziel `0x92`, Kommando `0x1b` benötigt
eine Antwort des Display-Dienstes. Empfänger, Originalhandler und nativer
Antwortaufbau sind dafür jetzt bekannt und separat geprüft.

Nächste Aufgabe: Sender und diesen Empfänger mit nachvollziehbarer Paket-
lebensdauer sowie Antwort-/Fehlerfolge verbinden. Ein Modell der Transportgrenze
muss ausdrücklich benannt bleiben; ein pauschales erfolgreiches Return ist
unzulässig. Anschließend den vollständigen Original-Return und Settings-Readback
prüfen, bevor die private Prepare-/Commit-/Rückkehrfolge daran angeschlossen wird.
Normaler Abruf, erster Shortcut, Wechsel und Rückkehr bleiben getrennte Fälle.

## Verbundene Dienste und verbleibende Originalgrenze

Der [Dienstverbund](MYSET-SERVICES.md) verbindet jetzt native Display-Ausführung
und Antwortaufbau mit dem tatsächlichen suspendierten Myset-Aufrufer. Das ist
eine begrenzte Transport-Simulation, kein vollständiger RTOS-/Kameranachweis.
Unbekannte Anfragen werden abgewiesen. Der Original-FIFO behält die erzeugte
Benachrichtigung; für Queue 6 gilt ausdrücklich das Szenario ohne weitere
Eingaben. Der Blitzbefehl ist nur bei nativ zurückgesetztem Software-Ladeauftrag
vollständig geprüft, der aktive Gegenfall stoppt vor seiner echten Send-Anfrage.

Die neue Ausgaberegel lässt ausschließlich belegte absolute Originalstores
in ungemappte Zellen des bekannten RAM-Bereichs zu und macht sie erst danach
lesbar. Der verbleibende indirekte Zugriff bei `0x6004261c` wird damit bewusst
nicht zugelassen. Keine neue Annahme über dessen Objektinhalt wird getroffen.
Der nächste Schritt braucht einen konkreten Setter-/Objektvertrag; die Regeln
für unbekannte Eingaben, MMIO und schreibgeschützte Daten bleiben bestehen.

Die Hook-Grenze bleibt ausdrücklich streng: Der Schutz neuer Aufnahmen muss
vor der frühen ursprünglichen Einstellungsänderung aktiv werden. Eine reine
Absichtsregistrierung ohne diesen Schutz und eine Rezeptaktivierung bereits
nach dem frühen Return werden nicht übernommen. Der späte Dispatcher kann
den Shortcut-Core überspringen und muss dennoch den Abschluss koordinieren.
Keys 53–55 gehören zu den drei privaten IDs; Key 56 bleibt ein ursprüngliches
Myset ohne zusätzliches Rezept. Eine fehlgeschlagene Anwendung darf weder
eine neue Bindung veröffentlichen noch eine ungeprüfte Rückkehr vortäuschen.

Der geprüfte [Recording-Setter-Vertrag](FILENAME-MEMORY.md) stellt lediglich
die tatsächlich geschriebenen zwei beziehungsweise vier Bytes der Kontexte
0/1 bereit. Der nachfolgende RPC zur Aktualisierung der Fokusringrichtung
wurde als neue, abzuweisende Anfrage identifiziert. Dieser Befund bestätigt,
dass selbst ein aus Current gespeichertes Myset weitere ursprüngliche
Subsysteme aufruft. Ein Display-Erfolg ist deshalb kein Myset-Abschluss.

## Früher nativer Anschluss statt eines weiteren allgemeinen Dienstmodells

Der [Adapter-Prototyp](MYSET-EARLY-ADAPTER.md) beginnt die echte private
Transaktion vor Eintritt in den Original-Core. Native Vorbereitung, Capture-
Sperre, Wiedereintritt, ursprüngliche Inhibit-Ablehnung und nativer Cancel
sind gemeinsam geprüft. Die Runtime-Aufrufe werden dabei nicht durch
Erfolgsrückgaben ersetzt. Der Prototyp ist getrennt im Labor verlinkt und
noch nicht in die Kamera-Callsite eingebaut.

Nächster Anschlussbaustein ist der späte Abschluss einschließlich des
übersprungenen Shortcut-Cores sowie der Rückkehr zur vorherigen privaten
Auswahl. Die fehlende erfolgreiche Original-/UI-Folge darf dafür nicht durch
einen vermeintlich vollständigen Emulatorlauf oder einen einzelnen Rückgabewert
ersetzt werden. Der Fokus-Receiver bleibt als eigener, noch unvollständiger
Originalpfad dokumentiert. Eine Erweiterung des Dienstmodells braucht weiterhin
einen konkreten Nutzen für diesen Anschluss.

## Später Adapter und private Rückkehr

Der [späte Prototyp](MYSET-LATE-ADAPTER.md) verwendet Phase/Key-Handoff und
Runtime-Pending-ID, führt den tatsächlichen übersprungenen Shortcut-Core-Pfad
aus und bestätigt erst nach Bank-Readback. Sein positiver Test setzt den
erfolgreichen frühen Rückweg ausdrücklich voraus. Der
[private Return-Prototyp](MYSET-RETURN-ADAPTER.md) merkt eine kohärente Auswahl,
bereitet deren Rückkehr vor und erhält History bei falscher Bank oder ID.
Original-Settings-Restore wird dabei separat vorausgesetzt, nicht behauptet.

Die frühen, späten und Return-Laborblöcke umfassen zusammen 886 Codebytes.
Der bisherige Startup-Link hat 966 Bytes Abstand zur festen Vorlage. Dies ist
noch keine gemeinsame Platzierung: Handoff/History, Alignment, ABI-Brücken
und Bereitschaftsgates benötigen ebenfalls Raum. Vor einem Kamera-Kandidaten
sind ein tatsächlicher gemeinsamer Link und die bisherigen Platzierungsprüfungen
für dessen endgültige Grenzen erforderlich.

Die nächsten verpflichtenden Schritte bleiben: ABI-sicherer UI-Anschluss,
vierter Stock-Myset, tatsächliche frühe/späte Ereignisfolge, ursprünglicher
Restore und definierte Recovery nach Teilfehlern. Die positiven Teiltests
ersetzen diese Nachweise nicht.

## Gemeinsamer Link und begrenzte UI-Brücken (aktueller Anschlussstand)

Der [gemeinsame Build](JOINT-ADAPTER-BUNDLE.md) verbindet Runtime, eingebettete
Bank, frühen/späten Adapter und private Rückkehrfunktionen in einem Link bis
`0x60666000`. Die unveränderten Funktionseintritte bleiben erhalten; Registry
(480 Byte), Runtime und Adapterkontrollen sind getrennt angeordnet. Eine
vollständige modellierte Abschnittsübertragung, die originale Konstruktorfolge
und Veröffentlichung der Bereitschaft sind geprüft. Runtime/Handoff/History
werden durch die übertragenen Nullbytes initialisiert, nicht durch ein
behauptetes Live-Reset-Verfahren.

Der vierte Myset verwendet private ID 0 zur Entbindung oder einen inaktiven
Stock-Passthrough; er erhält keinen erfundenen vierten Rezeptdatensatz.
Die begrenzten Originalzweige und der Erhalt bereits erfasster Bilddaten sind
geprüft. Vollständiger normaler Abruf bleibt weiterhin offen.

Die [UI-Brücken](MYSET-UI-GATES.md) ersetzen im Speicher die beiden echten
Aufrufstellen. Der nicht bereite Originalpfad wird nativ mit identischen
Registern und Stack verglichen. Bereite Proben prüfen den Eintritt in die
wirklich verlinkten Adapter. Dies ist ein belegter ABI-Anschluss, noch kein
vollständiger positiver Bedienablauf: Erfolgs-Handoff wird ausdrücklich als
Fixture gesetzt; aktive Rückkehr bleibt abgewiesen.

Nächste verpflichtende Entscheidung: Rückkehr-History an den ersten Wechsel
binden und den ursprünglichen Restore zeitlich mit Prepare/Finish verbinden.
Dabei müssen ein abgewiesener früher Wechsel, ein wiederholtes Ereignis und
ein Fehler nach Teiländerung definiert bleiben. Vor weiterer RTOS-Nachbildung
ist zu entscheiden, welcher konkrete Originalabschluss offline belegbar ist.
Die bereits dokumentierte Fokus-RPC-Grenze darf nicht erneut lediglich durch
einen pauschalen Erfolg oder zusätzliche Nullzustände verdeckt werden.

Keine Abnahme für Kamera-Laden: erfolgreiche frühe Originalfolge, aktiver
Restore, Nebenläufigkeit, tatsächliche Speicherbesitzer, Wiederherstellung
und Kamerafirmwareversion fehlen weiterhin. Die feineren Regler und sichtbare
Look-Nähe bleiben Bestandteil des Produktziels, keine bereits erfüllten Zusagen.

## Rückkehrinformation vor der frühen Originalmutation

Der frühe Adapter ist mit dem tatsächlichen Return-Save-Aufruf verbunden.
Er legt die private Vorgeschichte vor Prepare und vor dem Original-Core an;
ein späterer bekannter Inhibit-Abbruch entfernt nur die von diesem Aufruf
neu erstellte Sicherung. Eine bereits bestehende Sicherung für eine aktive
native Bank bleibt erhalten. Fehlende, widersprüchliche und nach Runtime-Stop
übrig gebliebene History werden nicht zu einer gültigen Rückkehr umgedeutet.

Die nächste Integration ist weiterhin der aktive Restore: Prepare der
Rückkehr muss vor dem ursprünglichen Restore liegen; Finish darf keine nur
scheinbar erfolgreiche Status-/Flagänderung als abgeschlossene Rückkehr
behandeln. Direkte Core-Wrapper sind bekannt, ein zusätzlicher tatsächlicher
UI-Bypass der bisherigen Brücken ist damit noch nicht nachgewiesen. Die
Architektur wird nicht allein wegen dieser zusätzlichen Einstiegspunkte
umgebaut. Alle bisherigen Grenzen zu Originalerfolg, physischer Platzierung,
Nebenläufigkeit, Kameraversion und Wiederherstellung bleiben bestehen.


Die [Probe des gemeinsamen Ablaufs](evidence/joint-myset-flow.json) beginnt
an der gepatchten Aufrufstelle und führt Start, Sicherung, Vorbereitung aller
vier Parametergruppen, echte Original-Inhibit-Ablehnung, Cancel und Aufräumen
in derselben Instanz aus. Der [gezielte History-Lauf](evidence/myset-early-history.json)
prüft zusätzlich getrennte vorherige/aktuelle/Zielrezepte und verweigert
widersprüchliche beziehungsweise nach Stop verbliebene Rückkehrinformationen.
Diese beiden Nachweise erfüllen den begrenzten Ablehnungspfad, nicht den
vollständigen erfolgreichen Myset-/Restore-Zyklus.


## Bank-Save-Anschluss und Restore-Koordinator

Der neue [Restore-Pfad](MYSET-RESTORE-FLOW.md) verbindet die bestätigte Bank-0-
Sicherung mit Prepare, Original-Shortcut-Core und privatem Abschluss. History
wird erst direkt nach der tatsächlichen originalen Bankkopie über vollständigen
Quell-/Zielvergleich und CRC32 bestätigt; der äußere Nullstatus reicht nicht.
Nur der nachgewiesene originale virtuelle Empfänger darf den festen Core nutzen.
Eine echte Inhibit-Ablehnung nach Prepare führt zu Cancel mit erhaltener
History und erhaltenem Shortcut-Flag. Unbekannte Ausgänge bleiben gesperrt.

Der vollständige dichte Bankvergleich ist ausdrücklich ein Transfernachweis,
kein Nachweis sämtlicher wirksamer Current-Properties. Der positive Testzweig
liefert den Original-Core-Return und eine spätere Current-Vorbedingung weiterhin
explizit als Fixture, während Bankkopien und eigene Funktionen tatsächlich
laufen. Daraus folgt keine Abnahme des vollständigen Original-/Hardwarepfads.

Nächster Entscheidungsprüfpunkt: semantische Mode-/Variant-/WB-Readbacks gegen
die Original-Save-/Apply-Funktionen prüfen und die Grenze des vollständigen
Originalerfolgs benennen. Keine weitere pauschale RTOS-Antwort oder unendliche
Initialisierungsfolge zur Erzeugung eines scheinbar grünen Gesamtlaufs.
Physische Platzierung, Inter-CPU-Verhalten, Kameraversion und Recovery bleiben
unveränderte Freigabevoraussetzungen.


**Neu bestätigter Release-Blocker für Aktion 0:** Der bisherige späte Adapter
prüft `Current[41] == key-52`. Der normale Original-Core liest jedoch den
vorherigen Wert bei `0x602992f8` und stellt ihn bei `0x60299333..0x60299338`
wieder her. Die vorhandene Formel kann damit einen legitimen normalen Abruf
abweisen. Aktion 0 ist nicht qualifiziert und darf vor Korrektur nicht für
einen Kameratest freigegeben werden. Nächste Änderung: den tatsächlichen
vorherigen Wert und den Original-Inhibit-Ausgang berücksichtigen; nicht einfach
eine andere feste Banknummer als Erfolgsnachweis verwenden. Aktion 1 und der
neue getrennte Aktion-2-Koordinator sind davon getrennt zu bewerten.


## Aktion-0-Guard korrigiert

Der zuvor bestätigte Fehler ist durch den direkten Normal-Core-Aufruf mit
Erhalt des tatsächlichen alten Property-41-Werts und zusätzlichem Zielbank-
Readback korrigiert. Die echte Inhibit-Ablehnung hält den bereits frühen
veränderten Zustand pending. Original-Prefix und -Tail sowie Bank-2-Kopie
laufen im Test; `0x6029ed00` bleibt im positiven Zweig ausdrücklich ausgelassen.
Dies behebt den konkreten Guard-Fehler, nicht die übrigen Freigabevoraussetzungen.
