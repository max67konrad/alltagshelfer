# Update auf v0.6.0

1. Backup erstellen:

```bash
cd /opt/ideas-ai
./scripts/backup.sh
```

2. Archiv ueber `/opt` entpacken.

3. Images bauen:

```bash
docker compose build api frontend telegram-bot
```

4. Migration ausfuehren:

```bash
docker compose run --rm api alembic upgrade head
```

5. Services neu erstellen:

```bash
docker compose up -d --force-recreate api frontend telegram-bot
```

6. Frontend neu starten und Smoke-Test ausfuehren:

```bash
docker compose restart frontend
./scripts/smoke-test.sh
```

## Erster Test

- `/news` im Web oeffnen
- Interessen und News-Themen speichern
- `Aktuelles aktualisieren` starten
- Quellenlinks pruefen
- `Daily Brief` erstellen
- optional Telegram Daily Brief einschalten
- in Telegram `/news` und `/brief` testen
