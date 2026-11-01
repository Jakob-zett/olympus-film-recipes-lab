# Originale Exklusion im Myset-/Belichtungspfad

[`kernel_exclusion.py`](kernel_exclusion.py) führt `0x60088483` und
`0x600884cc` einschließlich ihrer ursprünglichen Kernelaufrufe aus.
Die Wrapper werden weder übersprungen noch durch einen opaken Erfolgstoken
ersetzt. [Prüfbericht](evidence/kernel-exclusion.json).

## Originale Konfiguration, ausdrücklich deklarierte Laufzeit

Der CPU0-Bindungsausschnitt `0x60032a3f..0x60032a53` setzt den echten
Konfigurationszeiger `0x60041410` bei `0x8ff00004`. Die benutzten Adressen
für Kontextflags, Dispatchflags, gespeicherte PSW, Queue und Taskzeiger
werden gegen diese Originalkonfiguration geprüft. Der ursprüngliche Store
bei `0x600727c2` erzeugt den Marker `0x77777777`.

**Das Ausführen dieser Stores ersetzt keinen vollständigen Boot.** Die Probe
deklariert einen CPU0-Task ohne Interruptverschachtelung, anstehende Callbacks
oder Inter-Core-Nachrichten. Der Taskzeiger stammt aus dem ersten Original-
Tabelleneintrag; er wird zugleich als erster bereiter Task gesetzt. Das ist
keine Feststellung, welcher Kameratask den Myset-Aufruf tatsächlich ausführt.
Die Gate-Byte-Rücklesung ist ein ausdrücklich konfliktfreies Speichermodell,
kein Nachweis physischer Arbitration oder gleichzeitiger CPUs.

## Native Fälle und Gegenproben

- Drei anfängliche PSW-Kontrollwerte (`0x800`, `0xd00`, `0xf00`) durchlaufen
  die Task-Sperre mit Argument 5. Dispatchflags werden gesetzt und wieder
  gelöscht; Interruptkontrolle und Gate werden wiederhergestellt.
- Ein verschachtelter Aufruf mit Argument 3 übernimmt die äußere Dispatch-
  Sperre nicht. Seine Rückgabe löst nur die innere Maskenänderung; erst die
  äußere Freigabe entsperrt den Dispatcher.
- Ein deklarierter Interruptkontext nimmt keine Task-Sperre in Besitz.
- Mit Bootmarker 0 ist kein Kernelkonfigurationszeiger nötig: nur die lokale
  Maske wird geändert. Genau deshalb darf dieser leichtere Pfad nicht als
  Beleg für den laufenden Task verwendet werden.
- Bei gesetztem verbietendem Kontextbyte liefert der native Dispatch-Aufruf
  `-25` (`0xffffffe7`). Der äußere Wrapper setzt dennoch sein Token-Tag.
  Das Tag allein ist daher kein Erfolgsnachweis. Dieser Kontext wird nicht
  für den verbundenen Myset-Lauf verwendet.
- Wird ein anderer Task an die Ready-Spitze gesetzt, stoppt die Gegenprobe
  vor `0x60036617`. Ein tatsächlicher Taskwechsel wird nicht erfolgreich
  simuliert und nicht als erledigt gemeldet.

## Geschützter Snapshot und verbundener Lauf

Der erste Verbraucher kopiert vier Bytes ab `0x618a9e4a` innerhalb der
Originalexklusion. [`exposure_snapshot.py`](exposure_snapshot.py) prüft den
originalen Vier-Byte-Writer sowie den Sechs-Byte-Resultat-Reader mit
unveränderten Nachbarbytes. [Nachweis](evidence/exposure-snapshot.json).

Für `--snapshot-startup` wird ausschließlich für die zehn Bytes
`0x618a9e44..0x618a9e4e` der zuvor nativ nachgewiesene Startup-Clear-Auftrag
als erfolgreich angenommen. Der laufende Writer oder aktuelle Kameradaten
werden damit nicht behauptet. Der Inhalt wird vor Beginn des Myset-Cores
bereitgestellt; es wird kein hängender nativer Aufruf nachträglich repariert.

Die Fortsetzung benötigt außerdem den 36-Byte-Block bei `0x618a1d18`.
Die originale Routine `0x6058aac1` kopiert ihn aus einem Aufruferpuffer;
`0x6058aad7` liest ihn vollständig aus. `0x6058aab8` verändert nur sein
erstes Byte. Zwei vollständige Kopierfälle und sechs Flagänderungen bestätigen
Umfang und Nachbarbytes. [Nachweis](evidence/exposure-processing-snapshot.json).
Die Kopierer werden dabei auch mit nichtzero Daten geprüft; deren semantische
Bedeutung wird nicht aus den Testmustern abgeleitet.

Das aktuelle `--snapshot-startup`-Szenario umfasst nun zusätzlich genau diese
36 Bytes. Auch sie liegen im nativ nachgewiesenen Bulk-Löschauftrag. Es bleibt
eine ausdrücklich deklarierte Wirkung des erfolgreichen Startup-Clears,
kein beobachteter aktueller Kamera- oder fertig berechneter Verarbeitungszustand.

Der frühere [verbundene Lauf](evidence/myset-exposure-kernel-snapshot.json) führt
11.359.511 Originalinstruktionen aus und stoppt anschließend beim Lesen des
Halbworts `0x618a1d18` bei `0x6058aae0`. Zu diesem Zeitpunkt sind die drei
Kontextbytes, die Dispatchflags und das Gate wieder null. Die frühere
Exklusion ist also tatsächlich verlassen, aber der gesamte Original-Myset-
Aufruf ist noch nicht zurückgekehrt. Die übergeordnete Belichtungs-Sperre
bleibt entsprechend ihrem offenen Ablauf getrennt im Bericht sichtbar.

Die [neueste Fortsetzung](evidence/myset-exposure-object-defaults.json) enthält
zusätzlich den 36-Byte-Snapshot und die originale Kopie von 640 ROM-Defaultbytes
mit abgeleiteten Parametern für den ausdrücklich unregistrierten Objektzustand.
[Zwei Default-Fälle und eine Gegenprobe](evidence/object-parameter-defaults.json)
prüfen diesen begrenzten Aufbau. Der verbundene Lauf stoppt jetzt bei
`0x605a2079` am fehlenden Lesezugriff auf `0x618a8028`. Die längere Ausführung
ist kein Nachweis eines vollständigen Myset-Rücklaufs. Weitere Initialisierung
wird anhand des [Integrationsplans](EXECUTION-PLAN.md) auf ihren Nutzen geprüft.

```sh
PYTHONPATH=. python3 -m e120_lab.kernel_exclusion \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-kernel-exclusion.json

PYTHONPATH=. python3 -m e120_lab.exposure_snapshot \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-exposure-snapshot.json

PYTHONPATH=. python3 -m e120_lab.myset_ui_route --prestage --continue-exposure \
  --exposure-startup-clear --exposure-context --charge-reset --selector-startup \
  --focus-trace-reset --focus-object --kernel-context --snapshot-startup \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/new-myset-kernel-snapshot.json
```

Keine Kamera-/Firmware-Schreibzugriffe. Kein vollständiger RTOS-, Myset-,
JPEG-, Speicherfreigabe- oder Recovery-Nachweis.
