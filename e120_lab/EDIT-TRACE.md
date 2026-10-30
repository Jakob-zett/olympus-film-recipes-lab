# E120: Diagnosezustand geklärt, Übergabe bis zur Betriebssystemgrenze

[Probe](edit_trace.py), [native Diagnose-/Reset-Aufrufe](trace_control.py),
[Prüfbericht](evidence/edit-trace.json).

Die offene Leseadresse aus der [vorigen Refresh-Probe](EDIT-REFRESH.md) gehört
zur internen **`itrace`-Diagnosefunktion**. Sie ist kein neu erschlossener
Bildlook-Regler.

## Herkunft und Verhalten

Die Originaltabelle bei `0x60617034` enthält 15 Kommandos, darunter `print`,
`trace`, `btrace` und `itrace`. Der `itrace`-Eintrag bei `0x60617064` bindet
`0x60509cd7`; dieser ruft bei `0x60509d0f` den Setter `0x60509ad2` auf.
Der Setter schreibt zwei Halbwerte nach `0xa1c286f4` und `0xa1c286f6`:

- Aktivierung: Die unteren 16 Bits werden zu 0 oder 1 normalisiert.
- Filter: Die unteren 16 Bits werden auf maximal 2 begrenzt.
- Abfrage `0x60509b3f`: Nur bei aktiver Diagnose liefert sie 1, wenn der
  angefragte Wert dem Filter entspricht oder der Filter 2 ist.

Acht Setter-Szenarien mit jeweils fünf Abfragen ergeben **40 native
Abfrageprüfungen**. Dazu gehören deaktiviert/aktiv, Filter 0/1/2,
Begrenzung oberhalb 2 und die Abschneidung auf 16 Bits. Das ist eine
explizite Testmatrix, keine Behauptung über den Einschaltzustand einer Kamera.

## Sechs Edit-Fortsetzungen

Zwei Modus-/Query-Bit-Kombinationen werden mit drei Diagnosezuständen geprüft:

| Diagnosezustand | Beobachtetes Verhalten |
|---|---|
| aus, Filter 2 | Übergabe erreicht den OS-Warteaufruf für Semaphor 100 |
| an, Filter 1 | Der abgefragte Wert 2 wird nicht protokolliert; derselbe Warteaufruf wird erreicht |
| an, Filter 2 | Diagnosepfad benötigt zuvor den noch fehlenden Thread-Kontext |

Vor den Edit-Fortsetzungen läuft zusätzlich `0x6050b656`. Dieser native
Reset-Aufruf, auch bei `0x6050ac2b` vorhanden, setzt die sechs Kontrollbytes
bei `0xa1c2b048` zurück. Die beiden Modus-Fixtures beginnen dabei mit `0xa5`
bzw. `0x5a`. Alle sechs Ergebnisbytes müssen anschließend null sein. Weitere
Objekte des Managers oder ein vollständiger Systemstart werden dadurch nicht
initialisiert.

## Konkrete neue Grenze

Die [nachfolgende Variante](EDIT-ROUNDTRIP.md) verwendet ausschließlich für
geprüfte Wait/Release-Paare ein explizites Sperrmodell. Die hier dokumentierte
strengere Variante ohne Modell bleibt unverändert bestehen.

Der nicht protokollierte Pfad kommt aus dem in der Firmware benannten
`rec_mem.c`. Er ruft über `0x604fa15c` und `0x604fb86b` die originale
Funktion `0x60069606` mit ID **100** und Warteargument `0xffffffff` auf.
Die dort referenzierten Diagnosezeichenketten nennen `SemaphoreWait`.
Die Probe erfasst die Parameter und lässt dann den Originalcode weiterlaufen;
sie liefert **keinen künstlichen Erfolg für den Warteaufruf**.

Dieser Originalcode stoppt bei `0x6003921e` am Zugriff auf `0x8ff00004`,
den Kern-0-Eintrag einer Konfigurations-/Kontextzeigertabelle. Bei aktiver,
passender Diagnose stoppt die Kontextabfrage bereits bei `0x60031bec`
an derselben Adresse. Die unbekannte Zeigertabelle bleibt ungemappt.

Current-Moduspaare bleiben `(2, 0)` bzw. `(5, 1)`; ACTIVE- und gespeicherte
Bankdaten bleiben unverändert. **Parameter-Refresh und öffentlicher Setter
sind weiterhin nicht abgeschlossen.** Ein vollständiger Moduswechsel, drei
zusätzliche Profile, nichtflüchtige Speicherung oder eine JPEG-Wirkung werden
nicht behauptet. Kein Kamerazugriff und kein Firmwareexport.

Der nächste Arbeitsschritt ist die Qualifikation des benötigten
Betriebssystem-/Speicherverwaltungszustands. Ein begrenztes Modell für
gegenseitigen Ausschluss wäre nur als ausdrücklich modellierte Variante
zulässig; es dürfte nicht als native Synchronisation oder Kamerasicherheit
ausgegeben werden.

## Reproduktion

```sh
python3 -m e120_lab.edit_trace \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/edit-trace-new.json
```

Die Probe prüft die genaue Stock-Firmware, führt 40 Diagnoseabfragen und sechs
Edit-Fortsetzungen aus und hält Quell-/Emulator-Hashes fest. Die ergänzenden
[allgemeinen Offline-Tests](evidence/checks-edit-trace.json) sind separat von
diesen nativen Ausführungen ausgewiesen.
