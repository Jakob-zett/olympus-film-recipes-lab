# E120: vorhandene Picture-Mode-Werte als Rezeptplätze

Stand: 2. November 2026. Experimenteller Zweig `experiment/e120-oem-mode-reuse`.
Der frühere Ansatz bleibt auf `experiment/e120-native-preset-marker` bei `9c6ae3f`
erhalten. Kein Kamerazugriff und kein exportiertes Update.

**Befund:** Die Zuordnung funktioniert ohne ACTIVE 931/Part 1, ohne zusätzlichen
Commit-Hook, ohne globale Veröffentlichung und ohne private Aufnahmetabelle.
Der Originalcode speichert den gewählten Bildmodus und schreibt ihn bei der
Aufnahme in die bildbezogenen Metadaten. Unsere Erweiterung liest ihn dort.
[Native Probe](oem_mode_recipe_probe.py) · [Ergebnis](evidence/oem-mode-recipes.json).

**Preis dieser Variante:** Die beiden gewählten Picture Modes erhalten den
neuen Look auch bei direkter Auswahl außerhalb eines Mysets. Wenn Myset 4
einen dieser Modi verwendet, ändert sich auch dessen Bildwirkung. Seine
gespeicherten Bankdaten werden im Test nicht geändert. Das ist **keine**
Garantie unveränderter Wirkung von Myset 4. Die endgültigen Spender-Modi sind
nicht gewählt; öffentliche Werte 1/5 und Rohwerte 2/4 sind Laborzeugen, keine
hier bestätigten Menübezeichnungen. Ein bloß anders belegter Wahlradplatz
wäre von diesem tatsächlichen Austausch eines Picture Modes zu unterscheiden.

## Speicherung und Abruf: was genau bewiesen ist

1. Der normale registrierte Setter für Picture Mode 111 stellt öffentlich 1
   bzw. 5 ein; der originale Current-Reader liefert dazu 2 bzw. 4.
2. Der Originalmapper `0x60299123` löst die Myset-Kennungen 53/54 bei normalem
   Abruf auf Bank 1/2 und beim Shortcut-Stil auf 5/6 auf. Die Stile dürfen nicht
   verwechselt werden.
3. Die **vollständige originale Speicherroutine `0x6029edf2`** kehrt für beide
   normalen Banken zurück. Der Originalreader liest die beiden Picture-Mode-
   Werte aus den gespeicherten Bänken zurück; alle anderen Saved-Bankbereiche
   bleiben bei jedem Vorgang bytegleich. Das geschieht in nativ adressierten
   Settings-Arenen mit deklarierten ROM-Defaults, nicht auf einem NV-Medium.
4. Die separate Datenwegprobe führt originale Bank-Load-, Filter-, Kopier- und
   Commit-Routinen aus: Saved → ACTIVE → LIVE → Shadow → Staged → Current.
   Der Filter `(3,0)` ist ein ausdrücklicher Modus-/Variantenfall. Es wird kein
   neuer Moduswert per Host-Write oder öffentlichem Setter nach dem Laden
   eingeschoben. `0x602cbe81` kopiert in diesem belegten Ablauf **Shadow nach
   Staged**; unterschiedliche Vorwerte und native Rücklesungen prüfen die Richtung.
5. Dieser zusammengesetzte Datenweg ist **kein vollständig ausgeführter UI-Abruf**.
   In einem getrennten Klon läuft der echte normale Core `0x602992e7` mit
   Kennung 53 bis zur Original-Belichtungsroutine `0x605b3285`. ACTIVE enthält
   dort bereits Rohwert 2, Current weiterhin Rohwert 3. Der Core ist nicht
   zurückgekehrt. Kein Belichtungs- oder UI-Erfolg wird ersetzt oder erfunden.

Der erste Lauf mit der kurzen allgemeinen Capture-Instruktionsgrenze war zu
kurz für den Save-Einstieg. In der endgültigen Probe läuft jeder Save in
fortgesetzten Quanten bis zum tatsächlichen ABI-Return (rund 2,76 Millionen
Instruktionen pro Bank). Ein Beobachtungslimit gilt nicht als Firmwarefehler.

## Von der Aufnahme zu den vier Verbrauchern

Die Patchstellen des vorherigen Commit-/Capture-Zusatzes bleiben Stock. Es
gibt im laufenden Versuchsaufbau keine private Veröffentlichungsvariable und
keine privaten Markerzeilen. Der [OEM-Adapter](asm/oem_mode_recipe.s) akzeptiert
eine Metadatenadresse nur, wenn sie genau einmal in einer gültigen nativen
Capture-Zeile vorkommt. Zeile +16 ist dabei der Ressourcengriff, kein Modusfeld.

- Der originale Key-Konverter läuft vollständig zuerst. Bei passender Kombination
  aus erfasstem Rohmodus, originalem gewöhnlichem Schlüssel und gültiger fester
  Korndefinition wählt die Erweiterung vor CREATE den Grainy-Film-Auftrag.
