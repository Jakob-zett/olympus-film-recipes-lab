# Empfänger der Anfrage zur Fokusringrichtung

Die [native Probe](focus_receiver.py) ordnet Ziel `0x68`, Kommando `0x16`
der Empfangsschleife bei `0x601c79d3` zu. Die Queue-ID wird aus dem gleichen
Original-Halbwort `0x600410bc` geladen wie auf der Senderseite. Die Tabelle
`0x601c8cac` führt Kommando `0x16` zum Handler `0x6021b143`. Zwei Nachbarwerte
nehmen andere Einträge; Kommando 66 wird vor einem Handler mit `0x4b01`
abgewiesen. [Prüfbericht](evidence/focus-receiver.json).

Der Handler liest zunächst die Take-Zustandsflags. Bestimmte Bitkombinationen
führen vor dem Update zu `0x6021ee79`; auch das Null-Flags-Szenario läuft
weiter zu `0x6021c921`. Es ist kein einfacher No-op oder ein direkt aus dem
angehängten Payloadwort gesetzter Richtungswert.

Die Update-Funktion erstellt über `0x6021c945` einen Schnappschuss aus 142 Bytes
ab `0x61844148` und zwei zusätzlichen Flags. Vier native Kopierfälle belegen
Umfang, Flags, Quellschutz und unveränderte Nachbarbytes. Die Testmuster sind
keine gültigen Kamera-/Objektiveinstellungen und werden nicht in den
Myset-Gesamtlauf eingesetzt.

Das zuvor beobachtete Stackwort `0x35` ist deshalb ausdrücklich nicht als
Fokusrichtung interpretiert. Die nächste Prüfung benötigt die gültige
Take-Konfiguration und den Antwortpfad der weiteren Update-Funktion
`0x6021c21d`. Bis dahin wird diese Anfrage weder bestätigt noch als erledigt
modelliert. Kein Objektiv-, Kamera- oder Firmwarezugriff wurde ausgeführt.
