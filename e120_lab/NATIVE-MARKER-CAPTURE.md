# E120: kleiner Verweis von der Veröffentlichung bis zum Bildauftrag

Stand: 1. November 2026. [Implementierung](native_marker_capture.py),
[Maschinencode](asm/native_marker_capture.s),
[bestandener nativer Bericht](evidence/native-marker-capture.json).

Die kleine Alternative verbindet jetzt originale Commit-Ausführung, markierte
Aufnahme und originalen Bildauftrag in einem gemeinsamen Laborzustand. Alte,
neue und wiederverwendete Aufnahmebesitzer behalten die erwartete Kennung.
Die anschließende [Verbraucherprobe](NATIVE-MARKER-RECIPES.md) verwendet diese
Kennung inzwischen für zwei feste HSL-/Ton-/WB-/Korn-Definitionen. Der hier
dokumentierte Transporttest bleibt bewusst ohne solche Verbraucheränderungen.

## Speicher und Anschlüsse

| Bestandteil | Umfang und Rolle |
|---|---|
| Commit-Zusatz | 80 Codebytes; liest ACTIVE 931/Part 1 nach originalem Commit |
| Veröffentlichter Wert | Vier eigene Laborbytes; neutral oder Verweis 1–3 |
| Aufnahmetabelle | 116 eigene Laborbytes: 29 Wörter, Index 0 unbenutzt |
| Aufnahme-/Job-Zusatz | 367 Codebytes; Erfassung, Suche, Freigabe und Jobkopie |
| Allokationszusatz | Bereits geprüfte 57 Codebytes; erweitert originalen Job um 32 Bytes |
| Job-Verweis | Vier Bytes ab Job +14888; weitere 28 Erweiterungsbytes bleiben null |

Zusammen 504 Codebytes für diese Transportfunktionen. Das ist **keine Größe
eines fertigen Presethacks**: Definitionen, Verbraucher, Start und physische
Platzierung fehlen. Es werden keine zusätzlichen Rezept-Heapblöcke angelegt.
Die zwei ursprünglichen Job-/Companion-Allokationen bleiben erforderlich.

1. `0x602cbfc1`: Der bereits geprüfte Commit-Zusatz veröffentlicht die Kennung.
2. `0x6022e17a`: Originale Metadatenallokation löscht den eigenen Tabellenwert.
3. `0x60237db8`: Am originalen Picture-Mode-Record-Lesen wird die Kennung für
   die exakt zugeordnete, gültige native Metadatenadresse einmal erfasst.
4. `0x604f2db5`: Am originalen Converter-Prepare-Call wird der erfasste Wert
   in die Job-Erweiterung kopiert; Original-Prepare läuft anschließend.
5. `0x6022e754`: Die originale vollständige Metadatenfreigabe löscht die eigene
   Zeile. Die bereits kopierte Jobkennung ist davon unabhängig.

Null bedeutet in der Aufnahmetabelle „noch nicht erfasst“. Der markierte
Neutralwert unterscheidet sich davon. Eine während Write-Inhibit erfasste
Aufnahme bleibt ausdrücklich neutral, auch wenn die Sperre später endet.
Das ist eine begrenzte Fehlerregel, kein Nachweis atomarer UI-/Aufnahmewechsel.

## Verbundene bestandene Fälle

- Kennung A über native Setter/Snapshot/Commit veröffentlichen, Aufnahme A
  erfassen und in einen original konstruierten Job übernehmen.
- B veröffentlichen und Aufnahme B erfassen. Erneuter Aufruf des A-Produzenten
  und Verarbeitung von A übernehmen weiterhin A.
- Partielle originale Bildressourcenbereinigung behält B samt dessen Kennung.
- Vollständige Freigabe von A löscht dessen Tabellenwert; ein weiterer interner
  Original-Prepare behält die bereits in den Job kopierte A-Kennung.
- Native Wiederverwendung derselben Handle-/Metadatenadresse beginnt mit null
  und erfasst C. Das lebende B und die ältere Jobkopie A bleiben unverändert.
- Weitere Converter-Aufrufe übernehmen B, C und neutral auch bei unverändertem
  gewöhnlichem Picture Mode. Wiederholter interner Prepare kopiert nichts neu.
- Ein noch nicht erfasster Aufnahmebesitzer liefert neutral an den Job; die
  Aufnahmetabelle wird dadurch nicht vorzeitig eingefroren.
