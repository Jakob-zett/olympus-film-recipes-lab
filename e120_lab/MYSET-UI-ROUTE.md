# Myset: UI-Modus, Vorstufe und Steuerkommando auseinanderhalten

[`myset_ui_route.py`](myset_ui_route.py), [native Teilprüfungen](evidence/myset-ui-route.json).
Die folgenden Befunde ergänzen die bisherige Core-Recall-Probe. Sie sind kein
vollständiger UI-Abruf und installieren noch keinen eigenen Myset-Hook.

## Drei verschiedene Kennungen

| Ebene | Myset 1 | Myset 2 | Myset 3 | Myset 4 |
| --- | ---: | ---: | ---: | ---: |
| UI-Index für getCustomState | 0 | 1 | 2 | 3 |
| UI-Modus für changeMode | 15 | 16 | 17 | 18 |
| MCON/Core-Kennung | 53 | 54 | 55 | 56 |

Der Originalmapper `0x60679149` verwendet die Tabelle bei `0x60a9f124`.
25 native Fälle prüfen alle Tabellenwerte sowie unbekannte Eingaben. Der
Backend-Einstieg `0x6071af7a` weist UI-Modus 0 mit `0xf0000001` ab. Er ist
also nicht mit dem früher untersuchten Core-Shortcut-Rückkehrwert 0 identisch.

`getCustomState` führt über `0x6071b297`, `0x6071b48b` und `0x6071bcb2` zu den
Registrierungsproperties 1500..1503. In 15 nativen Fällen gilt ausschließlich
Wert 1 als registriert; 0 und 2 sowie ungültige Indizes ergeben falsch.
Das ist eine Prüfung des Verfügbarkeitsprädikats, kein Anlegen von Mysets und
keine Aussage über Jakob-zetts tatsächliche gespeicherte Kamerabänke.

## Ein Null-Rücklauf kann eine Ablehnung verbergen

Der UI-Backendpfad `0x6071af7a` übersetzt zuerst den Modus und ruft
`0x6071b121` auf. Dieser Helfer speichert die Core-Kennung im Implementierungs-
objekt bei +20 und ruft **`0x602991f1`** auf. Dieser Core benutzt wiederum
`0x6029ec2d`, also einen anderen Pfad als die bisher verfolgten direkten
Myset-/Shortcut-Aufrufe `0x602992e7` und `0x60299225`.

Vier native Gegenproben setzen die originale Schreibsperre. Der wirkliche
Core-Aufruf kehrt mit Status 1 zurück. Der Helfer erzeugt dann seine Diagnose
`changeModeConflict mcon_if_camera_set fail` und gibt anschließend trotzdem
0 zurück. Nur die Textausgabe an genau diesem Diagnoseaufruf wird im Test
ausgelassen; die zugrunde liegende Ablehnung wird nicht simuliert.

Weder der gespeicherte Wunschmodus bei +20 noch allein dieser Helferrücklauf
darf daher die private Rezeptveröffentlichung auslösen.

## Die Vorstufe verändert bereits die Einstellungen

Die [durchgehende Vorstufenprobe](evidence/myset-ui-prestage.json) führt
`0x602991f1` mit Kennung 53 aus. Pending-Masken und sechs zusätzliche Statusbytes
werden durch originale Initialisierungsfunktionen erzeugt; der Take-Zustand
bleibt ausdrücklich auf den vorher geprüften Resetwert beschränkt.

Der Pfad `0x6029ec2d` → `0x6029e901` sichert zunächst den bisherigen Zustand in
Bank 0, lädt Bank 0 und danach Bank 5. Jede Originalkopie wird einschließlich
unverändertem Restbereich bytegenau geprüft. Die Benutzerbänke 1..8 bleiben
unverändert. Im Labor wechseln Current[26] von 2 auf 3, Current[41] von 0 auf 5
und der Bildmodus Current[111] von 3 auf 2. Erst danach stoppt die Ausführung
vor der Belichtungs-Neuberechnung `0x605b3285`.

Damit ist bereits vor dem späteren Steuerkommando ein veränderter Bildzustand
belegt. Ein Abbruch nach dieser Grenze darf nicht einfach als unveränderte
Olympus-Einstellung ausgegeben werden. Die private Prepare/Cancel-API allein
setzt solche ursprünglichen Kameraänderungen nicht zurück. Die vollständige
Belichtungs-Neuberechnung und die Rückkehr des Cores sind noch nicht geprüft.

