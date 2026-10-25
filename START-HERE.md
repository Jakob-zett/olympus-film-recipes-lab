# Olympus E-M10 II / E120 – Offline-Firmware-Labor

Stand: 25. Oktober 2026. Lokaler Forschungszweig `experiment/e120-offline-hsl`.
Ausgangspunkt: [fishcu/oly_fw_analysis](https://github.com/fishcu/oly_fw_analysis/tree/539fcf1fa9eda5fdef8ede4deeab94a4691d94c3),
Commit `539fcf1fa9eda5fdef8ede4deeab94a4691d94c3`.

**Ergebnis:** Ein getestetes Analysegerüst für E120 und ein reproduzierbarer,
synthetischer H/L-Änderungsablauf sind vorhanden. Ein funktionierender HSL-Hack
für die E-M10 II ist damit noch nicht nachgewiesen. Es wurden keine Firmware
heruntergeladen, keine Kamera angesprochen und keine Update-Datei erzeugt.
Netzzugriff erfolgte nur zum ausdrücklich gewünschten Klonen des Quellrepositories.

## Einstieg

- [Bedienung und Reproduktion](e120_lab/README.md)
- [Technische Befunde, Unterschiede und Meilensteine](e120_lab/FINDINGS.md)
- [Werkzeug](e120_lab/lab.py) und [Tests](e120_lab/test_lab.py)
- [Extrahierte E120-Quellenbelege](e120_lab/evidence/catalog/report.json)
- [Ausgeführter Lightness-PoC](e120_lab/evidence/lightness/report.json)
- [Ausgeführter Hue-PoC](e120_lab/evidence/hue/report.json)
- [Testprotokoll](e120_lab/evidence/checks.json)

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
