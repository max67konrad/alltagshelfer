# Release Notes – Alltagshelfer v0.14.0

## Ziel

Weniger Taps und weniger Serverlast im Alltag. Es ist ein kleines bis mittleres **Funktionsupdate** auf v0.13.0, kein Neubau. Bisherige Daten bleiben erhalten, alte Codebestandteile weiterhin dormant. **Keine Datenbankmigration, keine geänderten Secrets, keine neuen Container.**

## Neu

- **Schnellerfassung von überall:** zentraler Plus-Button, mobile Bottom-Sheet, Auswahl Aufgabe / Erinnerung / Notiz, optional Zusatzfelder. Speichert über bereits bestehende v0.13-APIs.
- **Erinnerung ohne Umwege:** Voreinstellungen `in 1 Stunde`, `in 3 Stunden`, `morgen 9 Uhr`; anpassbarer Zeitpunkt; zusätzliche Notiz; kein Groq-Aufruf für die Erfassung nötig.
- **Heute 2.0:** Fokus auf überfällige Aufgaben, fällige Erinnerungen und nächsten Kalendertermin. Aufgabe direkt abhaken und Erinnerung um 1 Stunde verschieben.
- **Snooze:** Auf der Erinnerungsseite auch +15 Minuten oder +1 Stunde.
- **Anpassbare Startseiten-Kacheln:** Kalender, Aufgaben, Erinnerungen und Homelab in Einstellungen aus-/einblenden. Nur UI-Flags im lokalen Browser-Speicher (keine personenbezogenen Inhalte).
- **Mobile Details:** iPhone-taugliche 16px-Eingabefelder (vermeidet automatisches Zoom), besser erreichbare Schnellaktionen, Feedback nach Speichern, Netzwerkhinweis.
- **Automatisches Nachladen:** Wenn die App nach mindestens drei Minuten im Hintergrund wieder sichtbar wird; keine dauernden Hintergrundabfragen. Manuelles Aktualisieren möglich.
- **Frontend kleiner:** Nicht benötigte Seiten werden erst beim Aufruf geladen (Route Code-Splitting via React.lazy).
- **ProxMenux effizienter:** drei unabhängige API-Abfragen parallel statt nacheinander, serverseitiger 60-Sekunden-Cache, Verlaufscache 30 Sekunden und Fehler-Backoff. Nur Read-only.
- **Push-Worker ohne Geräte sparsamer:** Wenn noch kein Web-Push-Gerät registriert ist, werden fällige Erinnerungen nicht unnötig ausgelesen.
- **Legacy-Bereiche weniger Startlast:** alte Ideas-/Business-/News-/Projekt-Router werden erst importiert, wenn `FEATURE_LEGACY_ENABLED=true` gesetzt ist. Ihre Dateien und DB-Tabellen bleiben erhalten.
- **Nginx-Login-Fix enthalten:** `Host $http_host` und `X-Forwarded-Host` verhindern den in v0.13 aufgetretenen Origin-Konflikt nach Neuinstallation.
- **Manifest Shortcuts** für Aufgabe, Erinnerung und Notiz in kompatiblen Browsern (iOS-Unterstützung variiert).

## Unverändert

- iCloud/CalDAV, Telegram, Groq und Proxmox-Integration
- vorhandene Benutzerkonten, Chatverlauf, Aufgaben, Ideen, Projekte und Notizen
- Push-VAPID-Schlüssel, vorhandener Push-Worker (Web Push erst mit HTTPS)
- Docker-Compose-Projektname `ideas-ai` und PostgreSQL-17-Volume
- WireGuard-Zugriff auf `http://10.10.10.5:3000`

## Tests

- Backend: 36 Pytest-Tests bestanden (inkl. 3 neue ProxMenux-Tests). Ein vollständiger API-Integrationstest benötigt die Docker-Runtime und die Serverkonfiguration.
- Python: `compileall` erfolgreich.
- Geänderte TypeScript-Dateien: Transpile-/Syntaxdiagnosen erfolgreich.
- **Nicht vollständig geprüft:** der reale `tsc -b && vite build`, da die npm-Registry in der Erstellungssitzung nicht erreichbar ist. Dieser Schritt wird beim `docker compose build frontend` auf dem Zielserver durchgeführt. Vor dem Neustart muss der Build fehlerfrei abgeschlossen sein.

## Bekannte Grenzen

- „Widgets“ sind Kacheln innerhalb der App. Für echte iOS-Home-/Lock-Screen-Widgets ist native WidgetKit-Entwicklung nötig.
- HTTP über WireGuard erlaubt weiterhin kein Web Push. Telegram bleibt der Benachrichtigungskanal, bis eine HTTPS-Origin eingerichtet ist.
- ProxMenux muss auf deinem Proxmox-Host bereits laufen und in `.env` mit read-only API-Token konfiguriert sein.