Die [erweiterte Belichtungsprobe](EXPOSURE-STATE.md) führt inzwischen über
diese Eintrittsgrenze hinaus: mit originaler Initialisierung und explizitem
Sperrmodell bis zum noch nicht gelieferten Nachrichtenfeld `0x618aa1a4`.
Auch dieser Lauf erreicht noch keinen vollständigen Abruf.

## Kommando 0x4018 und spätere Verarbeitung

Nach der Vorstufe baut der Backendpfad ein 32-Byte-Kommando durch den Original-
konstruktor `0x6067da84`. Die native Byteprüfung bestätigt VTable
`0x60aafc60`, Typ `0x4018` und Rückmeldezeiger bei +28. Es enthält keinen
entsprechend gesetzten Myset-Moduswert; der Wunschmodus liegt separat im Manager.

Ein ursprünglicher Empfängerausschnitt bei `0x608e370c` erkennt dieses Kommando
über seine echte virtuelle Typprüfung und erreicht `0x608ebe05` mit Typ
`0x4018`, Status 0, Service- und Rückmeldezeiger. Die benachbarte echte
Kommandoklasse `0x4019` wird von diesem Zweig nicht akzeptiert.

Die Antwortfunktion selbst wird nicht ausgeführt oder als erfolgreich modelliert.
Ein **separater**, ausdrücklich an ihre Rückkehr geknüpfter Ausschnitt zeigt,
dass danach noch `0x607c0614` aufgerufen wird. Diese Folgearbeit darf nicht
mit einer bereits vollständig angewendeten Kameraeinstellung gleichgesetzt
werden. Eventzustellung, tatsächliches Aufwecken des Wartenden und vollständiger
Zustandsübergang bleiben offen.

## Weitere konkrete Spuren

- Fassade `0x606f14c3` delegiert changeMode an `0x6071af7a` und reicht dessen
  Status nach Trace-Aufrufen weiter.
- Die tieferen Load-Custom-Wrapper liegen in der VTable `0x60b9483c` an
  +48/+52/+56 und rufen die direkten MCON-Myset-/Shortcut-Routinen auf.
- Der Aufruf `0x6077cd34` wird über Wrapper `0x6077d3b6` erreicht. Dieser liegt
  in der VTable `0x60b2629c` an +48. Die Verbindung des gesamten UI-Zustands-
  wechsels zu diesem späteren Aufruf ist noch zu qualifizieren.

Neun native Gegenproben führen `0x6077cd34` mit gesetzter Original-Schreibsperre
aus. Aktion 0 ruft den normalen Core; Aktion 1 ruft den Shortcut-Core nur bei
vorherigem Flag 0; Aktion 2 ruft die Rückkehr nur bei vorherigem Flag 1 auf.
Bei bereits aktivem Flag überspringt Aktion 1 den Core auch für die anderen
Kennungen 54..56. Die tatsächlich aufgerufenen Cores lehnen mit Status 1 ab;
dennoch setzt beziehungsweise löscht der Wrapper sein Flag `0x615e3c70`.
Auch dieses Flag ist folglich kein Nachweis eines erfolgreichen Abrufs.
Nur die Diagnoseausgabe wird ausgelassen, nicht der originale Core oder sein
Fehler. Die Gegenproben bilden keine erfolgreiche Tastendruckfolge ab.

## Konsequenz

Die Integrationsstelle muss den tatsächlichen Settings-Vorgang und seine
Fehler kennen. Ein Hook lediglich auf UI-ID, frühem Wunschmodus, protokolliertem
Nullstatus oder einer Kommandoantwort wäre unzureichend. Prepare/Finish und
die Capture-Sperre sind vorhanden; ihre korrekte Ereignisbindung bleibt offen.
Für die Integration sind sowohl die frühe Mutation als auch der spätere
Load-/Restore-Pfad zu berücksichtigen. Insbesondere muss ein Fehler nach der
frühen Mutation entweder den Originalzustand nachweislich wiederherstellen
oder den gemeinsamen Zustand als fehlgeschlagen behandeln. Ein Hook nur am
späten Shortcut-Core verpasst bereits aktive Shortcut-Wechsel.

```sh
PYTHONPATH=. python3 -m e120_lab.myset_ui_route \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-myset-ui-route.json

PYTHONPATH=. python3 -m e120_lab.myset_ui_route --prestage --core-key 53 \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-myset-ui-prestage.json
```

Kein Kamera-, Dateisystem- oder Firmware-Update-Zugriff.
