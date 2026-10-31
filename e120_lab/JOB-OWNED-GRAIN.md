# E120: Körnung aus der eigenen Presetkopie

Stand: 31.10.2026. [Implementierung](job_owned_grain.py),
[Maschinencode](asm/job_owned_grain.s),
[nativer Prüfbericht](evidence/job-owned-grain.json).

## Anschluss an den Originalablauf

Diese Integration benutzt einen **vom Originalkonstruktor erzeugten
Grainy-Film-I-Job** (`0x01010068`). Sie benötigt keine nachträgliche Änderung
eines normalen Jobs in einen ART-Job. Der Konstruktor erzeugt seine wirkliche
Auftragsliste, setzt unter anderem Job +16 auf `0x00080000` und erwirbt die
Textur-Hilfsressource. Prepare und Destroy bleiben die Originalfunktionen.

Das ist eine mögliche interne Grundlage für neue Presets. Die Benutzerwahl
solcher Presets ist noch nicht angebunden. Der vorhandene Olympus-Bildmodus
ohne private Presetkopie soll weiter sein ursprüngliches Verhalten behalten.

Die Erweiterung enthält ausschließlich Adapter für Farbkonfiguration und
Kornmischer. Sie fragt die eigene v2-Kopie im 32-Byte-Job-Anhang ab. Weder der
aktuell veröffentlichte globale Block noch ein positiver Quellen-Referenzzähler
entscheiden über die bereits übernommene Rezeptauswahl. Die Referenz auf die
Quelle wird weiterhin direkt nach dem Kopieren losgelassen.

Ein gültiger nativer Request-/Operation-Link, passender Grainy-Film-Schlüssel,
Stufentyp, Quellformat und gültige v2-Header sind Voraussetzung für die Änderung.
Die ursprünglichen Konfigurationsfunktionen laufen zuerst, danach werden die
privaten Werte angewandt:

| Stufe | Private Anpassung |
| --- | --- |
| Frühe Kind-0-Farbverarbeitung | private HSL-Werte; Monochrom-Konvertierung aus; lineare Zwischentonkurve |
| Kind 3, `0x100` | Farbe im Mischer erhalten; Korn-Gain aus `E2GR`; lineare Zwischentonkurve |
| Kind 3, `0x101` | private Schluss-Tonkurve aus derselben Kopie |

Die Adapter reservieren ihren Stackbereich vor dem ersten Speicherzugriff.
Das verwendete native `ADD immediate,SP` verändert laut der gepinnten GNU-
MN103-Implementierung keine PSW-Flags. Die übrigen Register und der Zustand
werden wie bei den geprüften Wrapper-Aufrufen wiederhergestellt.

## Auswahl, Daten und Freigaben

Der Test erzeugt eine private A-Kopie mit Farbwerten, WB-Shifts und Korn-Gain
256. Danach wird global B mit anderen Farb-/WB-Werten und Gain 768 veröffentlicht.
Alle drei ausdrücklich ausgeführten A-Stufen müssen weiterhin A verwenden.
Nach einem ausdrücklich gesetzten Zykluswechsel wird dieselbe Heap-Adresse
für B wiederverwendet; anschließend werden dessen drei Stufen geprüft.

Es laufen die originalen Packer, Request-/Operation-Verknüpfungen, Stufen-
Callbacks, Kontextbinder, Farb- und Mischerkonfiguration sowie Farb-/Ton-
Registerschreiber. Beide Ausgabebänke werden benutzt. Unausgewählte Bänke und
die private Kopie müssen unverändert bleiben.

Getrennt davon führt ein nativer Run die ursprüngliche Auftragsliste bis zur
Anforderung des Zwischenbildspeichers aus. Der im Konstruktor vorgegebene
fehlende Client-Callback kann keinen Puffer liefern. Der originale Allokator
und Run müssen ihren tatsächlichen Fehlerweg durchlaufen; es wird kein
erfolgreicher Bildpuffer erfunden. Danach laufen Finish und Destroy. Der
geteilte Korncache muss auf seine vorherige Referenzzahl zurückkehren und die
eigene Presetkopie muss freigegeben sein. Ein Finish-Rückgabewert null wird
hier ausdrücklich nicht als fertiges Bild interpretiert.

Ohne private Kopie werden alle drei Konfigurationsstufen zusätzlich mit und
ohne die neuen Adapter ausgeführt. Farb- und Mischerkonfiguration müssen
bytegleich bleiben.

## Was diese Prüfung nicht beweist

Die positiven Stufen sind **einzeln zusammengesetzte Diagnosegrenzen**, kein
vom Sensor bis zum JPEG erfolgreich durchlaufender Auftrag. Vor jeder solchen
Stufe läuft Prepare; ein erfolgreiches ISP-Ende dazwischen wird nicht behauptet.
Die Prüfung mit dem echten Run belegt derzeit ausschließlich den Speicher-
fehler-/Abbruchpfad.

Der Konstruktor erhält ein ausdrücklich als bereit angenommenes, von einem
anderen Client gehaltenes Korncache-Element. Für die Konfigurationsstufen sind
dessen Geometrie und Zwischenbilddeskriptoren explizite Fixtures; ihre
Pixelzeiger bleiben ungemappt. Kalter Texturaufbau, Pixelverarbeitung und
physische Cache-/Speichereigenschaften sind dadurch nicht qualifiziert.

Übernahme, WB-Anwendung und Wechsel der eigenen Kopie erfolgen noch an
ausdrücklichen Testgrenzen. Automatische Aufnahmebindung und verlässliche
Erkennung eines neuen Fotos bei wiederverwendeten Jobs bleiben offen. Ebenso
fehlen Menüauswahl, gespeicherte Rezepte, Kameraplatzierung und Wiederherstellung.
Die Körnung hat noch keine frei einstellbare Größe oder kalibrierte fotografische
Stärke. Die bekannten positiven Helligkeitsanteile des Original-Kornmischers
müssen bei der Look-Abstimmung berücksichtigt werden.

```sh
python3 -m e120_lab.job_owned_grain \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --build-dir generated/job-owned-grain-new-build \
  --out generated/job-owned-grain-new.json
```

Kein Kamerazugriff, Firmware-Export oder Ladebeleg.
