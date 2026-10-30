# Fuji-Vorlagen für eine überzeugend ähnliche Olympus-Abstimmung

Recherche und Dateiprüfung: 30.10.2026.

**Jakob-zetts präzisiertes Ziel:** sehr nah am gewünschten Look; keine Forderung
nach identischen Pixeln oder vollständiger Nachbildung sämtlicher Fuji-
Algorithmen. Farben, Tonwerte und Körnung werden am tatsächlichen Bild beurteilt.
Die Originaldateien der Olympus und die Kamera bleiben unverändert.

## Ergebnis der Suche

| Quelle | Tatsächlich verfügbar | Verwendung und Grenze |
| --- | --- | --- |
| [Fuji: GFX ETERNA 55 LUT-Paket 1.10](https://www.fujifilm-x.com/global/support/download/lut/) | Offizielle 3D-Farbumwandlungen für Classic Chrome, Classic Negative, Acros und weitere Looks | Beste unmittelbare Herstellerreferenz für Farbe/Tonwert; Video-Eingang F-Log2C/F-Gamut C, keine vollständige X-Kamera-Fotoverarbeitung oder Körnung |
| [Imaging Resource: eigener Film-Simulation-Test](https://www.imaging-resource.com/news/fujifilm-film-simulations-definitive-guide/) | Drei 6000×4000-Acros-JPEGs, zusätzliche Körnung aus/schwach/stark | Echte Vergleichsausgaben statt erfundenem Korn; Kamera/ISO laut Bericht X-T2/3200, EXIF und RAW fehlen, kein Small/Large-Paar |
| [abpy/FujifilmCameraProfiles](https://github.com/abpy/FujifilmCameraProfiles) | LookTable, ToneCurve und sRGB/Display-P3-LUTs aus Adobe-Kameraprofilen | Praktische Foto-Annäherung; benötigt passend entwickelte Ausgangsbilder mit linearer Kontrastkurve; keine originale Fuji-Kornberechnung; CC BY-NC-SA 4.0 |
| [pyrocat101/Fujifilm-LUTs](https://github.com/pyrocat101/Fujifilm-LUTs) | Nachvollziehbare Umrechnung offizieller Fuji-LUTs in weitere Arbeitsfarbräume | Nützliche Dokumentation; allein eine Farbraumumrechnung entfernt keine bereits angewandte Olympus-Tonkurve; README warnt vor doppelter Tonwertbearbeitung |
| [sohan-shingade/fujiLUT](https://github.com/sohan-shingade/fujiLUT) | MIT-Code mit Kurven, Matrizen und Farbsektor-Annäherungen | Als veränderbarer Entwurf brauchbar, aber ausdrücklich keine identische Fuji-Verarbeitung; Grain/NR/Sharpness stehen im UI, sind nicht im LUT enthalten |

Die beiden ersten Quellen wurden heruntergeladen und lokal geprüft. Die
Repository-Kandidaten wurden anhand ihrer Dokumentation beurteilt; bei FujiLUT
wurde zusätzlich `backend/film_simulations.py` gelesen. Es wurde kein fremdes
Installations- oder Generatorskript ausgeführt.

## Gesicherte Farbdateien

Archiv: `gfx-eterna-55-3d-lut-v110.zip`, 45.809.710 Bytes, SHA-256:
`febfc7050999620651ca0cf162bf8b499970ef270b4da632765b61b958cf7940`.

Das Paket enthält 56 `.cube`-Dateien über mehrere Eingangsformate und zwei
Gitterauflösungen. Geprüft wurden Provia, Classic Chrome, Classic Negative
und Acros für F-Log2C, jeweils 33³ und 65³ Stützstellen. Alle acht Dateien
sind vollständig, enthalten endliche Zahlen und passende Header. Die 33³-
Stützstellen stimmen **exakt** mit den entsprechenden 65³-Stützstellen überein.
Die Acros-Ausgaben sind an allen geprüften Stützstellen monochrom.

Ein 65³-Gitter beschreibt 274.625 RGB-Stützstellen. Es bildet eine feste
Farb-/Tonwertumwandlung ab, nicht räumliche Textur, Rauschfilter oder Schärfung.
Die mitgelieferte Anleitung bestätigt F-Log2C-Filmsimulationsausgaben für
BT.709 beziehungsweise monochromes Acros. Ein fertiges, tonwertbearbeitetes
Olympus-sRGB-TIFF entspricht nicht diesem Eingang. Direktes Darüberlegen
wäre daher keine belastbare Simulation des gewünschten Looks.

Das verhindert eine Annäherung nicht: Wir müssen einen passenden Ausgangs-
zustand herstellen oder eine bewusst angenäherte relative Farb-/Tonwert-
änderung abstimmen und am Bild prüfen. Identische Fuji-Pixel sind kein
Abnahmekriterium; unerkannte doppelte Tonwertbearbeitung soll dennoch vermieden werden.

## Gesicherte Kornreferenzen

Der verlinkte Test stellt drei Varianten derselben Aufnahme bereit. Unsere
Dateiprüfung bestätigt gleiche Abmessungen, monochrome RGB-Kanäle und gleiche
JPEG-Quantisierungstabellen. Eine grobe Phasenkorrelationsprüfung findet
keine Verschiebung. EXIF und ICC fehlen in den Downloads.

Die mittlere quadratische Abweichung gegenüber „aus“, als RMS in 8-Bit-
Bildwerten, beträgt 8,37 bei „schwach“ und 14,30 bei „stark“. Zusätzlich wurden
1.125 vergleichsweise gleichmäßige 64×64-Bereiche in mehreren Helligkeits-
gruppen ausgewertet. Das liefert messbare Vergleichswerte, **keine reinen
Kornparameter**: JPEG-Kompression, vorhandenes Sensorauschen und mögliche
Verarbeitungsunterschiede bleiben enthalten.

Wichtig für die Verwendung: Diese Acros-Aufnahme bei hohem ISO ist keine
universelle Referenz für Classic-Chrome-Farbkorn, niedrige ISO oder moderne
Small/Large-Einstellungen. Die Fotos und die GFX-Video-LUTs bilden kein
gemeinsames, vollständig kalibriertes Kameraprofil.

## Entscheidung und nächster Arbeitsschritt

Es gibt jetzt ausreichende Vorlagen, um die **sichtbare Annäherung** zu beginnen.
Weiter nach einer einzigen Datei mit sämtlichen originalen Fuji-Algorithmen
zu suchen, ist dafür keine Voraussetzung.

1. Classic Chrome als ersten Farblook auf der hellen Olympus-Referenz abstimmen.
   Maßstab: Farbstimmung, Haut, Himmel/Grün, Schattenzeichnung und Lichter.
2. Korn unabhängig betrachten: charakteristische Struktur, zurückhaltende
   Dosierung und brauchbare Größenwahl. Der vorhandene Olympus-Kornweg darf
   eine eigene, ähnliche Textur behalten; Farberhalt bleibt erforderlich.
3. Für jede Änderung kenntlich halten, ob sie bereits durch Olympus-
   Verarbeitungsdaten erreichbar ist oder nur als Desktop-Zielvorschau dient.
4. Erst nach einem überzeugenden Ergebnis die zusätzlichen Profile ausbauen.

Eine technisch korrekte Vorschau darf vom Fuji-Original abweichen. Sie darf
aber nicht als auf der Kamera verfügbare Funktion bezeichnet werden, solange
die Umsetzung dort unbewiesen ist.

## Lokale Dateien und Reproduktion

Die Originaldownloads liegen ausschließlich in `generated/fuji-references/`
und werden nicht mit dem Open-Source-Projekt weiterverteilt. Das
[Prüfwerkzeug](fuji_reference_audit.py) und der
[Ergebnisbericht](evidence/fuji-reference-audit.json) enthalten Quellen, Hashes,
Strukturprüfungen und Messungen. Die direkten Download-URLs stehen im Bericht.
Der Parser besitzt zusätzliche Negativtests für beschädigte Referenzdaten.

```sh
python3 -m e120_lab.fuji_reference_audit \
  --directory generated/fuji-references --out generated/fuji-audit-new.json
python3 -m unittest e120_lab.test_fuji_reference_audit -v
```

Keine Kamera, kein Firmwareexport, kein Upload von Jakob-zetts Fotos. Die
Fundstücke sind Referenzen für eine Annäherung, keine Ladefreigabe oder
Zusage, dass bereits alle nötigen Olympus-Regler erschlossen sind.
