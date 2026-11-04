# Myset wartet auf eine synchrone Display-Anfrage

Neuester Stand: Die [nativen CPU1/CPU2-Binder](evidence/foreign-cpu-startup.json)
und ihre bedingten Inbox-Schreiber bestehen vier Fälle. Der [Wait-Anschluss](evidence/myset-foreign-binding.json)
übernimmt ausschließlich vier nativ erzeugte CPU1-Konfigurationsbytes, keine
Inbox-FF-Daten. Er endet bei `0x60031f71`, Read32 `0xa1c64b70`, nach270
Original-Wait-Instruktionen. Der laufende Peer-/Inboxzustand bleibt unbekannt;
ohne dessen Lifecycle-/Gatevertrag wird hier nicht weiter modelliert. Kein
Wait-/Core-/Queue-Erfolg wird geliefert, Originalsnapshot unverändert.

Die folgenden Absätze sind die nachvollziehbaren früheren Grenzen.

Stand 4. November 2026: Der [aktuelle Frame](evidence/myset-rpc-frame.json)
bestätigt API, Queue92, Command1b und Payload2 auf dem neuen Live-Core-Pfad.
Der [originale Journalschreiber](evidence/journal-wait-front.json) schreibt
vor dem Wait selbst den Wert02. Zwei unterschiedliche Füllwerte in einem
nur schreibbaren Ausgabebyte liefern dasselbe Ergebnis; Nachbargrenzen bleiben
geschützt. Eine anfängliche Nullbelegung wird nicht benötigt oder behauptet.

Der [verbundene Lauf](evidence/myset-journal-writer.json) erreicht damit
`0x60069606`, ID54, Timeoutffffffff, Rücksprung `0x602ca79a`. Danach läuft der
Wait einmal auf einem [bytegenauen Klon](evidence/myset-journal-lookup.json)
aller 200 Regionen/Register, ohne zusätzliche Objekt-/Zählwerte oder RAM.
50 Originalinstruktionen stoppen bei `0x60031c1d`, Read16 `0x618022d0`:
Taskkopf +16. Der Originalzustand bleibt unverändert; lediglich der Klon-Stack
ändert sich. Der Wait kehrt nicht zurück, Queue und Myset sind nicht fertig.

Der native Task-ID-Schreiber ist im Startloop `0x60032dce..0x60032e27`
jetzt [begrenzt qualifiziert](evidence/task-header-id.json): originaler
CPU0-Binder/Inputprefix, originales ADD28 und der per-Record-Store erzeugen
`0100` aus ROM-Record `0x600396e0`. Der erste Task-Konstruktor wird in dieser
deklarierten Komposition nicht ausgeführt; kein kompletter Taskstart wird
behauptet. Zwei Füllwerte und die nur schreibbare Zwei-Byte-Ausgabe bestehen.

Der [anschließende Klonlauf](evidence/myset-task-id-lookup.json) führt weitere
268 Wait-Instruktionen aus und stoppt bei `0x60031f6b`, Read32 `0x8ff00008`:
Konfigurationsslot der nächsten CPU im Kernel-Gate-/Inboxlauf. Originalzustand
unverändert; Klon-Stack/Gatebytes und Task-ID-Ausgabe ändern sich. Kein Wait-
oder Myset-Return und keine Annahme einer leeren fremden Inbox.

`0x60069598` ist dagegen nur `clr d0; retf` und erzeugt keinen Semaphorzähler;
das vor einem solchen Aufruf geladene d1=1 belegt keinen Initialzähler54.

Die Absätze darunter dokumentieren die früheren Empfänger-/Vorstufenproben.

Der [aktuelle native Vorstufenlauf](evidence/myset-saved-current-rpc.json) hat die
Belichtungsberechnung fünfmal durchlaufen und ihre Semaphore 26 jeweils wieder
freigegeben. Die Kopien berechneter Ausgabedaten werden weiterhin bytegenau
gegen ihre tatsächlichen Quellen geprüft. Der vollständige Myset-Aufruf ist
aber noch nicht zurückgekehrt.

Eine zweite Ausgangsvariante speichert zuerst die aktuellen Einstellungen
über die originale Funktion `0x6029edf2` in Bank 5. Der Save kehrt nach
282.606 nativen Instruktionen zurück; anschließend werden die echten Bankkopien
geprüft. Auch diese registrierte, aus Current erzeugte Bank erreicht dieselbe
Display-Anfrage. Das Problem ist damit nicht allein eine unpassende leere
Testbank. Es wurde keine Kamera- oder dauerhafte Speicheroperation ausgeführt.

Die neue Architekturprüfung hat zwei Voraussetzungen eingeordnet:

