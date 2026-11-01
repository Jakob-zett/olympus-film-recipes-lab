# Vorhandene Mysets als bevorzugte Preset-Bedienung

Jakob-zett hat die vorhandenen Mysets und deren Tastenzuweisung als Bedienweg
vorgeschlagen. Dieser Weg wird gegenüber einem neuen separaten Preset-Menü
priorisiert. Die Verknüpfung mit unseren Rezepten ist noch nicht implementiert.

## Gesicherte Produktfunktion

Das offizielle [E-M10-II-Handbuch](https://download.omsystem.com/pages/inst/em10m2/manual_em10m2_ENU.pdf)
beschreibt vier Myset-Bänke, Speichern/Abrufen und Tastenzuweisung auf Seite 84.
Seite 65 beschreibt den erneuten Tastendruck als Rückkehr zu den vorigen
Einstellungen. Der Menüabruf und Tastenabruf unterscheiden sich beim Aufnahmemodus.
Mysets betreffen außerdem weitere Kameraeinstellungen; sie sind keine reinen
Farbprofil-Slots. Die Tabelle ab Seite 144 beschreibt die gespeicherten Optionen.

## Gewünschter Anschluss

Die normale Myset-Auswahl soll zusätzlich eine separate Rezeptzuordnung
aktivieren: beispielsweise Myset 1 → privates Rezept 1, Myset 2 → Rezept 2,
Myset 3 → Rezept 3. Die drei Rezepte sollen später die gewünschten Looks tragen;
aktuell sind sie weiterhin Testwerte. Eine Umbenennung der originalen Myset-
Menüeinträge in Looknamen ist damit nicht zugesagt.

Die zusätzlichen HSL-/Tonkurven-/Korn-/WB-Daten bleiben in einem eigenen,
versionierten Format. Unbekannte Bytes in Olympus-Myset-Datensätzen werden
nicht als freie Felder verwendet. Bestehende Myset-Einstellungen sollen
erhalten bleiben; dieses Design ändert oder überschreibt keine Kamerabank.

Benötigte Nachweise:

1. Originales Myset erfolgreich abrufen, anschließend genau das zugeordnete
   Rezept aktivieren. Bei fehlgeschlagenem Abruf keine falsche Rezeptwahl.
2. Beim erneuten Tastendruck den vorherigen privaten Look bzw. den ungebundenen
   Olympus-Zustand wiederherstellen, einschließlich der eigenen Referenzen.
3. Direkten Menüabruf, Tastenabruf und Moduswechsel getrennt prüfen. Die
   bestehenden Hooks für Property 111/362 allein decken Myset/Restore nicht ab.
4. Bereits erfasste Bilder behalten ihre eigene Rezeptkopie bei jedem Wechsel.
5. Zuordnung und Rezeptdaten über Ausschalten/Speichern/Reset konsistent halten;
   Fehler oder fehlende Daten eindeutig behandeln. Keine stillschweigende
   Umdeutung der vier originalen Einstellungsbänke als bloße Farbprofile.

## Konkrete E120-Spuren, noch keine qualifizierten Hooks

Im exakt geprüften Original-Main wurden folgende Diagnosezeichenketten und
Aufrufstellen gefunden. Die Angaben sind lokale Disassembly-Befunde und
beweisen noch keinen vollständigen Ablauf oder eine sichere Patchposition.

- `loadCustom:MyMode`: String `0x60b947f4`, Wrapper ab `0x608f8b84`,
  direkter Aufruf von `0x602992e7` bei `0x608f8b88`.
- `loadCustom:ShortcutMyset`: String `0x60b94821`, Wrapper ab `0x608f8bc0`,
  direkter Aufruf von `0x60299225` bei `0x608f8bc4`.
- Der benachbarte Wrapper `0x608f8ba2` ruft `0x60299225` mit d0=0 auf;
  die genaue Rückkehr-/Abbruchsemantik muss nativ belegt werden.
- Der UI-Zweig bei `0x6077cd34` unterscheidet normales Laden, Shortcut-Laden
  und Rückkehr über virtuelle Methoden bei +48/+56/+52. Sein Shortcut-Zustand
  liegt an `0x615e3c70`; dies ist keine neue Speicherreserve.
- Der direkte Myset-Zweig um `0x6091c25f` bildet vier Eingabewerte auf Indizes
  0..3 ab. Nach einem als erfolgreich behandelten Moduswechsel schreibt er
  Index+1 an `0x615e5f94`. Der `endMyset`-Zweig um `0x6091c350` setzt diesen
  Wert später wieder auf 0. Diese Adresse ist bislang nur ein beobachteter
  UI-Zustand, kein hinreichender alleiniger Auswahl-/Persistenzvertrag.

Die Core-Aufrufe sind inzwischen mit dem Record-/Settings-Labor verbunden,
jedoch noch nicht bis zur vollständigen Rückkehr qualifiziert. Die unten
verlinkte UI-Probe weist zusätzlich einen früheren Settings-Pfad nach.
Mysets liefern die Bedienung, nicht automatisch die Verwaltung und Verarbeitung
der zusätzlichen Rezeptparameter.

## Erster nativer Zuordnungsnachweis

[`myset_mapping.py`](myset_mapping.py), [48 Fälle](evidence/myset-mapping.json).
Die originale 23-zeilige Initialisierungstabelle bei `0x615dd294` und der
Resolver `0x60299123` laufen ohne andere Main-Routinen. Mode-Kennungen 53..56
werden bei Stil 1 auf Bank 1..4 abgebildet, bei Stil 2 auf Bank 5..8. Die
Original-Callsites verwenden Stil 1 in `0x602992e7` und Stil 2 in `0x60299225`.
Auch die übrigen Tabellenkennungen und unbekannte Kennung 65535 sind geprüft.

Unbekannte Kennungen liefern die Abschlusszeile (Bank 0, Modusbyte 1) ohne
Fehlerstatus. Ein erfolgreicher Resolver-Rücklauf genügt daher nicht, um einen
Look auszuwählen. Die UI-Tastennummern sind außerdem nicht diese Mode-Kennungen:
Der beobachtete direkte UI-Zweig verwendet eigene Werte 3..6 und 15..18.
Die Umwandlung 15..18 → 53..56 ist inzwischen nativ geprüft; vollständiger
Bankabruf mit Callback-Refresh, Fehlschlag und Rückkehr bleibt offen.
Kein Myset-Hook installiert.

## Originaler Abruf inzwischen weiter verfolgt

Die [Recall-Probe](MYSET-RECALL.md) bestätigt inzwischen die vollständigen
Bankkopien innerhalb der Originalaufrufe: erstmaliges Sichern nach Bank 0,
Laden der Shortcut-Bänke 5/6, Erhalten von Bank 0 beim Wechsel und Laden von
Bank 0 bei Rückkehr. Der adressabhängige Settings-Store-Aufbau wurde dafür
korrigiert. Die ungesperrten Abläufe enden weiterhin vor Belichtungsberechnung
bzw. an einer ungemappten Aufnahmezustandsabfrage; kein fertiger Myset-Hook.

## Vorbereitung für die Ereignisbindung

[Native Prepare-/Finish-APIs](PRESET-TRANSACTION.md) können eine gewünschte
Definition jetzt vorbereiten, ohne die aktive Auswahl zu ändern. Der echte
inhibit-Rücklauf des originalen Shortcut-Cores wird zwischen Prepare und Cancel
geprüft. Der vorherige Look bleibt dabei erhalten. Ein später Aktivierungsfehler
wird getrennt erkennbar und kann aufgeräumt werden. Ein erfolgreicher kompletter
Original-Myset-Abruf, automatische Event-Hooks und der private Rückkehrzustand
sind damit noch nicht implementiert. Der inzwischen vorhandene Capture-Gate
prüft die privaten Übergangszustände; deren automatische Myset-Bindung fehlt.

## Weitere lokale UI-Aufrufspuren

Der UI-Helfer `0x6092dbcc` führt über `0x606f13ec` zu einem Singleton-Zeiger
bei `0x615e2564`. Dessen Konstruktor `0x606f144c` setzt die VTable
`0x60aed2e4`; die im direkten Myset-Zweig beobachteten Slots +80/+108 enthalten
`0x606f1620` (getCustomState-Pfad) bzw. `0x606f14c3` (changeMode-Pfad).
Die Texte `getCustomState`/`changeMode` werden an den UI-Helfer gegeben;
sie sind keine dadurch bewiesenen Namen separater Komponenten.

Die tieferen Wrapper `0x608f8b84`, `0x608f8ba2` und `0x608f8bc0` stehen dagegen
in der VTable `0x60b9483c` an +48/+52/+56; der Konstruktor `0x608f8aec` bestätigt
diese Basis. Das passt zu den virtuellen Aufrufen des Load-Custom-Zweigs bei
`0x6077cd34`. Diese Einordnung beruht auf Originaloperanden und Tabellenbytes;
Singleton-Aufbau, CPU-/Taskkontext und vollständiger UI-Aufruf sind noch nicht
nativ qualifiziert.

## Frühe Mutation und irreführende Erfolgsanzeigen

Die [native UI-/Vorstufenprüfung](MYSET-UI-ROUTE.md) zeigt inzwischen:
`0x6071b121` gibt trotz echter Core-Ablehnung 0 zurück. Die ungesperrte Vorstufe
`0x602991f1` sichert und lädt Bank 0, lädt danach Bank 5 und verändert den
Bildmodus bereits vor der offenen Belichtungs-Neuberechnung. Der spätere
Load-Custom-Wrapper überspringt zudem den Shortcut-Core, wenn sein Flag bereits
gesetzt ist; er verändert das Flag auch nach einem abgelehnten Core-Aufruf.
Weder dieses Flag noch der äußere Nullstatus qualifiziert deshalb den Abschluss.
Die Integration muss frühe Mutation, späten Abruf und Rückkehr gemeinsam abdecken.
