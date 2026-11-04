# E120: Grenze der aktuellen Offline-Qualifikation

Stand: 4. November 2026. Das vollständige Ziel bleibt unerreicht. Kein
Kamerazugriff, kein Flash, keine Installation und keine Ladefreigabe.

## Gesicherter Arbeitsstand

Der [Format11-Review](../generated/E120-OEM-Review-fb6b2320ee2e-debug-register-review/README.md)
ist unabhängig neu gebaut und zurückgelesen: 53 Dateien, 132 aktuelle
Quellbindungen, acht bestandene Review-Regressionstests. Main-Kandidat
`fb6b2320ee2efe2c85ae71d5b6d6a410a5247602b7e737abdbca3475dceebede`,
Container `96ecf0fd58daa4f67cce9188542401c07f9ac33a60bf360be31eaa4b9a7cec0d`.
Die letzten Runden haben die Qualifikation verändert, nicht die Kandidatenbytes.

Zwei feste technische Definitionen sind an originale Picture Modes und
Myset-Bankdaten gebunden. Farbe/HSL, Ton, WB und Korn haben native
Einzel-Verbrauchernachweise. A/B-Konverter und Prepare kehren zurück; der
WB-Quellshift wird wiederhergestellt. Das beweist keinen vollständigen
Kameralook, keine Fuji-Parität und keinen fertigen Kameraeditor.

## Wiederkehrende echte Blocker

| Fehlender Vertrag | Aktuelle Evidenz und Grenze | Was nicht als Ersatz zulässig ist |
|---|---|---|
| Vollständiger Bildpfad | Gekoppelte Konfiguration stoppt bei `0x60134383`; Stock genauso. Caller/Registerfluss ist belegt, E120-UDF-Operation nicht | Geratene IEEE-Werte, NOP, Architekturwechsel allein wegen anderer Disassembly |
| Laufender Myset-Peer | Original-Wait erreicht den fremden Inbox-Read `0xa1c64b70`; native kalte Inbox-Schreiber sind bekannt, tatsächlicher Peer-Lifecycle nicht | Startup-FF als laufenden Zustand, erfundener Zähler, ACK/Reply oder weiterer allgemeiner RTOS-Nachbau |
| Physische Platzierung/Kohärenz | Logischer Transfer stimmt; 18 Referenzen offen. Das Register-API heißt im Firmwaretext `per_dbg_sup_setting`; strikter Einstieg verlangt Zustand von `0x99700000` | Debug-Support-Register als Cache-/MPU-Beweis; angenommene Nullen/Ready-Bits; numerischen Abstand als Speicherbesitz ausgeben |
| Zustellung und Rückweg | SD-Array und Task95 sind belegt. Zwei begrenzte Callerpfade liefern keinen tatsächlichen Aktivierungs-/Boot-/Recoveryvertrag | PEN-F-Rettungsweg, historische Dateinamen oder Taskregistrierung als E120-Rückfallgarantie |
| Gerätebasis | Nutzer zuletzt1.2; untersucht wird exakt1.4 | 1.4-Adressen auf1.2 anwenden oder einen offiziellen Übergang als ausgeführt behandeln |

Diese Plattform-/Wiederherstellungsgrenze ist in den aufeinanderfolgenden
Zielrunden mit den Commits `6c41f6e`, `da420bd` und `6efb561` ausdrücklich
offen geblieben. Jede Runde hatte begrenzte neue Teilnachweise; keiner
ersetzt die fehlende externe Voraussetzung. Jetzt sind auch die vereinbarten
Register-/Callerproben und die gezielte Primärquellensuche abgeschlossen.
Die zusätzlichen exakten Suchen nach `per_dbg_sup_setting` sowie
`99700000` mit Debug-Controllerbezug lieferten keine Ergebnisse.

## Warum weiteres unverändertes Durchtesten nicht hilft

Der strikte Controlleraufruf hält vor dem ersten Hardware-Read. Der isolierte
Writer beweist nur Adress-/Datenfluss. Die vollständige Callback-/ISP-/JPEG-
Kette bleibt deshalb ebenso offen wie physische Sichtbarkeit und Rettung.
Weitere Probes mit angenommenem Controller-/Peerzustand würden den geforderten
Nachweis durch ein anderes, leichter bestehendes Modell ersetzen. Die Kamera
anzusprechen oder einen riskanten Updateversuch zu starten ist nicht genehmigt.

## Voraussetzung für eine sinnvolle Wiederaufnahme

Neue belastbare E120-spezifische Hersteller-/Siliziumunterlagen oder
unabhängig reproduzierbare Hardwareevidenz müssen die fehlenden Operationen,
Speichereigenschaften und den Rettungs-/Startvertrag schließen. Ein geplanter
Hardwareversuch wäre ein eigener, konkret zu prüfender und separat
freizugebender Schritt; dieser Stand autorisiert ihn nicht. Vor einem solchen
Schritt wäre außerdem die tatsächliche Firmwareversion erneut festzustellen.

Danach sind sämtliche elf offenen Review-Anforderungen neu zu prüfen. Der
vollständige Myset-/Bildablauf, Profilabstimmung und freie Parametrierung werden
nicht umdefiniert oder als erledigt markiert. Das Ziel ist blockiert, nicht
abgeschlossen.
