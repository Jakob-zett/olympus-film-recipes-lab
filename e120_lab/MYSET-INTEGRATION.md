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

Die nächste Untersuchung soll die Core-Aufrufe `0x602992e7` und `0x60299225`
mit dem vorhandenen Record-/Settings-Labor verbinden, bevor ein Eingriff an
UI-Callbacks erfolgt. Die laufende Arbeit am nativen Start-/Stop-Lebenszyklus
bleibt dafür notwendig: Mysets liefern die Bedienung, nicht automatisch die
Verwaltung und Verarbeitung der zusätzlichen Rezeptparameter.
