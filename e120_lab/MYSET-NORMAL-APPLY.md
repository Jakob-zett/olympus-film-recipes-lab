# Normaler Myset-Abruf: tatsächlichen vorherigen Bankwert erhalten

Der bisherige Aktion-0-Guard erwartete `key-52` als Property 41. Der Original-
Core `0x602992e7` liest diese Property jedoch vor der Anwendung und stellt sie
anschließend wieder her. Bei vorheriger Bank 6 und Zielbank 2 bleibt daher
Property 41 = 6. Die feste Formel war falsch.

Der späte Adapter ruft für Aktion 0 jetzt einen separaten Normal-Apply-Wrapper
auf. Nur der bekannte virtuelle Empfänger `0x60b9483c` ist zugelassen. Der
Wrapper liest den tatsächlichen vorherigen Wert über `0x602cb5f2` und ruft den
originalen Core mit seinem C0/20-Rahmen auf. So wird dessen echte Inhibit-
Ablehnung 1 sichtbar, bevor ein diagnostischer Wrapper sie verbergen kann.

Bei Inhibit bleibt die private Transaktion pending. Ein Cancel wäre hier
unbegründet, weil die frühe Originalvorstufe bereits Einstellungen verändert
haben kann. Vor einer privaten Veröffentlichung müssen der vorherige Bankwert
erhalten und alle 2056 Wörter des dichten Zielbankblocks geladen sein. Andere
unbestätigte Ausgänge bleiben im Fehler-/Pending-Zustand.

## Nachweis

[Native Probe](evidence/myset-normal-apply.json),
[Regression](evidence/checks-normal-apply.json).

- Echte Original-Inhibit-Ablehnung nach Eintritt in den normalen Core; keine
  private Veröffentlichung und keine verlorene vorherige Auswahl.
- Original-Prefix liest Bank 6 und löst Key 54 zu Zielbank 2 auf.
- Originale Bank-2-Kopie wird ausgeführt.
- Bedingter Original-Tail stellt tatsächlich Property 41 = 6 wieder her und
  aktualisiert den normalen Slotmarker. Der frühere Guard hätte dies abgewiesen.
- Private Veröffentlichung und Aufnahme B stimmen bytegenau mit ihrer
  Rezeptdefinition überein; die ältere Aufnahme A bleibt auch nach Stop erhalten.

Der positive Pfad überspringt den unqualifizierten Body `0x6029ed00` und setzt
an dessen Original-Returnstelle fort. Das ist ausdrücklich eine bedingte
Fortsetzung, kein ausgeführter vollständiger Original-Myset-Abruf. Ebenso ist
das frühe erfolgreiche Handoff eine Testvorbedingung. Dichter Bankvergleich
ersetzt keine vollständige Prüfung aller wirksamen Current-Properties oder der
Belichtungs-/Bildverarbeitung. Kein Kamera- oder Firmware-Schreibzugriff.

```sh
PYTHONPATH=. python3 -m e120_lab.myset_normal_probe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json \
  --out generated/new-normal-apply
```
