# Olympus E-M10 II / E120 – Offline-Firmware-Labor

Stand: 25. Oktober 2026. Lokaler Forschungszweig `experiment/e120-offline-hsl`.
Ausgangspunkt: [fishcu/oly_fw_analysis](https://github.com/fishcu/oly_fw_analysis/tree/539fcf1fa9eda5fdef8ede4deeab94a4691d94c3),
Commit `539fcf1fa9eda5fdef8ede4deeab94a4691d94c3`.

**Ergebnis:** Ein nativer E120-PoC ist erreicht: Ein gezielt geändertes Firmware-
Byte verändert im isolierten Bildmodus-Pfad den entsprechenden Lightness-
Koeffizienten von 32 auf 57. 63 native Szenarien prüfen Modusauswahl, unveränderte
Nachbarfelder, Moduswechsel, Registerkopie und Rücknahme. Dies ist noch kein
benutzbarer Kamera-Hack und kein Nachweis einer sichtbaren JPEG-Farbwirkung.

Nach ausdrücklicher Freigabe wurden E120 1.4 und PEN-F 3.1 vom offiziellen
OM-Server bezogen und vollständig gegen die erwarteten Hashes geprüft.
Keine Kamera wurde angesprochen; kein modifiziertes Update wurde gespeichert.

**Nächste Etappe umgesetzt:** Native Auftragserzeugung, Besitzerverknüpfung,
höhere Farbkonfiguration und Auswahl der beiden E120-Koeffizientenbänke sind
in begrenzten Probes verbunden. 40 Konfigurationen, vier Bankpfade und
Gegenproben bestehen. E120s native Request-Größe ist 1.116 Bytes; die vorige
Probe wurde entsprechend eingeengt. Siehe [Pipeline-Befund](e120_lab/PIPELINE.md).

## Einstieg

- [Bedienung und Reproduktion](e120_lab/README.md)
- [Technische Befunde, Unterschiede und Meilensteine](e120_lab/FINDINGS.md)
- [Nativer E120-PoC und Reproduktion](e120_lab/NATIVE-POC.md)
- [Erweiterter Pipeline-PoC](e120_lab/PIPELINE.md)
- [63 native Szenarien mit E120-Request-Größe](e120_lab/evidence/native-picture-mode-1116/report.json)
- [Pipeline-Szenarien und Fehlerkontrollen](e120_lab/evidence/pipeline-stage/report.json)
- [Nativer Ladeauftrag für den betroffenen Abschnitt](e120_lab/evidence/loader-request.json)
- [Offizielle Eingaben und Prüfbelege](e120_lab/evidence/official-inputs.json)
- [Werkzeug](e120_lab/lab.py) und [Tests](e120_lab/test_lab.py)
- [Extrahierte E120-Quellenbelege](e120_lab/evidence/catalog/report.json)
- [Ausgeführter Lightness-PoC](e120_lab/evidence/lightness/report.json)
- [Ausgeführter Hue-PoC](e120_lab/evidence/hue/report.json)
- [Aktuelles Testprotokoll](e120_lab/evidence/checks-pipeline.json)
- [Qualifikation des Emulators](e120_lab/evidence/engine-qualification.json)
- [Testprotokoll der ersten synthetischen Etappe](e120_lab/evidence/checks.json)

## Lizenzumfang

Die neu geschriebenen Quellen und Dokumentation unter `e120_lab/` sowie diese
Einstiegsdatei stehen unter der [MIT-Lizenz](e120_lab/LICENSE). Das ist keine
Neulizenzierung des geklonten Projekts: Upstream hat **keine globale Lizenz**
für seine ursprünglichen Python-Werkzeuge und Texte. Unser Labor importiert
`tools/oly_container.py` aus dieser separat bezogenen Arbeitskopie. Vor einer
Veröffentlichung als gebündeltes Open-Source-Paket muss diese Abhängigkeit
lizenziert oder durch eine eigenständige, lizenzierte Implementierung ersetzt
werden. Andere Upstream-Komponenten behalten ihre jeweiligen Lizenzen.
Die numerischen Quellenbelege bleiben als Upstream-Evidenz gekennzeichnet.
Es wurde nichts auf GitHub veröffentlicht oder zu einem Remote gepusht.
