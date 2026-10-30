# E120: getrennte H/S/L-Koeffizienten und Grenzen der Farbsektoren

[Probe](color_axes.py), [Ergebnis](evidence/color-axes.json). Stand: 30.10.2026.
Ziel ist die technische Grundlage einer Classic-Chrome-Annäherung, nicht ein
bereits kalibriertes Rezept. Ausschließlich E120 1.4, keine Kameraoperationen.

## Was die neue Probe prüft

Die Tabelle `0x605eeff0` enthält zwölf 28-Byte-Records. Der generische native
Builder `0x604b93d8` verarbeitet die vorzeichenbehafteten Halbwortfelder +12,
+14 und +16 und schreibt sie nach +18/+20/+22 des jeweiligen 24-Byte-
Ausgaberecords. Die H/S/L-Bezeichnungen entsprechen dem untersuchten
Builderformat; Farben, Grad- und Prozentwerte sind damit nicht kalibriert.

Für den ausgewählten internen Modus 3/Farbraumwert 0 zeigen alle zwölf
Gain-Tabellen an sämtlichen elf Stützstellen den Wert 256. Die native
Multiplikation mit anschließender Rechtsverschiebung um acht Stellen lässt
die Rohkoeffizienten hier unverändert. Das ist kein allgemeiner Nachweis für
andere Modi und Deskriptoren.

- 144 Einzelversuche: zwölf Records × drei Achsen × Änderungen ±17 × zwei
  Formatklassen. Nur das erwartete Koeffizientenfeld der gesamten 8192-Byte-
  Konfiguration darf sich verändern. Job, Kontext und Instruktionszahl bleiben
  gleich. Beim negativen L-Versuch im leeren letzten Record wird zusätzlich
  MDRQ zum vorzeichenbehafteten oberen Produktwort; diese Ausnahme wird geprüft.
- 72 native Kopien prüfen die Koeffizientenausgabe in beiden Registerbänken.
- 448 native Selektorabfragen prüfen Tabellenbesitzer und benachbarte Lesezugriffe.
- Ein willkürlicher kombinierter Vektor verändert 27 Koeffizienten in Records
  2…10. 20 Konfigurationen, 40 Register-/LUT-Uploads und zwölf Moduswechsel
  prüfen Zusammenwirken, andere Modi und veraltete Werte. Dieser Vektor ist
  ausdrücklich kein Filmrezept.

## Zwei Einschränkungen für einen Editor

**Records 0 und 1 sind nicht durch einen einfachen Tabellenpatch isoliert.**
Alle sechs H/S/L-Felder liegen zusätzlich im überlangen LUT-Transfer eines
benachbarten Tabellenbesitzers. Ein nativer Upload für Modus 2/Farbraumwert 1
belegt die zusätzlichen Byteänderungen, obwohl dessen Konfiguration und
Koeffizientenbank unverändert bleiben. Die Bildwirkung der überschüssigen
LUT-Bytes ist unbekannt. Diese direkten Edits werden für ein Profil verworfen;
eine getrennte Tabelle oder ein späterer gezielter Eingriff wäre erforderlich.

**Record 11 enthält vollständig nullgefüllte Geometrie.** Ein geschriebenes
H/S/L-Feld wird zwar transportiert, daraus entsteht noch kein zusätzlicher
wirksamer Farbbereich. Die zwölf PEN-F-Farbnamen dürfen deshalb nicht pauschal
auf diese E120-Tabelle übertragen werden. Auch die elf übrigen Records sind
noch keine elf visuell abgegrenzten, unabhängig wirkenden Regler.

Bei dieser Prüfung wurde außerdem die statische LUT-Liste in `profile_audit.py`
korrigiert: Wort- und Halbwortarrays sind in der Quelle verschachtelt. Die neue
Liste wird gegen die nativ aufgebauten Zeiger und die geprüften Transferbreiten
verglichen. Der frühere Befund zum Überlesen am Tabellenende bleibt bestehen;
historische Berichte bleiben als historische Ausgaben unverändert.

## Bedeutung für Classic Chrome und nächster Nachweis

Mehrere H/S/L-Koeffizienten lassen sich technisch getrennt und gemeinsam
verändern. Noch fehlen die sichtbaren Wirkungsbereiche und die Dosierung:
„weniger Grün“, „anderer Himmel“ oder „unveränderte Haut“ sind nicht bewiesen.
Ein Helligkeitsfeld je Record belegt auch keine getrennte Schattenfärbung.

Als Nächstes ist der Pixelverbraucher bzw. eine nachweislich entsprechende
Olympus-Softwareimplementierung erforderlich, um diese Records anhand von
Farb- und Helligkeitsrastern zuzuordnen. Eine beliebige RGB/HSL-Nachbearbeitung
wäre kein Beleg für die Wirkung dieser Firmwarewerte. Falls kein belastbares
Softwaregegenstück verfügbar ist, bleibt die Zuordnung eine spätere konkrete
Kameramessung. Neue Profile und Firmwareexport bleiben zurückgestellt.

```sh
python3 -m e120_lab.color_axes \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/color-axes-new.json
```
