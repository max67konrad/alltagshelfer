# Alltagshelfer v0.22.0 — Liquid Glass & Darstellung

## Was neu ist

- Ruhige, mehrschichtige Oberflächen für Heute, Navigation, Kalender, KI-Chat, Einstellungen und weitere aktive Seiten; kein zusätzlicher JavaScript-Animations- oder Tracking-Code
- Systemabhängiger Hell-/Dunkelmodus sowie manuelle Auswahl unter **Einstellungen → Design & Darstellung**
- Optional weniger Transparenz und Blur für ältere Geräte
- Bestehendes iPhone-Layout mit Safe Areas bleibt erhalten
- Standardmäßige Bewegungseinschränkungen des Betriebssystems werden respektiert
- Safari/PWA-Statusleistenfarbe wird nach dem Laden an die Theme-Auswahl angepasst

## Performance und Sicherheit

- Große Karten sind **ohne** teuren Backdrop-Blur gestaltet. Ein begrenzter Blur bleibt bei Header, mobiler Navigation und Dialogen.
- prefers-reduced-motion, prefers-reduced-transparency, fehlendes backdrop-filter und ein manueller Reduziert-Schalter werden berücksichtigt.
- Die UI-Präferenzen liegen ausschließlich im lokalen Speicher dieses Geräts. Keine neuen API-Aufrufe, keine Datenbankmigrationen, keine Berechtigungsänderungen.
- Legacy-Code bleibt deaktiviert. Die vorhandenen Funktionen werden nicht verändert.

## Reihenfolge der Pull Requests

Dieser Branch basiert auf **v0.21, PR #9** (Schnellerfassung). Zuerst PR #9 mergen, danach den hieraus erstellten v0.22-PR. Vor Produktivübernahme Build/CI prüfen.

## Testcheckliste

1. iPhone PWA (Safari) und Desktop: **Heute**, **Assistent**, **Kalender**, **Aufgaben**, **Erinnerungen**, **Notizen**, **News**, **Homelab**, **Einstellungen** öffnen.
2. In Einstellungen zwischen Automatisch/Dunkel/Hell wechseln; jede Oberfläche muss lesbar bleiben.
3. Seite neuladen, App schließen/öffnen, Betriebssystemmodus wechseln (im Modus Automatisch).
4. „Glaseffekte reduzieren“ aktivieren: Blur verschwindet, Inhalte bleiben sichtbar.
5. prefers-reduced-motion einschalten: keine störenden Animationen.
6. Schnellerfassung und Strg+K öffnen; Preview, Formulare und Rückkehr zur Heute-Ansicht prüfen.
7. Backend-Dienste und Datenbank unverändert lassen. Die Änderung betrifft nur das Frontend.

**Wichtig:** Die reine Code-Änderung bestätigt noch keine gemessene Laufzeitverbesserung. Ein gesondertes Performance-Release folgt.
