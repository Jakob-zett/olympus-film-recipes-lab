# E120: aktuelle Records, Zwischenzustände und temporäre Werte

Die [registrierte Edit-Fortsetzung](REGISTERED-EDIT.md) ergänzt inzwischen
Callback-/Regelregistrierung und die native Aktualisierung von Current und
LIVE bis vor die Abhängigkeitsphase. Der vollständige Edit bleibt ungeprüft.

[Probe](current_settings.py), [Ergebnisse](evidence/current-settings.json).
Keine Kamera, gespeicherten Benutzerdaten oder dauerhaften Schreibvorgänge.

## Record-Zugriff ohne Getter-Stubs

Der originale Parser verarbeitet den Stock-Record-Suffix ab `0x600fb950`
zweimal: einmal mit ROM-Payload-Zeigern und einmal mit einem bereitgestellten
RAM-Nutzdatenbereich. Beide Verzeichnisse müssen dieselben 602 Record-IDs und
Längen enthalten. Exakte ROM-Standardbytes werden anschließend in die nativ
zugewiesenen RAM-Bereiche kopiert. Das ist eine begrenzte Initialisierungsfixture,
kein vollständiger Kamerastart oder Abbild gespeicherter Einstellungen.

CPU 0, primäres Verzeichnis, leere Zeigercaches und der anfängliche Schreib-
Inhibit-Wert sind explizite Szenarien. Getter `0x602cb5f2`, Setter
`0x602cb645`, Record-Zugriff und Zeigercache laufen danach nativ.

Sechs Schreib-/Leseprüfungen ändern ausschließlich die jeweilige Zielzelle
für Settings 111 und 897. Der komplette übrige Nutzdatenbereich bleibt gleich,
einschließlich ACTIVE-, LIVE- und Saved-Bank-Records. **Ein direkter Current-
Setter ist damit noch kein Save oder vollständiger Menü-Edit.**

## Zusammengesetzter Modus und Zwischenzustand

Der originale Compound-Getter `0x6029c442` liest nun echte Testrecords;
Scalar-Getter und Scratch-Zeiger werden nicht mehr durch Rückgabemodelle ersetzt.
Die Paare `(2,0)` und `(5,1)` ergeben nativ die öffentlichen Werte 1 und 3.

Zwischen getrennten Writes lässt sich jedoch das Paar `(5,0)` erzeugen und
als öffentlicher Wert 27 zurücklesen. Erst das zweite Write ergibt wieder die
kanonische Auswahl 3. Diese Beobachtung betrifft direkte Low-Level-Writes;
der registrierte Menü-/Callback-Weg könnte solche Zwischenzustände verhindern
und wurde hier nicht ausgeführt. Eine Erweiterung darf seine Synchronisierung
nicht durch zwei unkoordinierte Scalar-Writes ersetzen.

Der Schalter bei `0x61874628` verhindert im getesteten Wert-1-Szenario ein
Current-Write vollständig. Er wird daraus nicht als allgemeiner Mutex oder
vollständiger Transaktionsschutz interpretiert.

## Lebensdauer des Rückgabepuffers

Der native Getter verwendet einen Ring aus 20 temporären 64-Byte-Buffern.
21 Aufrufe bestätigen die Wiederverwendung des ersten Zeigers: Seine Inhalte
ändern sich auf die spätere Auswahl. Eine vorher angelegte Host-Bytekopie
bleibt gleich. Das ist kein ausgeführter Kamera-Aufnahmesnapshot, aber ein
konkreter Grund, bei einer Erweiterung kopierte Parameter statt eines dauerhaft
aufbewahrten Getter-Zeigers zu verwenden.

Offen bleiben registrierte Edit-Callbacks, Abhängigkeitsregeln, ACTIVE/LIVE-
Übernahme, Aufnahmesnapshots, Migration und getrennte neue Profil-Records.

```sh
python3 -m e120_lab.current_settings \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/current-settings-new.json
```
