# Neue Bildaufträge während eines Rezeptwechsels abweisen

Die bereits an den originalen Producer-Eingang `0x60237ce2` angeschlossene
Bereitschaftsprüfung berücksichtigt jetzt zusätzlich den eigenen Laufzeitzustand.
Bei Stop (3), Auswahl (4) und Zuständen ab 7 einschließlich Pending, Finish und
spätem Fehler wird für eine neue, noch ungebundene Bildzeile `0x9ec2` festgehalten.
Der vorhandene Prepare-Anschluss gibt diesen Fehler weiter, bevor Original-
Prepare startet oder eine private Jobkopie angelegt wird.

Bereits gebundene Bildrezepte und frühere Fehler bleiben unverändert. Eine
gültige originale Metadatenzuordnung mit gesetztem Flag 4 ist Voraussetzung
für den Eintrag. Prüfung und Eintrag erfolgen mit lokal gesperrten Interrupts;
der ursprüngliche Interruptzustand wird danach wiederhergestellt. Der übrige
Producer-Präfix wird mit den ursprünglichen Argumenten ausgeführt.

Idle/Ready sowie Start, Bankinstallation und Dateiimport erhalten ihren
bisherigen Weg. Installation und Import dürfen ohnehin keine aktive private
Auswahl ersetzen. Diese Abzweigung erzeugt weder ein neues Menü noch einen
Myset-Aufruf; sie bereitet die sichere Verbindung damit vor.

## Nachweise

Der [Transaktionslauf](evidence/preset-transaction.json) bestätigt sechs Fälle:

- Zustände 4, 7, 8, 9 und 3: neuer Bildauftrag erhält `0x9ec2`, kein Eintritt
  in Original-Prepare und keine private Snapshot-Allokation.
- Ein zuvor durch echte abgewiesene Payload-Allokation erzeugtes `0x9ec3`
  bleibt bei erneutem Producer-Aufruf in Zustand 7 erhalten.
- Ein bereits gebundenes Bild wird während Pending nicht neu gebunden oder
  beschädigt. Beide zuvor aufgenommenen Rezeptkopien bleiben nach Teardown
  durch ihre drei Farb-/Korn-Konfigurationsstufen verarbeitbar.
- Auswahl, Finish und Stop werden für Interleave-Tests an konkreten nativen
  Grenzen angehalten. Der zusätzliche Bildauftrag läuft mit einem getrennten
  Stack. Die unterbrochenen Parent-Frames bleiben bytegleich und setzen ihre
  ursprüngliche Ausführung fort.
- Nach Stop verhält sich ein neuer ungebundener Producer-Aufruf wieder normal.

Die Python-Helfer für Producer, ART-Variante und Prepare verwenden dafür jetzt
den jeweiligen Harness-Stack statt einer fest eingebauten Stackadresse. Der
gewöhnliche Stack bleibt unverändert; das ist eine Korrektur des Testaufbaus,
keine Änderung von Kamera-Stackadressen.

[`capture_gate_abi.py`](capture_gate_abi.py) vergleicht ergänzend die vollständigen
Register einschließlich PSW/MDR sowie Caller-Frame und Metadaten direkt am
originalen Fortsetzungspunkt. Der [ABI-Lauf](evidence/capture-gate-abi.json) besteht für acht Fälle, darunter
aktivierte/deaktivierte Interrupts, vorhandene Bindung und vorheriger Fehler.

## Platzierung und Grenzen

Die S2-Gates wachsen von 342 auf 419 Bytes, der S3-Code bleibt 7560 Bytes groß.
Die neue Readiness-Gegenprobe lässt die Laufzeitdaten bei gesetztem Ready-Bit
fehlen und erwartet einen exakten Lesefehler. Mit ausschließlich bereitgestelltem
Ready-Zustandswort, aber fehlendem S3-Code, muss die Ausführung am eigentlichen
Erweiterungsziel fehlschlagen. Kein späterer Firmwareabschnitt wird dafür
stillschweigend als verfügbar angenommen.

Die aktualisierte Referenzprüfung findet weiterhin 47 Rohmuster, davon 33
klassifiziert und 14 offen. Das ist keine Freigabe des physischen Speicherplatzes.

Der Original-Jobkonstruktor kann vor dem Prepare-Fehler bereits laufen; diese
Änderung ist kein nachgewiesener früher Shutter-/UI-Busy-Mechanismus. Kalte
Korn-Texturerzeugung, vollständiger Capture-Producer, echtes RTOS/Inter-CPU-
Verhalten, sichtbare Kamerafehlermeldung und erfolgreiche JPEG-Ausgabe bleiben
offen. Kein Kamerazugriff oder installierbarer Firmware-Export.

```sh
PYTHONPATH=. python3 -m e120_lab.preset_transaction \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-transaction-capture
PYTHONPATH=. python3 -m e120_lab.capture_gate_abi \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-capture-gate-abi
```