- Freigegebene und künstlich mehrdeutige Metadatenidentität werden abgelehnt.
- Ein widersprüchlicher Kontext-/Job-Zeiger ergibt `0x9ec2`, ohne Job oder
  Companion zu verändern.
- Originaler Destroy gibt Companion und Job frei. Erneutes Konstruieren an
  derselben Jobadresse beginnt mit leerem Anhang. Abschließende Metadaten-
  freigaben stellen Originalpool und eigene Tabelle wieder her.

Die originalen Producer-Ausschnitte werden gegen unveränderten Code verglichen:
Register stimmen überein, in den Originalmetadaten ändert sich ausschließlich
das ursprüngliche Picture-Mode-Byte. Bei jedem positiven Converter-Prepare-
Vergleich stimmen sämtliche ursprünglichen Job-/Companion-Bytes und der äußere
Kontext mit Stock überein. Nur der eigene Vier-Byte-Anhang kommt hinzu.

## Genaue Grenzen

Die originalen Metadaten-Allokations-/Freigabefunktionen laufen mit den
vorhandenen, eng geprüften Semaphore-/Speicher-Ausschlussmodellen. Der Host
stellt die vom Original ausgewählten Speicherbereiche bereit. Konstruktor,
Prepare und Destruktor laufen mit expliziten Ergebnissen der zwei Heap-
Allokationen. Das ist keine nachgewiesene physische Speicherverwaltung.

Vom Metadatenproduzenten laufen weiterhin zwei getrennte Ausschnitte:
Handle-Lookup und Picture-Mode-Erfassung. Sein Mittelteil sowie der tatsächliche
Aufnahmetrigger laufen nicht. Auch der Parameterkonverter vor seinem Prepare-
Call ist eine erklärte Eingabegrenze. Alle Bilder benutzen denselben normalen
Raw-Modus 3; kein Korncache und kein ISP-/JPEG-Erfolg werden simuliert.

Der Besitzer muss bis zur Übertragung in den Job leben. Ein **nach Wiederverwendung**
erneut verwendeter alter Zeiger ist durch Adressvergleich allein nicht von
einem neuen Besitzer unterscheidbar; gültige native Lebensdauer bleibt daher
Voraussetzung. Cache-/Uncached-Aliase, andere Aufnahme-Pools, Nebenläufigkeit
und Inter-CPU-Zugriffe sind noch nicht qualifiziert.

Auch ACTIVE 931/Part 1 bleibt ein Kandidat ohne Freigabe seines semantischen
Speicherbesitzes. Native Start-/Refresh-Anschlüsse, dauerhaftes Myset-Reload,
physische Platzierung und Recovery fehlen. Keine Kamera wird angesprochen;
kein modifiziertes Firmwareimage wird exportiert.

## Nächste begrenzte Integration

Diese erste Integration ist inzwischen als [begrenzte native Probe](NATIVE-MARKER-RECIPES.md)
bestanden. Die folgenden Anforderungen erklären ihre Abnahme; weiter offene
Kamera-/Auslöse-/Speichergates sind dort zusammengefasst.

Zwei unveränderliche Testdefinitionen mit unterschiedlichen HSL-, Ton-, WB-
und Kornwerten an denselben Bildverweis anschließen. Bereits geprüfte native
Verbraucher verwenden, keine zweite Bank-/History-/Rezept-Heapverwaltung bauen.

Die Kornentscheidung muss **vor dem Originalkonstruktor** feststehen:
Job +14888 erst beim späteren Prepare zu befüllen reicht dafür nicht. Der
frühere [Aufrufweg-Nachweis](CAPTURE-ORDER.md) bleibt maßgeblich. Zusätzlich
müssen Markerwechsel und Rückkehr zu neutral die nativen Verarbeitungscaches
korrekt behandeln. Ein geänderter Anhang allein bewirkt das nicht.

Abnahme der nächsten Probe: A/B und neutral erreichen die tatsächlichen
Konfigurationsverbraucher desselben Bildauftrags, einschließlich der frühen
Korn-Auswahl und erneuter Verarbeitung. Sichtbare Fuji-Ähnlichkeit bleibt bis
zu echten Bildern unbewiesen.

```sh
PYTHONPATH=. python3 -m e120_lab.native_marker_capture \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-native-marker-capture
```
