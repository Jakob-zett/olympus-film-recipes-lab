# E120: Quelle und Vorbereitung der ART-Körnung

**Mischer-Regler geprüft:** Die [Konstantenprobe](GRAIN-CONSTANT.md) zeigt, dass
ein naheliegender Wert 1024 drei Wörter im Grainy-Film-Block speist, zugleich
aber mehrere andere aktive Mischerpfade verändert. Ein globaler Patch ist kein
isolierter Kornregler. Die Stock-Mischerblöcke von Grainy Film I/II sind in den
geprüften Szenarien gleich; ihre übrige Bildverarbeitung ist damit nicht gleichgesetzt.

**Ergänzter Initialisierungsbeleg:** [pool_startup.py](pool_startup.py) führt
den originalen Startabschnitt `0x60027086` bis zum Löschaufruf aus. Dieser
fordert `0x61829000..0x61b83a40` an und umfasst beide Pooleinträge vollständig.
Die Routine `0x60027851` erzeugt nativ sechs FIFO-Wörter sowie den DMA-Startbefehl.
Zwei Ausgangswerte des Clock-Control-Registers prüfen dessen Erhaltung beim
Setzen des benötigten Bits. Die Probe hält beim ersten Statuslesen an und
bestätigt ausdrücklich den Fehler bei fehlendem lesbarem Hardwarestatus.

Damit ist die Löschabsicht der Firmware belegt. Die Register-Upload-Szenarien
setzen weiterhin erfolgreiche DMA-Ausführung und anschließend korrekten
Speicherbesitz voraus; die gesamte Startreihenfolge und Wiederverwendung sind
nicht nachgespielt. [Initialisierungsbericht](evidence/pool-startup.json),
[Uploadbericht mit verknüpfter Herkunft](evidence/grain-upload-startup.json).

```sh
python3 -m e120_lab.pool_startup \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/pool-startup-new.json
```

## Aktueller Stand der Registerübergabe

Die [Upload-Probe](grain_upload.py) führt jetzt auch die originalen
Registerschreiber aus und hält vor der Jobregistrierung `0x6047a678` an.
Sämtliche Peripheriebereiche sind ausschließlich beschreibbare Hostpuffer;
unbekannte Statuslesevorgänge bleiben damit verboten. Es gibt keine Kamera-
oder Hardwareverbindung, keinen Engine-Start und keine erzeugten Pixel.

**Wesentliche Voraussetzung:** Drei erfolgreiche Fälle verwenden einen
ausdrücklich auf null initialisierten Pool. Die native Bootinitialisierung
dieses Pools ist damit nicht bewiesen. Sechs Gegenproben mit `0xa5` bzw. `0x5a`
scheitern erwartungsgemäß beim Lesen eines nicht initialisierten Tabellenzeigers
an `0x604799fa`. Das präzisiert die Grenze der bisherigen Berichte:
Rückgabecode 0 aus der Vorbereitung belegt allein keinen vollständigen Upload.

Die drei positiven Fälle übertragen Quell-/Zielzeiger sowie die Geometrie
nachvollziehbar in die modellierten Register. In diesen Aufträgen sind Quell-
und Zielausschnitte gleich groß: 896×480, 1536×736 bzw. 1536×1088. Das ist
ein Datenflussbeleg, keine vollständige Interpretation der ISP-Konvertierung
und noch kein unabhängiger Korngrößenregler. Die größte vorbereitete Textur
umfasst mehr als diesen ersten Ausschnitt; weitere Streifen/Kopien fehlen hier.

[Drei Uploadfälle und sechs Gegenproben](evidence/grain-upload.json),
[Offline-Tests](evidence/checks-grain-upload.json).

```sh
python3 -m e120_lab.grain_upload \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-upload-new.json
```

Offen bleiben native Poolinitialisierung und Wiederverwendung, Jobregistrierung,
Start/Abschluss sowie die Pixelbedeutung der Konvertierungs- und Mischparameter.
Die Rohwerte der Register werden nicht als fertige Stärke-/Größenregler angeboten.

**Vorheriger Schritt:** Die [Instruktionssemantik](INSTRUCTION-MODEL.md) ist inzwischen
anhand des Panasonic-Handbuchs geprüft. Die [Vorbereitungsprobe](grain_prepare.py)
führt den originalen Kennungsallocator mit begrenzter BSCH-Korrektur aus und
erreicht nach nativer Bildkonfiguration in sechs Fällen Rückgabecode 0 bei
`0x6046ac67`. Noch keine Hardwareübergabe oder Pixelwirkung.

