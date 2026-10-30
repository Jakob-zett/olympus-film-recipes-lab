# Echte E120-RAW-Referenz und kontrollierte Farbänderung

Stand: 30.10.2026. Jakob-zett wählte die hellere Schreibtischaufnahme als
Hauptreferenz. Sie stammt nach den Dateimetadaten von einer E-M10 Mark II,
ISO 200, 4608×3456 Pixel. Das Motiv enthält Himmel, Hauttöne und verschieden-
farbige Kleidung/Rucksäcke. Gegenlicht und sichtbare Lichtreflexe bleiben
Eigenschaften der Aufnahme, kein zu imitierender Filmlook.

Originale, Arbeitskopien, TIFFs und Vorschauen bleiben lokal und Git-ignoriert.
Die Skripte und Prüfergebnisse enthalten keine Bilddaten, Seriennummern oder
GPS-Metadaten. Keine Kamera wurde angesprochen.

## Originaldaten und Firmwarebezug

[E120-Prüfer und Testkopien](orf_reference.py), [Prüfbericht](evidence/daylight-orf-reference.json).

- Gespeicherte Software: **Version 1.2**. Das ist der Aufnahmezeitpunkt und
  keine Aussage über den heutigen Firmwarestand der Kamera.
- CMIO-P: 5.764 Bytes, Header `CMIO 01 00 11 dc`.
- CMIO-T: 103.552 Bytes, SHA-256
  `62db1127c17b51f309977f332f9efd4644c496880192a90c3cdb5fd81a2e902f`.
- Dieser vollständige T-Block stimmt bytegenau mit dem Block bei
  `0x601ade40` im geprüften offiziellen E120-1.4-Main überein.

Das verbindet diese reale RAW-Datei mit einem Teil der bisherigen Firmware-
analyse. Es bedeutet nicht, dass alle Datenstrukturen, Firmwareversionen oder
Bildpfade gleich sind. Der PEN-F-Patcher wird nicht benutzt: Dessen T-Block
hat 119.360 Bytes und andere Voraussetzungen.

## Vollständige Desktopentwicklung

Die unveränderte Arbeitskopie wurde in der installierten OM-Workspace-
Anwendung ausgewählt und als **TIFF, 16 Bit je RGB-Kanal, volle Größe** exportiert.
Die Datei nennt `OM Workspace 2.5M`, ist unkomprimiert und trägt ein sRGB-Profil.
Es wurden keine Bildregler geändert und keine USB-RAW-Verarbeitung aufgerufen.
Die UI bestätigte „Export abgeschlossen“.

Eine zusätzliche byteidentische ORF-Kopie wurde unter eigenem Pfad und Namen
erneut exportiert. Ihre gesamten 16-Bit-RGB-Pixel sind **exakt identisch** zur
ersten Entwicklung. Dateihashes können wegen Exportmetadaten dennoch abweichen.

## Parameter-Verbraucherprobe am Foto

Zwei weitere Arbeitskopien unterscheiden sich jeweils ausschließlich in zwei
Bytes vom Original. Geändert wird der zweite Halbwortwert von Record 1 in
den beiden H/S/L-förmigen Parameterblöcken, bei CMIO-P +`0x3a0` und +`0x3e8`:

| Variante | Vorher | Nachher |
| --- | ---: | ---: |
| Minus-Kontrolle | −16 | −272 |
| Plus-Kontrolle | −16 | 240 |

Diese Rohwerte sind bewusst deutliche Verbrauchertests, keine sicheren
Kamerabereiche, Sliderwerte oder Classic-Chrome-Rezepte. Beide Farbraum-
Slots werden gemeinsam geändert; die Probe unterscheidet sie nicht.

RAW-Streifen, T-Block, eingebettete Vorschaubilder und alle übrigen Dateibytes
bleiben exakt identisch. Trotzdem ergeben die vollständigen OM-Workspace-
Exporte andere Pixel. Somit verarbeitet die Desktopentwicklung die geänderten
Metadaten; die Änderung stammt nicht aus einem bearbeiteten eingebetteten JPEG.

| Vergleich zur Originalentwicklung | Geänderte Pixel | Max. Kanalabweichung (16 Bit) |
| --- | ---: | ---: |
| Byteidentische Kontroll-ORF | 0 | 0 |
| Minus-Kontrolle | 11.006.327 | 21.234 |
| Plus-Kontrolle | 11.023.509 | 24.113 |

Die Pixelzahl zählt bereits Unterschiede von einer einzigen 16-Bit-Stufe.
Sie ist keine Aussage über wahrgenommene Stärke oder Look-Ähnlichkeit.

[Vergleichswerkzeug](orf_render_compare.py), [Pixelbericht](evidence/daylight-orf-render.json),
[beschrifteter Vergleich](../generated/e120-daylight-parameter-comparison.png).
Der Vergleich ist auf 8 Bit verkleinert; die numerische Prüfung verwendet die
vollständigen 16-Bit-Ausgaben mit übereinstimmendem Farbprofil.

## Was jetzt belegt ist und was noch fehlt

Ein begrenzter E120-Metadateneingriff ist durch eine vollständige originale
Desktopentwicklung bis zum realen Foto nachgewiesen. Der interne Modul-/
Funktionspfad ist dabei noch nicht instrumentiert, und die physische Kamera
wurde nicht getestet. Zusätzliche Kameraprofile oder ein fertiges Filmrezept
entstehen dadurch nicht.

Die hellere Datei ist jetzt die Hauptreferenz. Als Nächstes können weitere
einzelne Farb-/Tonwertparameter mit unveränderten Kontrollen zugeordnet werden,
bevor daraus ein erster Classic-Chrome-Kandidat abgestimmt wird. Farberhaltende
Körnung bleibt eine eigene offene Anforderung.
