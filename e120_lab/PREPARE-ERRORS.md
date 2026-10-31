# Fehlercode nach Prepare-Aufräumen erhalten

[Implementierung](prepare_errors.py), [Adapter](asm/preset_auto_prepare.s).
[Prüfbericht mit 15 Fällen](evidence/prepare-errors.json).

Der vorherige Adapter legte einen nichtnull Prepare-Rückgabewert auf `SP+0`
ab und rief danach `snapshot_drop` auf. Dieser Platz ist die Rücksprungablage
des verschachtelten Aufrufs. Der anschließende Load las deshalb die
Rücksprungadresse statt des ursprünglichen Fehlers. Ein eingespeistes `0x9ec4`
kam im Einzeladapter als `0x1bf0005b` zurück. WB-Rücknahme und Freigabe liefen
trotzdem; eine reine Leak-Prüfung hätte den Fehler nicht erkannt.

Die Korrektur verwendet `SP+8` innerhalb des eigenen reservierten Frames.
Nur die zwei Displacement-Bytes von Store und Load ändern sich. Die Codegrößen
bleiben 116 Bytes für den Adapter und 2100 Bytes für das bisherige gemeinsame
Bundle. Die neue SHA-256 lautet:

- Adapter: `8e4580d6e5f888bd1736f86e0c9a77b9bcc1f793b3bb6afb9750b9949fba2c29`
- Bundle: `c5e8de9433bd586cd7cf414ee45032c0600dfcc509c9a770060f3cb92f01dcae`

## Gezielte native Gegenproben

Je fünf Fälle laufen am Einzeladapter, am tatsächlich verlinkten Bundle-Einstieg
und über den ursprünglichen Caller-Ausschnitt mit Bild-zu-Job-Adapter:

| Fall | Erwartetes Verhalten |
| --- | --- |
| Prepare-Rückgabe 0 | Rezept bleibt gebunden; kein Cleanup-Free. |
| Rückgabe `0x9ec4`, `0x9ec6` oder `0xffff` | Exakter Fehler bleibt erhalten; private Kopie wird genau einmal freigegeben; Tail/Bindung werden geleert; ursprüngliche WB-Shifts werden wiederhergestellt. |
| Vorheriger Code mit Rückgabe `0x9ec4` | Fehler wird reproduzierbar durch die Rücksprungadresse ersetzt. |

Die negativen Varianten werden durch genaues Zurücksetzen der beiden
Displacements erzeugt. Ihre vollständigen Codehashes müssen exakt zu den
vorherigen Adapter-/Bundle-Artefakten passen. Alle Fälle prüfen Stack und
gesicherte Register. Die Bild-zu-Job-Gegenprobe beginnt mit einer bereits
gehörenden Jobkopie; ihr Bild-Acquire-Zweig wird nicht erneut ausgeführt.

**Grenze:** Prepare wird am Eintritt angehalten und erhält den erklärten
Rückgabewert als Testeingabe. Das prüft Fehlerweitergabe und native
Snapshot-Bereinigung, keinen realen Prepare-Fehlerauslöser oder teilweise
angelegte interne Pixelressourcen. Die Null-Rückgabe ist nur eine
Kontrollfluss-Gegenprobe, kein erfolgreicher Bildauftrag. Das Free der eigenen
Kopie ist ein begrenztes Hostmodell mit sofortigem Entfernen der Speicherregion.
Auch der Bundle-Fall lädt keine physische Firmware.

```sh
python3 -m e120_lab.prepare_errors \
  --stock firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN \
  --out generated/prepare-errors-new
```

Der Fehler ist für die spätere automatische Presetübernahme relevant:
Eine abgebrochene Verarbeitung darf keinen zufälligen Code aus dem
Aufräumaufruf weiterreichen. Weitere vollständige Capture-/Abbruchpfade
bleiben gesondert zu qualifizieren.