[Sechs Vorbereitungsfälle](evidence/grain-prepare.json): Quelle, Request und
zweiter Pooleintrag bleiben unverändert. Freie und zwischengespeicherte
Pooleinträge ergeben dieselbe Konfiguration. Die ursprünglichen Startup-Daten
werden aus der geprüften Hauptkomponente übernommen; Zielpixel und MMIO-Bänke
sind nicht gemappt. Nächster Schritt ist die Übergabe dieser Konfiguration an
die Hardware sowie die Bedeutung der Konvertierungs-/Mischparameter.

```sh
python3 -m e120_lab.grain_prepare \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-prepare-new.json
```

Die folgenden Abschnitte halten auch frühere Untersuchungsgrenzen fest.

Stand: 29. Oktober 2026. Originale E120-Firmware 1.4, unverändert.
[Reproduzierbare Probe](grain_source.py), [Prüfbericht](evidence/grain-source.json).

## Ergebnis

Die Körnung hat eine konkrete Bildressource in der offiziellen Firmware:
Ressourcenklasse `0x8001`, Eintrag 0, in Komponente `0x106` bei logischer
Flashadresse `0x43160800`. Sie umfasst **2.359.296 Bytes = 1536 × 1536**.
Alle 64 Bytewerte von 0 bis 63 kommen vor. SHA-256:
`93c4e55881cde2ae217377d37b720e9dff64a2b90246ddfca636f60021e20614`.

Der native Builder `0x6049ce75` lädt genau diese Bytes und bereitet einen
Bildauftrag mit Quellformat `0x0304`, Zielformat `0x03a2`, Kind 3 und Stufe
`0xf002` vor. Die Probe hält **vor** der ersten Bildverarbeitung bei
`0x60486c9b` an. Der Zahlenbereich der Quelle ist damit belegt, ihre Umsetzung
in Ausgangshelligkeiten oder sichtbare Kornstärke noch nicht.

Die Ressource ist ein möglicher Ansatzpunkt für eine andere Kornstruktur.
Ein Austausch wäre aber eine Änderung geteilter Bilddaten, kein bereits
profilgebundener Regler. Es wurde weder eine Ersatztextur noch eine veränderte
Firmwaredatei erzeugt.

## Was nativ ausgeführt wurde

1. Der originale Initialisierungsabschnitt `0x60297835..0x602978c7` fordert
   das Ressourcenverzeichnis und sieben Unterverzeichnisse an. Die acht
   Speicherlesevorgänge werden ausschließlich aus exakten, geprüften
   Paketbytes bedient. Die native Größenabfrage `0x60298330` ordnet `0x8001/0`
   demselben 2.359.296-Byte-Eintrag zu.
2. Sechs Geometriefälle: interne Formatwerte 2, 3 und 4 liefern die folgenden
   drei Halbwortwerte. `0x11`, `0x22` und `0x40` werden im geprüften Szenario
   abgewiesen. Die Werte sind **keine Korngrößen-Auswahlwerte** und nicht als
   konkrete Kameramenü-Einstellungen qualifiziert.
3. Drei Builder-Läufe führen die originale Geometrie, Größenabfrage,
   Ressourcenauflösung, Descriptor-Erstellung und Request-Erstellung aus.
   Sie laden dieselbe unveränderte Quelle. Unterschiedliche Zielausdehnungen
   folgen aus dem Bildformat; der erste Auftrag ist auf maximal 1536 Elemente
   je Richtung begrenzt. Weitere Streifen, Kopien und Pixeloperationen werden
   in dieser Probe nicht ausgeführt.
4. Zwölf Callback-Fälle prüfen die anschließende Descriptor-Weitergabe isoliert:
   Kind 0 verwendet Requestoffset 340, Kind 3 Offset 84. Je vier Offsetwerte
   werden geprüft; vier Kind-4-Gegenproben verändern keinen Requestinhalt.
   Der Pixelzeiger wird als `Basis + (Joboffset & Maskenwert)` gebildet und
   die Stufe auf `0x0100` gesetzt. Alle übrigen Requestbytes bleiben exakt gleich.