- Der Konverterabschnitt `0x604f2d2a..0x604f2dbc` läuft nun einschließlich
  seiner Originalhelfer und des Prepare-Calls. **Korrektur des Testaufbaus:**
  Der originale Accessor `0x604860dd` liefert den Parameterzeiger Job +36.
  Die Nullsetzung bei `0x604f2d2d` betrifft daher Parameter +5704 = Job +5740,
  nicht den WB-Shift bei Job +5704. Der frühere Ausschnitttest hatte die
  Jobbasis eingesetzt und daraus fälschlich eine WB-Nullsetzung abgeleitet.
  Die wiederholten Tests setzen die richtige Basis ein und prüfen beide
  Speicherstellen getrennt. Der Quell-Shift +6/−6 bleibt erhalten. Der Adapter
  übernimmt die Rezeptkennung nach Job +14888; der WB-Consumer benutzt temporär
  die Rezept-Shifts und stellt danach +6/−6 wieder her. Der neutrale Kontrollfall
  berechnet seine Gains aus dem erhaltenen Quell-Shift.
- Der konstruierte Schlüssel und die Einträge der nativen Auftragsliste bleiben
  in diesem Abschnitt gleich. Der Konverter **vor** `0x604f2d2a` ist damit noch
  nicht als Ganzes qualifiziert; fehlende direkte Stores schließen Änderungen
  durch aufgerufene Funktionen nicht aus.
- Beide Aufnahmen stammen aus den zurückgeladenen Originalwerten. Nach Auswahl
  von B werden A, B und erneut A verarbeitet. HSL, Schlusskurve, Hauptbild-/
  Thumbnail-WB und farberhaltender Korn-Gain 256/768 erreichen die erwarteten
  Verbraucher. Neutrale und künstlich mehrdeutige Metadaten bleiben beim
  Originalschlüssel; falscher Kontext und Null-Job werden ohne Job-Write abgewiesen.

Es gelten weiterhin die Grenzen der [Verbraucherprobe](NATIVE-MARKER-RECIPES.md):
feste Testdefinitionen, vorbereiteter Texturcache, explizite Quellgeometrie und
einzeln zusammengesetzte Verarbeitungsstufen. Kein kalter Texturaufbau, keine
erfolgreiche ISP-/JPEG-Kette und keine fotografische Fuji-Kalibrierung.

## Start-/Platzierungsentscheidung

Die [Vermessung](oem_mode_layout.py) und der [Rohscan](evidence/oem-mode-layout.json)
ergeben folgenden **noch nicht umgelinkten** Vorschlag für den dritten Ladeabschnitt:

| Teil | Bytes | Beginn | Ende exklusiv |
|---|---:|---:|---:|
| OEM-Auswahl | 408 | `0x60662000` | `0x60662198` |
| Verbraucher | 1372 | `0x60662198` | `0x606626f4` |
| Job-Allokationsadapter | 57 | `0x606626f4` | `0x6066272d` |
| Definition A | 4184 | `0x60662730` | `0x60663788` |
| Definition B | 4184 | `0x60663788` | `0x606647e0` |

Bis zum vorgeschlagenen Ladeende `0x60665000` bleiben vor einem noch fehlenden
Startup-Wrapper 2080 Bytes. Alle sieben Laufzeit-Eingriffsfenster liegen im
originalen dritten Abschnitt. Die früheren Capture-/UI-Eingriffe in Abschnitt 2
entfallen. Der 32-Byte-Jobanhang bleibt nötig: vier Bytes darin tragen die
Bildkennung auch nach dem Ende der Metadaten-Lebensdauer.

Der frische Scan aller drei Komponenten über vier Adressformen findet 55
Rohworttreffer. Für 32 gibt es schon eine lokale Erklärung zu denselben Bytes;
bei 23 fehlt eine solche Erklärung. Die Rohsuche nach direkten Transfers aus
Main und den umgesetzten Helfern findet keinen Treffer. **Weder Füllbytes
noch fehlende direkte Sprünge beweisen freien physischen Speicher.**

Nächste begrenzte Probe: gemeinsam in den dritten Abschnitt linken, interne
Tabellenzeiger umsetzen und die Tag-Initialisierung im originalen Loader- und
Konstruktorablauf prüfen. Der frühere Konstruktor-Append-Punkt `0x60661fcc`
ist ein Kandidat, kein bereits funktionierender Startanschluss. Die sechs
nativen Generatoraufrufe benötigen passende Ressourcen-/Lock-Voraussetzungen.
Reload, Cache/DMA, physische Bereichszuordnung, Kameraversion und Recovery
bleiben Freigabegates.

```sh
PYTHONPATH=. python3 -m e120_lab.oem_mode_recipe_probe \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-oem-mode-recipes \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json
PYTHONPATH=. python3 -m e120_lab.oem_mode_layout \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --route-report generated/new-oem-mode-recipes/report.json \
  --out generated/new-oem-mode-layout.json
```
