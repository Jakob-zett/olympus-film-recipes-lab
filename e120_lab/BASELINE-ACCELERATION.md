# Neutraler 1116-Byte-Baseline-Request

Der neue [Baseline-Seed-Nachweis](evidence/baseline-seed.json) zeigt, dass ein
neutraler 1116-Byte-Seed vier Format-/Farbraumfälle durch den nativen Baseline-
Aufbau führen kann. Das ist eine belastbare Offline-Beschleunigung, aber noch
kein belegter Ersatz für den Kamerapfad.

Der Seed läuft bewusst ohne Bildpointer durch die Originalselektoren und wird
vor der Verarbeitung wieder entfernt. Die Probe belegt dadurch genau die
neutrale Baseline-Erzeugung und den späteren privaten Verarbeitungsweg; sie
belegt nicht die automatische Startup-/Myset-Erzeugung.

Damit ist ein neutraler Seed als **wiederverwendbare Labor-Fixture** belegt.
Nach Neustart, Myset-Wechsel oder echter Kamera-Allokation bleiben Datei-/Task-
Zustellung, Cache-Invalidierung, Besitzerlebensdauer und Aufnahmezeitpunkt offen.

Beschleunigung daher so verwenden: Seed einmal erzeugen, Hash und die vier
nativen Fälle protokollieren, danach für Parametervergleiche wiederverwenden.
Vor einem Kamera-Test müssen Startup, Myset-Hook, Speicher-/Reload-Lebensdauer
und Recovery separat qualifiziert werden. Ein Seed allein ist keine
Kamera-Freigabe.