| Interner Formatwert | Geometrie: drei native Halbwortwerte | Ausgerichtete Zielausdehnung | Angeforderter Zielspeicher |
| --- | --- | --- | ---: |
| 2 | 640, 896, 480 | 896 × 480 | 860.160 Bytes |
| 3 | 1280, 1536, 720 | 1536 × 736 | 2.260.992 Bytes |
| 4 | 1920, 2176, 1080 | 2176 × 1088 | 4.734.976 Bytes |

Die dritte Geometriekomponente wird auf 32 ausgerichtet. Die Achsen-/Stride-
Bedeutung des ISP-Formats wird nicht allein aus den Descriptorwerten abgeleitet.
Der vollständige Kameraaufnahme-Modus mit 16-MP-Bildern wurde hier nicht geprüft.

## Modellgrenzen

- Dies ist ein Initialisierungsabschnitt, kein vollständiger Bootvorgang.
- Speicherreservierung, Ressourcensperren und logisches Lesen sind ausdrücklich
  Hostmodelle. Die belegten Quelldaten stammen vollständig aus der Stockdatei.
  Zwei globale Resource-Flags werden als 0 vorgegeben; ihr Bootzustand wird
  nicht behauptet. Nicht initialisierte Globals bleiben mit `0xa5` markiert.
- Zielpixel sind **nicht gemappt**. Es gibt keine als erfolgreich ausgegebene
  Ersatz-Bildverarbeitung und keine erzeugten Kamerapixel.
- Die Callback-Prüfung verwendet synthetische vorbereitete Descriptoren und
  einen ausdrücklich vorgegebenen Maskenwert. Sie belegt den Transport,
  nicht die erfolgreiche Herstellung dieser Textur durch den Builder.
- Der Zusammenhang mit den beiden Grainy-Film-Schlüsseln ist am Callsite
  `0x6048a3bf..0x6048a485` statisch sichtbar. Die gesamte Cache-Akquisition
  und ihre Lebensdauer sind noch nicht nativ durchlaufen.
- Die unabhängigen Regler **Stärke**, **Größe**, Helligkeitsabhängigkeit und
  ISO-Abhängigkeit sowie ihre Speicherung bleiben offen. „Alle Fuji-Regler“
  sind damit weiterhin nicht verfügbar.

## Reproduktion

Vom Repositoryverzeichnis aus; kein Netzwerk und keine Kamera erforderlich:

```sh
python3 -m e120_lab.grain_source \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-source-new.json
python3 -m unittest e120_lab.test_grain_source -v
```

Die native Probe braucht den bereits qualifizierten MN103-Emulator und erzeugt
nur einen JSON-Bericht. Originalressourcen und Disassemblierungen bleiben lokal
und sind durch `.gitignore` vom Repository ausgeschlossen.

## Nächster sinnvoller Beweis

### Fortsetzung: native Auftragsübergabe

Die [Dispatch-Probe](grain_dispatch.py) führt inzwischen den tatsächlichen
Builderzustand weiter; sie erzeugt keinen Ersatzrequest. In sechs Fällen
(drei Formatwerte × zwei Szenarien einer Threadzustandsabfrage) bleiben Quelle,
Ziel, Stufe und sämtliche Requestbytes ab Offset 8 unverändert. Der originale
Wrapper trägt Callback `0x60487edf` und einen beidseitigen Eigentümerverweis ein.

Im zugelassenen Szenario folgt der Pfad
`0x60486c9b → 0x60486c5e → 0x604877e3 → 0x6046aa49 → 0x6046ac41`.
Er initialisiert 192 Kontextbytes und erreicht `0x60477961`, wo die Probe vor
der Kontextakquisition anhält. Im abgewiesenen Szenario wird der native Fehler
`0x9e05` bis zum Eintritt in die Fehlerbereinigung `0x60482d51` weitergegeben.
Die Bereinigung selbst wird nicht als abgeschlossen behauptet.

Zusätzliche Hostmodelle sind ein erfolgreicher Operationstoken mit Wert 1 und
das Ergebnis der Abfrage `0x60039214`. Diese liest einen Threadzustand über
CPU-Index `0x8050`; dessen konkrete Betriebssystembedeutung ist noch offen.
Sie wird deshalb nicht als allgemeiner „ISP-busy“-Schalter bezeichnet.
Auch diese Probe berechnet keine Pixel und bestätigt noch keine Effektstärke.

