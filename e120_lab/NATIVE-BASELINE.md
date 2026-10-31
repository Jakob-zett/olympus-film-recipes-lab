# Preset-Grundlage direkt durch Firmware-Code erzeugen

[`preset_baseline.s`](asm/preset_baseline.s) ergänzt das gemeinsame Modul um
615 Bytes. Statt eines vom Host geschriebenen 4184-Byte-Payloads verwendet es
originale E120-Selektoren, kopiert die gewählten Tabellen in einen nativ
ausgewählten SourceOwner-Block und veröffentlicht ihn über den Originalcode.

Diese Routine ist eine explizite API für einen laufenden Task. Sie ist noch
nicht mit einem Kamera-Start-, Aufnahme- oder Menüereignis verbunden. Der
statische Abschnittskonstruktor legt weiterhin nur die leere Registry an.

## Eingabe und Aufbau

`preset_baseline(a0=owner, a1=request, d0=1116)` erwartet einen vertrauenswürdigen,
frisch konstruierten Owner und einen unveränderlichen originalen Auftrag von
1116 Bytes. Der aufrufende Task muss die Lebensdauer dieser Objekte sichern.
Der Caller stellt Frame 96 mit `[d2,d3,a2,a3]` bereit.

Zugelassen sind ein gewöhnlicher Mode-3-Auftrag, Kind 0, Formate `0x100` oder
`0x200`, Farbraumwert 0 oder 1 und kein bereits gebundener privater Descriptor.
Ein belegter Current-/Stage-/Aux-Zeiger oder Leserzähler wird abgewiesen.
Die Eingabe ist kein beliebiges externes Dateiformat; insbesondere wird ein
willkürlicher nichtnull RAM-Zeiger nicht als gefahrlos dereferenzierbar behandelt.

| Bestandteil | Originalroutine | Behandlung |
| --- | --- | --- |
| RGB-Kurve | `0x604b8098` | Drei gleichartige Kurven erforderlich; ROM-Pointer wird geprüft. |
| HSL-Tabelle | `0x604b8f1a` | Descriptor und Quelle begrenzen; alle 3088 Bytes kopieren. |
| Zusatztabelle | `0x604b4b24` | 99 originale Bytes nach +29 übernehmen. |
| Parameterpaar | `0x604b8b8e` | Zwei originale Halbwortwerte nach +24/+26 schreiben. |
| Tonkurve | `0x604b9e61` | Originale Auswahl, gegebenenfalls Aufbau im vorgesehenen 512-Byte-Tail; Wertebereich und Monotonie prüfen. |
| Arbeitsblock / Veröffentlichung | `0x604831b5` / `0x60483209` | Frischen Block wählen und erst nach erfolgreichem Aufbau veröffentlichen. |

Der Zielblock wird vorher vollständig geleert. Pointer auf HSL und Tonkurve
zeigen anschließend in denselben Block. Die eigenen v2-Header enthalten
neutrale WB-Shifts und Kornwert 0; die spätere Bankauswahl setzt die Rezeptwerte.
Bei einer nach der Blockwahl erkannten ungültigen Tonkurve wird Stage wieder
freigegeben, ohne einen Current-Block zu veröffentlichen. Diese spätere
Fehlerverzweigung ist bislang nicht gezielt durch einen natürlichen gültigen
Originalauftrag ausgelöst worden.

## Nachweise

- [Vier Format-/Farbraumfälle](evidence/baseline-formats.json): jeweils sämtliche
  4184 Bytes gleich der vorherigen, unabhängig aus Originalaufrufen abgeleiteten
  Referenz. Request und alle nicht zum Payload/Current gehörenden Owner-Bytes
  bleiben unverändert. Die Vergleichsreferenz wird nicht in den Owner geschrieben.
- [17 Eingangs-/ABI-Fälle](evidence/baseline-admission.json): falsche Größe,
  Null-/unalignierte Pointer, deaktivierte Interrupts, belegte Owner-Rollen,
  ungeeignete Modi/Formate/Farbräume und ein privater Pointer werden ohne
  Veränderung von Owner/Request abgewiesen. Originalcode ist in diesem Test
  vollständig ungemappt. Die gültige Gegenprobe faultet erwartungsgemäß exakt
  beim ersten Originalselektor, statt einen erfundenen Erfolg zu erhalten.
- [Drei vollständige Preset-Konfigurationsläufe](evidence/complete-three-profiles.json):
  Die Firmware erzeugt die neutrale Grundlage, danach materialisiert sie die
  drei Bankrezepte. Die beiden Kornrezepte erreichen alle drei Stufen und
  behalten ihre individuellen Werte; der kornfreie Weg bleibt separat.
  Originale Run-/Fehlerbereinigung läuft bis zum weiterhin echten Pufferfehler
  `0x9ec3`. Es gibt keinen erfolgreichen JPEG-Nachweis.
- Der kombinierte Test weist zusätzlich fünf fehlerhafte Basisanfragen und
  wiederholte Erzeugung auf einem bereits veröffentlichten Owner ab.

Der größere Modulcode umfasst jetzt 6287 Bytes. Ladebereich, Registryadresse
und die 342 Bytes der frühen Bereitschaftsprüfungen bleiben gleich. Die
originale Ladeanforderung und Konstruktorfolge sind für diesen Code neu geprüft.

## Reproduktion und verbleibender Anschluss

```sh
PYTHONPATH=. python3 -m e120_lab.baseline_admission \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-baseline-admission
PYTHONPATH=. python3 -m e120_lab.baseline_formats \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-baseline-formats
```

Die grundlegenden Eingabeaufträge entstehen in diesen Tests weiterhin durch
den begrenzten Packer-Laboraufbau. Originale SourceOwner-Konstruktoren laufen,
ihre Heap-Zuteilung wird aber modelliert. Die nächste Integration muss einen
geeigneten tatsächlichen Auftrag und Taskzeitpunkt liefern, Owner anlegen und
deren Lebensdauer einschließlich fehlgeschlagener Initialisierung und Reload
verwalten. Die komplizierteren ursprünglichen Owner-Wege `0x6048327a` und
`0x6047fd3d` werden durch diese Routine nicht als vollständig ausgeführt erklärt.
Menüauswahl, dauerhafte Speicherung, weitere Regler, Pixelwirkung sowie
physischer Speicher-/Lade-/Recovery-Nachweis bleiben offen. Kein Kamerazugriff.
