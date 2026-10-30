# E120: begrenzter Mischer-Eingriff mit unverändertem Rücksprungzustand

[Implementierung](grain_detour.py), [Prüfbericht](evidence/grain-detour.json).

Die begrenzte Koeffizientenvariation verwendet jetzt einen **18-Byte-Code-
Block**, der den originalen Hilfsaufruf an seiner bisherigen Adresse belässt.
Damit stimmen in den geprüften Aufrufen sämtliche finalen Register mit dem
Stock-Ergebnis überein, einschließlich MDR. Die älteren
[34-Byte-Versuche](GRAIN-ISOLATED.md) bleiben als historischer Vergleich erhalten.

## Technischer Eingriff

Die originale Dispatch-Tabelle bleibt unverändert. Im ausschließlich im
Host-RAM gehaltenen Main wird bei `0x604acca3` ein Fünf-Byte-Sprung auf den
Emulatorbereich `0x1b000000` eingesetzt. Der neue Code:

1. führt die ursprüngliche sechs Byte lange Immediate-Instruktion aus;
2. setzt den Rohkoeffizienten und das Mischerwort bei Offset 152;
3. springt in den originalen Abschluss `0x604ad1ad`, der die weiteren
   beiden Wörter bei Offset 68 und 112 schreibt.

Der ursprüngliche Helfer `0x604ac945` wird weiterhin von der originalen
Callsite aus aufgerufen. MDR behält dadurch den ursprünglichen Wert
`0x604acca3`. Es wird kein Registerwert durch ein Hostmodell nachträglich
zurechtgesetzt.

Das sechste Byte der überschriebenen Immediate-Instruktion bleibt im Main
unverändert und wird auf dem gepatchten Sprungpfad nicht ausgeführt.
Vor dem Eingriff werden Main-Hash, Dispatch-Eintrag und die ursprünglichen
Instruktionsbytes geprüft. Außer den fünf Sprungbytes bleibt das Main bytegleich.

## Nachweise

- **36 direkte Fälle:** Werte 0, 512 und 1024 über zwölf native Request-
  Szenarien. Request, Kontext, Selektor und alle finalen Register stimmen
  mit Stock überein. Ausschließlich die drei erlaubten Wörter ändern sich,
  sofern Selektor 1 aktiv ist.
- **15 Wiederverwendungsfälle:** Korn- und andere Mischer-/Defaultpfade
  verwenden nacheinander denselben Konfigurationspuffer. Es bleiben keine
  abweichenden Werte außerhalb des jeweils erlaubten Ergebnisses zurück.
- **24 zusammengesetzte Fälle:** Der originale Mischer-Builder und der
  originale Registerdispatcher laufen direkt nacheinander im selben nativen
  Register- und Speicherzustand. Zwischen beiden Aufrufen setzt die Probe
  keine Register zurück. Beide Rücksprungzustände werden mit Stock verglichen.
  Die ausgewählte Registerbank erhält die erwarteten Bytes; die andere
  Bank bleibt unverändert.

Die zusammengesetzten Fälle verwenden die beiden ART-Schlüssel, Request-
Kinds 0/3 und beide modellierten Registerbänke. Der Aufrufer selbst ist ein
explizites Testprogramm. Das ersetzt keine Prüfung aller echten Produktions-
Callsites oder des vollständigen Aufnahmeablaufs.

## Weiterhin offene Bedeutung und Integration

Die Werte 0, 512 und 1024 sind numerische Tests vorhandener Mischerwörter.
Sie werden nicht als „aus“, „halbe Stärke“ oder kalibrierte Kornstärke
bezeichnet. Pixelmischung, Neutralpunkt, Begrenzungen und unabhängige
Korngröße bleiben ungeklärt.

`0x1b000000` ist ausschließlich eine vom Emulator bereitgestellte Adresse.
Ein geeigneter Codeplatz auf der Kamera, Lade-/Overlay-Verhalten und
Profilbindung sind nicht nachgewiesen. Es wird kein Firmwarepaket erzeugt.
Der Versuch ist keine Ladefreigabe und legt die drei gewünschten Profile
noch nicht an. Keine Kamera und kein Datenträger wurden angesprochen.

## Reproduktion

```sh
python3 -m e120_lab.grain_detour \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/grain-detour-new.json
```

Der Bericht enthält Codebytes, Hashes, Byteänderungen und direkte sowie
zusammengesetzte Registerprüfungen. Die
[allgemeinen Offline-Tests](evidence/checks-grain-detour.json) stehen separat.

Die [Platzierungsprobe](GRAIN-PLACEMENT.md) führt den Code inzwischen
zusätzlich in einem begrenzten Abschnitt-3-Kandidaten aus und prüft dessen
native Ladeanforderung. Allgemein ungenutzter Kameraspeicher und eine
physische Ladefreigabe sind auch dort nicht behauptet.
