# UX- und Archiv-Update

Dieses Update baut auf v0.2 auf und benötigt keine neue Alembic-Migration.

## Sichtbare Änderungen

- Ideenliste und Ideendetails scrollen am Desktop unabhängig voneinander.
- Der Chat bleibt weiterhin ganz unten in den Ideendetails.
- Die Nachrichten selbst laufen in einem festen Chatfenster mit eigenem Scrollbereich.
- Beim Laden/Senden springt nur der interne Nachrichtenbereich zur neuesten Nachricht.
- Archivierte Ideen sind aus Ideen, Inbox, Favoriten, Dashboard, Ähnliche-Ideen und Tagesrückblick ausgeblendet.
- Neuer Bereich `/ideas/archive` mit Archivieren/Wiederherstellen.
- Alte Direktlinks zu archivierten Ideen werden automatisch in den Archiv-Bereich umgeleitet.
- Suche ignoriert das Archiv standardmäßig; per Checkbox kann es einbezogen werden.
- Dashboard zeigt aktive Ideen und einen Archiv-Zähler getrennt.
- Telegram `/ideas` zeigt nur aktive Ideen; `/archive` zeigt archivierte Ideen.
- Telegram-Ideen haben einen direkten Archivieren/Wiederherstellen-Button.

## Deployment

```bash
docker compose build api frontend telegram-bot
docker compose up -d --force-recreate api frontend telegram-bot
docker compose restart frontend
```

Keine Datenbankmigration erforderlich.
