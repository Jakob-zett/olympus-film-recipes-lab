# Gewählte Rezeptquelle automatisch am Bild erfassen

[Implementierung](preset_selection.py), [Maschinencode](asm/preset_selection.s).
[Nativer Prüfbericht](evidence/preset-selection.json),
[181 Werkzeug-/Unit-Tests](evidence/checks-preset-selection.json).
Dieser Anschluss ersetzt den ausdrücklichen Bind-Aufruf pro Bild durch einen
Hook am ursprünglichen Metadatenproducer. Die Auswahl selbst ist zunächst eine
native API über eine im Labor erzeugte Rezeptquelle. Zusätzliche Menüeinträge
und permanente Profilspeicher sind damit noch nicht implementiert.

Die spätere [Rezeptbank](RECIPE-BANK.md) ergänzt inzwischen drei unabhängige
Definitionen und ihre native Auswahl über private IDs. Kamera-Dateizugriff,
dauerhafte Speicherung auf der Kamera und Menüeinträge bleiben offen.

Der erweiterte Lauf ist vollständig bestanden. Ein vorheriger Lauf mit
denselben Prüfkriterien wurde vom 120-Sekunden-Limit eines lokalen
Emulatoraufrufs beendet; nach Ende der parallelen Prüfungen bestand die
unveränderte Wiederholung. Das wird nicht als Firmware-Fehler oder als Beleg
für physisches Echtzeitverhalten ausgegeben.

## Lebensdauer der Auswahl

Die bereits ausdrücklich reservierte E2CR-Verwaltung verwendet ihre Header-
Wörter +4, +8 und +12 für Quellenbesitzer, festgehaltenen Quellenslot und
Basismodus. Die Auswahl hält eine originale SourceOwner-Referenz. Dadurch kann
die Quelle während ihrer Auswahl nicht regulär freigegeben oder neu
veröffentlicht werden. Vor dem Ändern/Veröffentlichen einer anderen Definition
muss die Auswahl gelöst werden. Die Bildkopien bereits erfasster Aufnahmen
bleiben unabhängig davon bestehen.

`preset_select` prüft das v2-Rezept, hält dessen Quelle und setzt den Basismodus
über den originalen öffentlichen Setter: Modus 2 / Rohwert 3 ohne Korn,
Modus 12 / Rohwert 104 mit Korn. Im Kornfall wird Property 362 ausdrücklich
auf Variante 1 gestellt. Beide öffentlichen Werte werden original zurückgelesen.
Erst anschließend wird die Auswahl veröffentlicht.

`preset_clear` entfernt die private Auswahl und gibt ihre Quellenreferenz ab.
Es stellt keine früheren allgemeinen Kameraeinstellungen wieder her. Die
ursprüngliche Modusauswahl bleibt als reguläre Kameraeinstellung verfügbar.
Ein Hook am öffentlichen Setter `0x6029c270` löst die private Auswahl bei
normalen Änderungen der Properties 111 oder 362 – auch beim erneuten Auswählen
desselben Basismodus. Andere direkte Record-/Myset-/Restore-Pfade sind damit
noch nicht erfasst.

## Automatische Übernahme am Producer-Eingang

Der zweite Hook liegt am Eingang `0x60237ce2`. Er sichert die ursprünglichen
Argumente, erfasst das gewählte Rezept und setzt anschließend die exakt
überdeckten fünf Originalbytes fort. Der native Handle wird aus der originalen
Argumentstruktur gelesen; der vollständige ursprüngliche Getter löst dessen
Metadaten auf. Eine zusätzliche kurzlebige Quellenreferenz hält die Auswahl
während der Rezeptkopie stabil. Alle vorübergehenden Referenzen werden danach
wieder abgegeben; die Auswahl selbst hält weiterhin ihre eine Referenz.

Die neue Übernahme prüft den tatsächlichen Current-Basismodus und bei Korn die
ART-Variante 1. Für den bisher qualifizierten Eingabefall muss das Settings-Byte
+1806 null sein. Seine Zuordnung zu sämtlichen tatsächlichen Aufnahmearten ist
noch offen. Andere Werte werden bei ausgewähltem Rezept als Fehler erfasst.
Ein bereits gebundenes Bild übernimmt bei erneutem Producer-Eintritt kein
später gewähltes Rezept.

Der Test führt den Originaleinstieg mit diesem Hook aus, hält vor dem weiteren
Producer-Körper und setzt danach die bereits qualifizierten Modus- und
Varianten-Schreibabschnitte fort. Der vollständige Producer, der komplette
Auslösevorgang und alle fünf Aufrufer werden weiterhin nicht ausgeführt.

## Ausgewählt, aber fehlgeschlagen ist kein Stock-Fall

Der ursprüngliche Producer hat keinen überall ausgewerteten Fehlerstatus.
Eine fehlgeschlagene gewählte Übernahme wird deshalb im eigenen Bilddatensatz
markiert: `0x9ec2` für abgewiesene Zustände, `0x9ec3` für die fehlgeschlagene
Rezeptallokation. Die Bildzuordnung bleibt eindeutig; sie wird nicht als
absichtlich ungebundener Stock-Auftrag behandelt.

Der [Bild-zu-Job-Adapter](IMAGE-JOB-BRIDGE.md) erkennt diese Markierung,
prüft den noch gültigen nativen Metadatenbezug und gibt den Fehler vor dem
originalen Prepare zurück. Es entsteht keine Jobkopie und kein stiller
Rückfall auf einen anderen Look. Die vollständige äußere Fehleranzeige und
Capture-Abbruchfolge sind gesondert zu qualifizieren.

## Prüfumfang

Die reproduzierbare Prüfung erfasst A und B jeweils über den Originaleinstieg,
ohne `image_recipe_bind` pro Bild vom Host aufzurufen. Beide Rezepte müssen ihre
eigenen HSL-, WB-, Tonkurven- und Kornwerte in den drei nativen
Verarbeitungsstufen behalten. Wiederholtes Erfassen von A nach Auswahl von B
darf keine neue Kopie anlegen. Ein weiterer Fall prüft die gewöhnliche
Verarbeitung bei Korn-Gain null.

Negative Fälle behandeln eine leere Auswahlquelle, ungültigen WB-Wert,
vollen Quellenzähler, abgeschaltete Interrupts, fehlgeschlagene Bildkopie und
einen nicht qualifizierten Settings-Zweig. Stock-Modus-/Variantenänderungen
müssen die Auswahl lösen, danach muss ein ungebundener Stock-Auftrag wieder
vorbereitet werden können.

Quellenauthoring, Heapadressen, Sperren, fertiger Texturcache und
Post-Konverter-Parameter bleiben die bekannten Laborbedingungen. Der Run-
Nachweis der Kornfälle endet am originalen Pufferfehler; keine erfolgreiche
Pixelverarbeitung oder JPEG-Ausgabe wird vorgegeben. Die neuen Codeadressen
sind Emulatorregionen, keine physische Platzierungsfreigabe.

```sh
python3 -m e120_lab.preset_selection \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/preset-selection-new
python3 -m unittest e120_lab.test_preset_selection -v
```

Offen bleiben insbesondere drei dauerhafte Benutzerdefinitionen und ihre
Menüauswahl, weitere Capture-/Restore-Wege, die gemeinsame physische
Platzierung/Initialisierung, vollständige Bildausgabe und Wiederherstellung.
Es wird keine Kamera angesprochen und kein Updatecontainer exportiert.