[Sechs native Fälle](evidence/grain-dispatch.json),
[erneute Quellprobe nach Erweiterung](evidence/grain-source-dispatch-prefix.json),
[Offline-Tests](evidence/checks-grain-dispatch.json).

```sh
python3 -m e120_lab.grain_dispatch \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-dispatch-new.json
```

Die nächste Fortsetzung beginnt konkret bei `0x60477961`: native Kontextbindung
und Auswahl der Verarbeitungsfunktionen bis zur tatsächlich benötigten
Hardwareoperation verfolgen. Die frühere Grenze `0x60486c9b` ist ein
Auftragswrapper, noch nicht die unmittelbare ISP-Grenze.

### Kontextbindung und Werkzeuggrenze

Die [Kontextprobe](grain_context.py) führt diesen Zustand inzwischen weiter.
Sechs Fälle (drei Formatwerte, jeweils freier oder zwischengespeicherter
Pooleintrag) erreichen die Standardvorbereitung `0x60473e32`. Die native
Poolauswahl `0x604baf7c`, der echte Service-1-Callback, Descriptorverweise und
die Kind-3-Auswahl `0x6046ed33` werden ausgeführt. Der belegte zweite Pooleintrag
bleibt unverändert. Zielformat `0x03a2` nimmt nicht den Sonderpfad für
`0x0702`/`0x0703`. Die Standardvorbereitung selbst ist noch nicht ausgeführt.

CPU 0, Task-ID 7 und die freien/zwischengespeicherten Poolzustände sind
ausdrückliche Testbedingungen. **Die Kennung `0x8000` wird modelliert.** Der
native Kennungsallocator lässt sich mit dem unveränderten GNU-Emulator derzeit
nicht als korrekt qualifizieren: Die D0-Implementierung von `BSCH` setzt nur
das Carry-Flag und schreibt das Zielregister nicht. Die E120-Hilfsfunktion
`0x604be468` liefert damit unter anderem 255 für Bitmap 0 und 0 für
`0xffffffff`. Vier isolierte Aufrufe halten dieses Verhalten im Bericht fest.

Upstream behandelt dieselbe Instruktion in
`tools/penf_processing_dispatch_probe.py` bereits gesondert. Das dort genannte
Prozessorhandbuch liegt hier nicht vor; deshalb wurde weder eine ungeprüfte
Emulatorkorrektur übernommen noch die modellierte Kennung als native Leistung
ausgegeben. Der nächste Werkzeugschritt ist eine unabhängige Qualifikation der
Instruktionssemantik. Unabhängig davon kann die weitere Bildvorbereitung unter
dem offengelegten Kennungsszenario untersucht werden.

[Sechs Kontextfälle und vier Instruktionsdiagnosen](evidence/grain-context.json).

```sh
python3 -m e120_lab.grain_context \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-context-new.json
```

Zuerst den Auftrag `0xf002` bis zur konkreten Pixelverarbeitungs-/ISP-Grenze
verfolgen: wird die Vorlage skaliert, ausgeschnitten, transponiert oder anders
konvertiert? Danach den Combiner gegen definierte Testsignale untersuchen, um
einen tatsächlichen Stärkeparameter samt Neutralpunkt und Begrenzung zu belegen.
Erst diese beiden Ergebnisse könnten einen getrennten Größen-/Stärkeregler
begründen. Anschließend folgen Cache-Schlüssel, Speicherlebensdauer und die
Einbindung in zusätzliche Profile. Die bisherigen Befunde rechtfertigen noch
keinen Kameratest oder Firmware-Upload.

## Ergänzung: Cache-Akquisition und Referenzgrenzen

Die [Cache-Probe](GRAIN-CACHE.md) führt inzwischen Treffer, Miss bis zum
Builder-Einstieg, volle Belegung, Warten sowie Referenzfreigaben nativ aus.
Vorbereitete Slots bleiben explizite Fixtures; Builder-Completion, echte
Nebenläufigkeit und vollständige letzte Freigabe sind nicht behauptet.

Die [Allokations-Client-Probe](GRAIN-ALLOCATION-CLIENT.md) verfolgt inzwischen
den ersten Quelltextur-Antrag durch den originalen Callback bis vor den
kritischen Abschnitt des Speicher-Backends. Sie liefert noch keinen
erfolgreichen Allokationszeiger; die älteren Modellgrenzen bleiben kenntlich.
