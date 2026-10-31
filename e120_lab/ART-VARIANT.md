# Nativer Variantenregler und Capture-Grenze

[Implementierung](art_variant.py), [nativer Prüfbericht](evidence/art-variant.json).
Für den geprüften bestehenden Bildmodus
12 / Rohmodus 104 kommt das Variantenbyte +19170 aus Record `0x44c1`, Index 0.
Die originale Property-Tabelle ordnet diesem Feld Property 362 zu. Der
Ausschnitt `0x60237770..0x60237783` liest den Record und schreibt das
Metadatenbyte. Die bisherige Modus-Brücke hatte dieses Byte noch als explizite
Null-Fixture geliefert.

| Öffentlicher Wert für Property 362 | Current-Rohwert | Erfasstes Byte | Schlüssel des ursprünglichen Konverters |
| --- | --- | --- | --- |
| 0 | 0 | 0 | `0x01010068` |
| 1 | 1 | 1 | `0x01010068` |
| 2 | 2 | 2 | `0x01020068` |

Im geprüften Kontext bedeutet 0 die auf I normalisierte Variante; 1 benennt I
ausdrücklich. 2 führt zur Variante II. Der aktuelle private Jobanschluss lässt
nur I zu. Für die spätere Presetauswahl ist deshalb der explizite Wert 1 ein
qualifizierter Ausgangspunkt. Diese Aussage gilt für Szene-Code 3 und den
untersuchten Kontext, nicht für alle ART-Modi oder Kamera-Aufnahmearten.

Setter und Getter laufen über die ursprüngliche öffentliche Property-API.
Der Test protokolliert den gesamten betroffenen Current-Record und dessen
geänderte Bytepositionen. Ein Current-Wechsel darf bereits erfasste Metadaten
nicht verändern; erst ein erneuter Producer-Aufruf übernimmt den neuen Wert.
Die Metadatenänderung muss auf genau Byte +19170 beschränkt bleiben.

In den drei protokollierten Auswahlfällen bleiben die anderen elf Bytes des
Current-Records unverändert. Die Auswahl wird erst beim erneuten originalen
Producer-Aufruf in das Bild übernommen.

Der [Bild-zu-Job-Test](IMAGE-JOB-BRIDGE.md) verwendet nun ebenfalls die
öffentliche Auswahl und diesen originalen Producer-Ausschnitt. Beim
Jobkonstruktor wird das Variantenbyte nicht mehr vom Host überschrieben.
Die Szene und weitere Post-Konverter-Eingaben bleiben erklärte Fixtures.

## Bedeutung für die automatische Übernahme

Die Bildvergabe `0x6022df9d` und der Modusproducer `0x60237ce2` haben
unterschiedliche Aufrufermengen. Eine Vergabe ist deshalb nicht ohne Weiteres
gleichbedeutend mit dem endgültigen Erfassen der Aufnahmeparameter.

Der Modusproducer endet bei `0x6023810c` mit Framegröße 44. Direkte Aufrufmuster
liegen bei `0x6022c7eb`, `0x6022fe0e`, `0x60230876`, `0x60231f1e` und
`0x60233330`. In den geprüften Ausschnitten bei `0x6022c7eb` und `0x60233330`
wird sein Rückgaberegister nicht als Fehlerstatus ausgewertet. Ein neuer
Capture-Fehler darf daher nicht bloß als zusätzlicher Rückgabecode eingeschoben
werden. Ein ausgewähltes, aber fehlgeschlagenes Preset muss vom absichtlich
ungebundenen Stock-Fall unterscheidbar bleiben und vor der Verarbeitung
abgewiesen werden. Der nachfolgende [Auswahl-/Capture-Anschluss](PRESET-SELECTION.md)
implementiert diese Kennzeichnung für den erklärten Eingabefall und prüft die
Ablehnung vor Prepare. Die vollständigen Producer-/Abbruchketten bleiben offen.

Ein weiterer ursprünglicher Schreiber bei `0x604ef109` übernimmt das
Variantenbyte aus einem Modusblock; derselbe Abschnitt schreibt auch Rohmodus,
Kontrast, Schärfung und weitere Werte um. Seine Rolle und Aufrufreihenfolge
gegenüber dem Capture-Anschluss sind noch nicht vollständig qualifiziert.
Weitere rohe Schreibmuster sind keine automatisch bestätigten Capture-Pfade.

Eine künftige eigene Auswahl muss außerdem die Lebensdauer ihrer gewählten
Quelle halten und beim Wechsel zurück zu einem normalen Olympus-Modus sauber
deaktiviert werden. Die vorhandenen Mode-/Varianteneinträge werden durch diese
Probe weder ersetzt noch als freie IDs ausgegeben. Menü, eigene Profilspeicher,
Myset-/Restore-Verhalten und vollständige Capture-Aufrufketten bleiben offen.

```sh
python3 -m e120_lab.art_variant \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/art-variant-new.json
```

Kein Kamerazugriff, keine physische Einstellung und kein Firmwareexport.
