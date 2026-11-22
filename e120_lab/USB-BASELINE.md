# E120: rein lesende USB-Basisprüfung

Stand: 22. November 2026. Der Nutzer hat die Kamera angeschlossen und dem
Fortsetzen der Geräteabfrage zugestimmt. Die Freigabe umfasst Modell,
gemeldeten Versionsstand und angebotene USB-Funktionen. Sie umfasst keine
Installation, Aufnahme, Einstellungsänderung oder Untersuchung von Bilddateien.

## Tatsächlich beobachtet

Aus dem von macOS bereits gefüllten IORegistry-Gerätebaum:

| Merkmal | Beobachtung |
|---|---|
| Hersteller / Modell | `OLYMPUS` / `E-M10MarkII` |
| USB Vendor-ID | `0x07b4` |
| Verbindung zuerst | Product-ID `0x012e`, Massenspeicher-Treiber vorhanden |
| Nach Auswahl von MTP durch den Nutzer | Product-ID `0x012f`, vorherige Massenspeicher-Treiber nicht mehr vorhanden |
| USB `bcdDevice` | `0x0100`; nicht als installierter Firmwarestand interpretiert |
| Kamerafirmware | Aus der IORegistry nicht festgestellt; bisheriger Nutzerbericht: 1.2 |

Anschließend ist die einzelne `GetDeviceInfo`-Abfrage über ImageCaptureCore
erfolgreich abgeschlossen: Hersteller `OLYMPUS`, Modell `E-M10MarkII`,
`standardVersion` 100, `DeviceVersion` **`1.00`**. Die gemeldete Versionsangabe
wird ausdrücklich nicht als verifizierter Firmwarestand gewertet. Die bisher
vom Nutzer genannte 1.2 bleibt eine andere, noch nicht hier bestätigte Angabe.

Die Kamera meldet 20 Operationscodes. Die Anwendung hat nur `0x1001`
angefordert und keine Sitzungsöffnung angefordert. Die bloße Nennung von Property-
Schreibbefehlen in der Antwort belegt weder frei einstellbare Bildparameter
noch einen Zugriff auf die internen Rezeptregler; solche Befehle wurden nicht
ausgeführt. Die vollständige, von Seriennummern und Transport-Rohdaten befreite
Beobachtung steht in [usb-device-info.json](evidence/usb-device-info.json).

Die IORegistry-Abfragen senden selbst keine Kamera-, SCSI- oder PTP-Befehle.
Seriennummer, Laufwerksinhalte, Bilddateien, Geräteadresse und Standortkennung
werden nicht in den Bericht übernommen. Die Umschaltung des USB-Verbindungstyps
hat der Nutzer am Kameradisplay vorgenommen.

## Implementierter begrenzter Zugriff

Das native macOS-Framework ImageCaptureCore kann unterstützte Kameras finden
und PTP-Passthrough anbieten. Die implementierte Abfrage besteht ausschließlich aus
dem standardisierten `GetDeviceInfo` (`0x1001`). Kein frei wählbarer Opcode,
keine Vendor-Erweiterung, kein Dateizugriff und keine manuell geöffnete Sitzung.
Eine Sitzungsöffnung wird ausgelassen, weil das Apple-SDK daran die Auflistung
der Kamerainhalte knüpft. Bei fehlender Unterstützung oder Fehlern wird
abgebrochen; es gibt keinen automatischen Wechsel auf einen umfassenderen Weg.

Eine gegebenenfalls zurückgegebene `DeviceVersion` ist gemeldete Metadaten-
Evidenz. Sie ist kein Firmware-Dump und bestätigt keine Übereinstimmung mit
der exakten offiziellen 1.4-Datei oder dem experimentellen Kandidaten.

Der Firmware-Hack, seine Speicherplatzierung, Ladefähigkeit, Körnung und
JPEG-Wirkung sind hierdurch nicht kameraseitig getestet.

## Reproduktion und Tests

Das Tool ist [usb_device_info.swift](usb_device_info.swift). Es verwendet
ausschließlich Foundation und ImageCaptureCore. Ohne Argumente erfolgt nur
die Geräteerkennung. Nur `--get-device-info` erlaubt den einen festen PTP-
Befehl; andere Argumente werden vor dem Erzeugen des Gerätebrowsers abgewiesen.

```sh
mkdir -p generated/usb-baseline
swiftc -swift-version 5 -module-cache-path generated/usb-baseline/swift-cache \
  e120_lab/usb_device_info.swift -o generated/usb-baseline/device-info
generated/usb-baseline/device-info --self-test
# Nur bei ausdrücklich freigegebener Geräteabfrage:
generated/usb-baseline/device-info --get-device-info
```

Der isolierte Selbsttest ruft keine Geräte-API auf. Vier gültige Antwortformate
bestehen; sämtliche 127 abgeschnittenen Daten-Präfixe werden zurückgewiesen.
Der Test prüft auch das Entfernen der Seriennummer, die Abweisung mehrdeutiger
Antworten und die Unterscheidung von Mark II und Mark III. Die Hardware-
Beobachtung bindet den tatsächlichen Quell- und Binärhash. Diese Softwaretests
qualifizieren weder den Firmware-Hack noch einen physischen Updateweg.

## Quellen

- [Offizielles E-M10-II-Handbuch](https://download.omsystem.com/pages/inst/em10m2/manual_em10m2_ENU.pdf), Seite 122: USB-Auswahl Speicher/MTP/Drucken.
- [Apple: PTP-Anfrage über ImageCaptureCore](https://developer.apple.com/documentation/imagecapturecore/iccameradevice/requestsendptpcommand(_:outdata:completion:)). Zusätzlich geprüft: lokale macOS-27-SDK-Header `ICDevice.h`, `ICDeviceBrowser.h` und `ICCameraDevice.h`.
- [libgphoto2: standardisierte PTP-Operationen](https://github.com/gphoto/libgphoto2/blob/master/camlibs/ptp2/ptp.h): `GetDeviceInfo` = `0x1001`; keine Bibliotheksinstallation oder -ausführung.