1. `0x6059cfaf` ist eine optionale, über `on`/`off` aktivierbare Diagnosekopie.
   Die Originalstores `0x605993b3..0x605993c0` schalten ihre beiden Flags aus.
   Drei inaktive Fälle kehren ohne Zugriff auf Eingabepointer zurück; ein
   aktivierter Fall verlangt echte Daten und stoppt bei deren Fehlen.
2. Der spätere Ereignisfilter benötigt den Take-Marker `0x77`, den die
   Originalstores `0x601c786c..0x601c7874` erzeugen. Es wurde kein beliebiges
   Nullbyte zur Unterdrückung dieses Filters eingesetzt. Der anschließende
   ursprüngliche Settings-Getter läuft im verbundenen Zustand.

[Beleg der Reset-/Gate-Fälle](evidence/exposure-diagnostics.json).
Das sind ausdrücklich begrenzte Initialisierungsszenarien, kein beobachteter
Zustand von Jakob-zetts Kamera und kein kompletter Take-/Belichtungsstart.

## Tatsächliche nächste Abhängigkeit

Die [Frame-Auswertung](evidence/myset-display-rpc.json) prüft Stock-Bytes,
Register und den am Stopp gesicherten Stack. Daraus ergibt sich:

| Feld | Nachweis |
| --- | --- |
| API-Label im Original | `api_disp_Set_Disp_Color_Mode` |
| Aufrufer | `0x602c4ebc`, Callsite `0x602c4f15` |
| Zielkennung | `0x92`, auch im Original-Halbwort `0x60041110` |
| Kommando | `0x1b` |
| Übergabewert | ein Wort mit Wert `2`, vom tatsächlichen Caller-Stack |
| Aktueller Halt | `0x602ca76e`, vor Journalsemaphore 54 |
| Generischer RPC | `0x6006d2da` |
| Senden / Antwort empfangen | `0x60069429` / `0x6006932d` |

Der generische RPC erstellt einen Antwortkanal, sendet ein Paket und wartet
auf eine Antwort. Das ist mehr als ein bloßes Log, und sein Erfolg darf nicht
durch einen erfundenen Null-Rückgabewert ersetzt werden. Wert `2` ist bislang
ein internes Protokollfeld; daraus folgt kein bestimmter Fuji-Look oder
belegter Name eines Kamera-Farbraums.

## Empfänger und Antwortaufbau eingegrenzt

Die [native Empfängerprobe](evidence/display-receiver.json) bestätigt die
Queue-ID-Ladung und Empfangsargumente bei `0x602e3be0`. Die umgebende
Taskschleife beginnt bei `0x602e3b97`; diese Adresse steht auch im Original
bei `0x60039d7c`. Die Probe führt nicht den vollständigen Taskstart aus.

Die Kommandotabelle `0x603c2ca8` führt Kommando `0x1b` über `0x602e43fb`
zum Handler `0x602f3b29`. Zwei Nachbarkommandos nehmen andere Zweige.
Der Handler wurde separat in vier Szenarien ausgeführt: Display inaktiv,
Modus 1 aktiv und Modus 2 aktiv mit beiden Format-Zweigen. Seine Original-
Registerschreibfolge verwendet vier Wörter ab `0x9c000288` und zwei
Update-Steuerwörter. Diese Adressen sind im Versuch ausdrücklich Ersatz-RAM,
keine echten Hardwarezugriffe. Unbeteiligte Steuerbits bleiben erhalten.

Der native Antwortaufbau erzeugt bei vorgegebenem Dispatcherstatus null
ein 12-Byte-Paket an den übergebenen Reply-Token. Ein fehlender Token löst
keinen Send-Aufruf aus. Die Probe stoppt vor dem Send-Dienst: Es wurde keine
Antwort an den ursprünglichen Myset-Aufrufer zugestellt. Task-Vorfilter,
Transport und tatsächlicher Displayzustand bleiben unqualifiziert.

## Nächste Integrationsentscheidung

Die bereits identifizierte Sender-/Empfängerkette in einem gemeinsamen
Zustand verbinden und ihre Vorbedingungen, Paketlebensdauer sowie Antwort-
und Fehlerfolge prüfen. Originalhandler und Antwortaufbau sind dafür vorhanden;
die Transportgrenze darf nicht als bereits geschlossen gelten. Erst diese Folge erlaubt, den
äußeren Myset-Abschluss und danach die eigene Rezeptaktivierung zu prüfen.

Die neue Stelle begründet keine weitere pauschale RAM-Initialisierung. Ein
weiterer Lauf muss die Nachrichtenübergabe und Antwortfrage klären. Der
vorhandene private Startaufruf ist separat geprüft; er ist noch nicht an diesen
Ereignisablauf angeschlossen. Keine Kameraaktion, kein Flash und kein fertiger
Myset-Preset-Hack werden behauptet.
