# Neue Portierungsreferenzen: 22. November 2026

## Aktualisierter E-P7-Stand

Geprüfter Caduceus-Stand:
[`0cb1dbcc50595cd87f56648810762ffbbb8e17f3`](https://github.com/cakelesscoder/caduceus-ep7/tree/0cb1dbcc50595cd87f56648810762ffbbb8e17f3)
vom 16. November. Der Vergleich vom 6. November bleibt historisch korrekt;
seine Aussage, Farbkörnung stehe noch auf der Roadmap, ist inzwischen überholt.

Die aktuelle [Funktionsübersicht](https://github.com/cakelesscoder/caduceus-ep7/blob/0cb1dbcc50595cd87f56648810762ffbbb8e17f3/README.md)
beschreibt zusätzliche Filmkörnung für Farbfotos seit v0.27. Die
[Entwicklungsnotizen](https://github.com/cakelesscoder/caduceus-ep7/blob/0cb1dbcc50595cd87f56648810762ffbbb8e17f3/docs/GRAIN_PORT.md)
enthalten Kameraergebnisse und eine für v0.33 vom Eigentümer als getestet
bezeichnete Weiterentwicklung. RAW+JPEG mit Körnung ist dort ausdrücklich
noch nicht kameraseitig getestet. Die Aussagen betreffen die E-P7, nicht E120.

Der interessante neue Ansatz verändert die Helligkeitswerte im Bildpuffer mit
einem eigenen CPU-Durchlauf. Er hängt dadurch nicht allein vom Freischalten
vorhandener monochromer Grain-Stufen ab. Die Originalnotizen behandeln
Pufferformat, CPU-Busfenster, Sperren, Cache-Behandlung und Rechenkosten. Genau
diese Verträge müssen für E120 eigenständig ermittelt werden. E-P7-Adressen,
Zeilenlayouts und Registerbelegungen sind keine E120-Nachweise.

Das ist eine neue, konkrete Referenz für die E120-Verarbeitungsanforderung;
es ist noch kein integrierter oder qualifizierter E120-Körnungspatch.

## Weiterer E-M10-Vergleich

Die aktuelle [Modellübersicht](https://github.com/cakelesscoder/caduceus-ep7/blob/0cb1dbcc50595cd87f56648810762ffbbb8e17f3/docs/BODIES.md)
verlinkt inzwischen [Meghnus/om10mi-mods](https://github.com/Meghnus/om10mi-mods)
für die erste E-M10-Generation als veröffentlicht und vom Eigentümer getestet.
Damit gibt es eine zusätzliche Referenz für Filmlooks ohne das Color-Profile-
System der E-P7. Eine Prüfung der E120-Übertragbarkeit bleibt notwendig.
Die E-M10 II wird in derselben Übersicht weiterhin als Forschungsstand geführt.

Zusätzlich direkt geprüft wurde
[`Meghnus/om10mi-mods@a73028a8cc38d581e0279c0890811d68e8a8ca0b`](https://github.com/Meghnus/om10mi-mods/tree/a73028a8cc38d581e0279c0890811d68e8a8ca0b)
vom 22. November. Seine
[README](https://github.com/Meghnus/om10mi-mods/blob/a73028a8cc38d581e0279c0890811d68e8a8ca0b/README.md)
beschreibt einen 12-Sektoren-HSL-Editor im Color Creator an der ART-Position,
Speicherung über Neustarts und zusätzliche Picture-Mode-Einträge mit eigenen
Farbmatrizen und Tonkurven. Das ist eine konkrete Bedienreferenz für unsere
Anforderung ohne E-P7-Color-Profile-System. Die Kameraerprobung wird vom
Eigentümer für einen Mark-I-Body berichtet.

Der Builder prüft jedoch **E113 / Modell-ID `0x1130`**, nicht E120. Seine
[Entwicklungshinweise](https://github.com/Meghnus/om10mi-mods/blob/a73028a8cc38d581e0279c0890811d68e8a8ca0b/docs/DEVELOPMENT.md)
führen die E-M10 II lediglich als lesende Vergleichsquelle. Die beschriebenen
freien Codezonen, Hooks und das SD-Dateimuster sind daher keine E120-Freigabe.

Das frühere Projekt `matozoid/em10_1` verweist mittlerweile auf
[`meukmachine/em10_mk1`](https://github.com/meukmachine/em10_mk1). Seine
[Update-Notizen](https://github.com/meukmachine/em10_mk1/blob/main/docs/firmware/camera-fw-update.md)
beschreiben einen tatsächlichen Stock-Reflash der Mark I. Sie belegen weder
einen E120-Trigger noch Rettung bei beschädigtem Startcode. Diese Grenzen
bleiben auch bei ähnlicher physischer Tastenfolge bestehen.

## Gezielte nächste Arbeit

1. Die Look-Auswahl und Speicherung der E-M10-I-Referenz mit unseren originalen
   E120-Modi und Myset-Bänken vergleichen. Es muss kein neuer E-P7-Profilapparat
   als Voraussetzung angenommen werden.
2. Die CPU-Körnungsroutine und ihre Puffer-/Fensterverträge auf mögliche
   entsprechende E120-Erzeuger abbilden. Zuerst Originalbytes und Aufrufgrenzen
   prüfen; keine ungeprüften Speicherzugriffe an der angeschlossenen Kamera.
3. Firmwarebasis, physische Platzierung, Installation und Wiederherstellung
   bleiben getrennte E120-Anforderungen. Die erfolgreiche
   [MTP-Geräteabfrage](USB-BASELINE.md) qualifiziert diese Punkte nicht.

Es wurden ausschließlich Quelltexte und Dokumentation gelesen. Keine fremde
Firmware heruntergeladen, kein fremder Code ausgeführt und kein neuer Patch
auf die Kamera geladen.
