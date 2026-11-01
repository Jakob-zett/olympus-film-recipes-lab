# E120 Myset-Hook-Vertrag

Der kurze Native-Probe-Lauf (`myset_hook_contract.py`) untersucht nur die
Rückkehrgrenzen des originalen E120-Codes. Er führt keinen vollständigen
Myset-/Belichtungspfad aus und behauptet keinen Kamerafortschritt.

## Befund

Die Stock-Bytes werden an drei Tail-Fenstern bytegenau geprüft:

- `0x6029921b`: Nach dem Call auf `0x6029ec2d` wird `d3` nach `d0` kopiert,
  auf 16 Bit erweitert und zurückgegeben. Der direkte Callee-Rückgabewert in
  `d0` wird also nicht direkt weitergereicht; `d3` wurde vor diesem Aufruf auf null gesetzt und wird durch dessen
  Register-Sicherungsmaske erhalten. Eine frühere Schreibsperre nimmt einen
  anderen Zweig und kann weiterhin Status 1 liefern.
- `0x60299260`: Der Shortcut-Tail löscht `d2` und gibt `0` zurück.
- `0x6029936c`: Der normale gemeinsame Tail löscht `d3` und gibt `0` zurück.

Kleine Fortsetzungsproben setzen ausschließlich den bereits zurückgekehrten
Callee-Zustand in den dokumentierten Registern und führen den Tail bis zum
ABI-Return aus. Sie führen den Callee nicht aus. Alle drei geprüften Fortsetzungen verwerfen die hypothetischen Callee-Werte
`0`, `1`, `0x9ec3` und `0xffffffff` und liefern null. Stack und gesicherte
Register werden mit dem tatsächlichen C0-Aufrufrahmen kontrolliert. Dies
behauptet nicht, dass die tieferen Funktionen selbst `d0` als Fehlerstatus
definieren; dafür ist ihre tatsächliche Abschlusssemantik zu klären.

## Integrationsregel

Ein Hook auf UI-Status, Shortcut-Flag oder den direkten `d0`-Return ist nicht
ausreichend. Die private Rezeptveröffentlichung darf erst an einen tieferen,
nachweislich abgeschlossenen Settings-/Belichtungszustand gebunden werden.
Die spätere [verbundene Probe](EXPOSURE-SLOT-STATE.md) qualifiziert diesen
früher fehlenden Zustand inzwischen, erreicht aber ebenfalls keinen kompletten
Rücklauf. Ihr aktueller Stopp liegt bei `0x6059cfaf`.

Die Probe pinnt die Stock-E120-Datei, den Native-Probe-Quelltext, den UI-Trace
und die Emulator-Binärdatei. Beschädigte Tail-Bytes werden vor Ausführung
abgewiesen. Es gibt keinen Kamera-, Netzwerk- oder Firmware-Schreibzugriff.
