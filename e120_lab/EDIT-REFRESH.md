# E120: Moduswechsel erreicht die native Parameter-Aktualisierung

[Probe](edit_refresh.py), [zusätzliche Initialisierer](runtime_catalog.py),
[nativer Prüfbericht](evidence/edit-refresh.json).

## Nachweisbarer Fortschritt

Vier unabhängige Offline-Fixtures kombinieren die öffentlichen Moduswerte 1 und 3
mit beiden zuvor untersuchten Zuständen des Query-Bits 9. Die originalen
Abhängigkeitsfunktionen laufen bis zum registrierten Post-Edit-Callback
`0x602a0cd6`. Current- und LIVE-Records enthalten dort jeweils das vollständige
Paar `(2, 0)` bzw. `(5, 1)`. ACTIVE- und gespeicherte Bankdaten bleiben bis zur
neuen Prüfgrenze unverändert.

Der Callback ruft `0x602a3dff` auf. Dessen originaler Helfer `0x602a38c1`
stellt auf dem Stack einen Block aus **19 32-Bit-Werten** zusammen. Die Probe
prüft den Rücklauf dieses Helfers bei `0x602a3e09` sowie den ersten Dispatch
bei `0x6029d868`: Kontext 0, Kanal 2, Property 8, Wert 0. Die restlichen
Zuweisungen werden damit ausdrücklich noch nicht als ausgeführt behauptet.

Die Reihenfolge im Quellblock ist:
`8, 7, 59, 130, 131, 105, 967, 307, 362, 394, 395, 396, 424, 425, 593, 594, 666, 667, 397`.
Die Dispatch-Reihenfolge zieht Property 307 vor Property 130. In den geprüften
Stock-/Reset-Fixtures ist der Wert für Property 105 gleich 1 und jeder andere
Wert gleich 0. Das sind interne Property-IDs und vorbereitete Standardwerte,
**keine benannten Fuji-Regler, fertigen Rezepte oder visuellen Ergebnisse**.

## Initialisierung aus dem Originalcode

- `0x60548ae2` baut fünf leere Software-Listen samt Zeigerfeld auf.
  `0x6054915a` setzt den 52-Byte-Statusblock bei `0xa1c4678c` zurück.
  Die Prüfung beginnt mit `0xa5`-Bytes und kontrolliert die nativen Ergebnisse.
  Es werden keine Karteninhalte geladen und keine physischen Dateien gelöscht.
- `0x6029d4f8` setzt das Kontrollwort bei `0x6186298e` auf 1.
  `0x6029d745` initialisiert zwei 76-Byte-Edit-Kontexte mit ihren Indexfeldern.
  Diese Aufrufe stehen auch im MCON-Initialisierer bei `0x6029ba20` und
  `0x6029ba25`; der gesamte MCON-Start wurde nicht ausgeführt.
- Der originale Abschnitt `0x602cb509..0x602cb5d4` löscht sechs
  Pointer-Caches mit 1028, 19, 23, 22, 120 und 263 Einträgen und bindet
  die drei Bankzeiger über den nativen Record-Lookup. Der Test beginnt auch
  hier mit nichtnulligen Bytes und prüft sämtliche Zielbereiche.
  Er stoppt **vor** dem Aufrufpfad für Kommando 3505. Die Aktivierung des
  Caches bleibt eine explizite Testvorgabe; der unvollständige Initialisierer-
  Stack wird vor Beginn der eigentlichen Edit-Probe verworfen.

Keine Funktion liefert einen künstlichen Erfolgswert. Die originalen
Instructions laufen im geprüften Emulator; unbekannte Speicherfelder bleiben
ungemappt. Hardware-/Thread-Ereignisse und die Kohärenz eines vollständigen
Kamerastarts werden dadurch nicht nachgewiesen.

## Neue offene Grenze

Die [anschließende Diagnoseprobe](EDIT-TRACE.md) identifiziert diesen Zustand
als `itrace` und verfolgt die Übergabe bis zum benötigten OS-Thread-Kontext.
Die folgenden Angaben halten die damalige Grenze fest.

Die erste Parameter-Übergabe hält bei `0x60509b3f`: Die Firmware liest ein
Halbwort aus `0xa1c286f4`. Der angrenzende Code prüft einen Steuerzustand und
ein weiteres Halbwort bei `0xa1c286f6`; dessen tatsächliche Initialisierung und
Bedeutung im Gesamtstart sind noch nicht qualifiziert. Diese Felder werden
nicht pauschal mit Null befüllt.

**Der Parameter-Refresh und der öffentliche Setter sind noch nicht vollständig
zurückgekehrt.** Auswahl neuer Menüeinträge, drei isolierte zusätzliche Profile,
nichtflüchtige Speicherung und eine Bildwirkung bleiben offen. Diese Probe
exportiert keine Firmware und spricht keine Kamera an.

## Reproduktion

```sh
python3 -m e120_lab.edit_refresh \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/edit-refresh-new.json
```

Der Bericht prüft die genaue Originalfirmware, führt vier native Fälle aus und
hält die Hashes seiner Quellen und des Emulators fest. Ein vorhandener
Berichtspfad wird nicht überschrieben. Die allgemeinen Offline-Tests stehen
separat in [checks-edit-refresh.json](evidence/checks-edit-refresh.json).
