# Myset wartet auf eine synchrone Display-Anfrage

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
