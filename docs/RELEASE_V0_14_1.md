# Alltagshelfer v0.14.1 – Hotfix, iPhone und Chatverlauf

## Fixes

1. **Erinnerungen:** Wiederholte Snooze-Schritte beziehen sich auf die zuletzt gespeicherte Fälligkeit. `max(due_at, now) + Minuten`. Gleiches Verhalten in der Erinnerungsseite und im Heute-Fokus, mit deaktivierten Buttons während laufender Requests.
2. **iOS:** Obere Kopfzeile unter der Safe Area fixiert, damit Plus und Einstellungen erreichbar bleiben. Die Chat-Seite bekommt ein eigenes vollflächiges, scrollbares Nachrichtenfenster mit der Eingabe unten, ohne die gesamte Seite beim Scrollen mitzureißen.
3. **Chats:** `assistant_conversations` inklusive usergebundener Konversationen; `assistant_messages.conversation_id` nullable, alte Nachrichten durch Migration 0b7f4d613a52 archiviert. Neue Chats werden erst beim ersten abgeschickten Text in der DB erstellt. Es gibt Listen, Öffnen, Umbenennen und Löschen pro Chat. Groq erhält nur die letzten Nachrichten der jeweiligen Konversation plus Alltagskontext.
4. **iCloud-Diagnose:** Im Kalender Status, letzter Erfolg, letzter Fehler, manuelles Sync und aktiver Kalenderbestand. Deaktivierte externe Kalender bleiben gespeichert, erscheinen aber nicht im normalen Kalenderfeed. Fokus zeigt keinen beendeten Termin als „Nächster Termin“ an.

## Nicht enthalten

- Keine direkte Microsoft 365 / Outlook Calendar Graph-Anbindung ohne Firmen- bzw. Tenant-Berechtigungen. Ein Outlook-Kalender auf dem iPhone erscheint nicht automatisch in iCloud-CalDAV.
- Keine native iOS-WidgetKit-App; bestehende PWA auf HTTP über WireGuard bleibt weiter ohne Service Worker/Web Push.
- Die tatsächliche Ursache einzelner vom Nutzer vermisster iCloud-Termine ist ohne Live-Sync-Status des Servers noch nicht bewiesen. Neue Diagnose-Anzeige erleichtert das Eingrenzen.

## Migration und Kompatibilität

- DB-Schema-Upgrade: `3af4ce9012bc` → `0b7f4d613a52` (additiv; kein Löschen alter Nachrichten).
- Neuer API-Endpunkt `/assistant/chat/conversations`; alte `/assistant/chat/messages` bleiben für Legacy-Kompatibilität vorhanden.
- Nutzerisolierte Chats und keine erzwungene automatische Anlage leerer Chats.
- Docker Compose Name `ideas-ai`, bestehende `.env`, alle Volumes bleiben unverändert.
- Nur Images `api`, `frontend` neu zu bauen; die DB-Migration muss **vor** dem Start der neuen API durchgeführt werden.

## Verifikation

- Backend: 40 Tests bestanden (Chat- und Kalender-Sichtbarkeitstests), Python-Syntax und Alembic-Revision geprüft.
- Geänderte TS/TSX-Dateien durch TypeScript-Transpiler auf Syntax geprüft.
- Ein produktiver Frontend-Build war in der Erstellungsumgebung nicht möglich, da npm-Abhängigkeiten nicht heruntergeladen werden konnten. Vor dem Containerstart auf dem Homelab `docker compose build api frontend` erfolgreich abschließen lassen.
