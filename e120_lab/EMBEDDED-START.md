# Ein Firmware-Aufruf für Grundlage und eingebettete Rezeptbank

[`preset_embedded_start`](asm/preset_embedded_start.s) verbindet den bestehenden
nativen Basisaufbau mit der Installation der eingebetteten Bank. Der Aufrufer
muss keine Aufnahmeauftrags- oder Rezeptpuffer bereitstellen. Beide Eingaben
kommen aus dem gemeinsam geladenen Abschnitt. Ein Kamerastart-/Myset-Ereignis
ruft diese Funktion bisher noch nicht automatisch auf.

Der experimentelle Link bleibt bei Abschnittsende `0x60665000`. Der eigene
Code wächst um 66 auf 7710 Bytes. Der neue Aufruf beginnt bei `0x60663ddc`,
die unveränderliche neutrale Vorlage liegt bei `0x606641e4`, die Bank weiter
bei `0x60664640`. Zwischen Code und Vorlage bleiben 966 Bytes. Die bestehenden
Code-Einstiege und Original-Callsites behalten ihre Adressen. Linker-Endmarker
dürfen sich ändern; die tatsächlichen Funktionseinstiege werden geprüft.

## Aufrufvertrag

Keine Eingabeparameter, Aufrufrahmen `[d2,d3,a2,a3],32`. Zulässig ist bisher
nur ein ausdrücklich serialisierter CPU0-Task mit aktivierten Interrupts,
initialisierter Registry und den bereits vorausgesetzten Originaldiensten.
Die Funktion ist kein statischer Konstruktor und keine Task-/CPU-übergreifende
Sperre. Der künftige Ereignisaufrufer muss andere private Runtime-Änderungen
serialisieren und den Rückgabewert prüfen.

- Schlägt der Basisstart fehl, wird sein Fehler direkt zurückgegeben. Ein
  bereits laufendes System wird dabei weder ersetzt noch gestoppt.
- Schlägt anschließend die Bankübernahme fehl, werden die gerade aufgebauten
  Owner wieder zerstört. Bei erfolgreicher Bereinigung bleibt der ursprüngliche
  Fehlerwert erhalten.
- Verhindert ein fremder Leser die Bereinigung, liefert der Wrapper `0x9ec5`.
  Er meldet dann keinen sauberen Stillstand. Nach Freigabe des Lesers ist eine
  ausdrückliche Bereinigung notwendig.
- Ein erfolgreicher Start wählt noch keinen Look. Auswahl und Rückkehr bleiben
  an den noch offenen Myset-Abschluss anzuschließen.

## Native Prüfung

[`embedded_start.py`](embedded_start.py) installiert den tatsächlich neu
gelinkten Kandidaten im bestehenden Emulatorzustand. Alte Labor-Codeblöcke,
Bank- und Request-Puffer werden für den getesteten Start nicht verwendet.
Der [Prüfbericht](evidence/embedded-start.json) dokumentiert:

- beide unzulässigen CPU-Nummern und ausgeschaltete Interrupts;
- Fehler bei der ersten und zweiten Owner-Allokation;
- ungültigen Modus in der festen Vorlage und beschädigte Bank-Prüfsumme;
- fehlgeschlagene Bank-Allokation mit vollständigem Rückbau;
- sichtbar verweigerte Bereinigung bei einem tatsächlich gehaltenen Leser;
- Wiedereintritt auf separatem Stack während des Original-Konstruktors;
- unveränderten bereits laufenden Zustand bei erneutem Start;
- Erhalt eines Farb-/Ton-/WB-/Kornrezepts am Bild, nachdem Runtime, Owner,
  Seed und eingebettete Bank entfernt wurden.

Die drei nativen Konfigurationsstufen werden erreicht, die eigenen Allokationen
am Ende vollständig freigegeben. Ladeanforderung, Konstruktorfolge, Ready-Bit
und der verschobene Runtime-Zugriff werden auch für diesen Link geprüft.
Physische Ladefähigkeit, gleichzeitige Kameratasks, Myset-Ereignisse und
sichtbare JPEG-Pixel sind dadurch nicht belegt.

```sh
PYTHONPATH=. python3 -m e120_lab.embedded_start \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --engine generated/mulqu-engine/penf-mn103-corrected \
  --manifest generated/mulqu-engine/manifest.json \
  --out generated/new-embedded-start
```

Es entsteht kein installierbarer Firmware-Container. Die drei Bankdefinitionen
sind ausdrücklich technische Testwerte und keine abgestimmten Fuji-Looks.
