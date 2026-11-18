# Update auf v0.4.0

1. Backup erstellen:

```bash
cd /opt/ideas-ai
./scripts/backup.sh
```

2. Paket ueber `/opt` entpacken.

3. Images bauen:

```bash
cd /opt/ideas-ai
docker compose build api frontend telegram-bot
```

4. Migration ausfuehren:

```bash
docker compose run --rm api alembic upgrade head
```

5. Container neu erstellen:

```bash
docker compose up -d --force-recreate api frontend telegram-bot
```

6. Frontend neu verbinden:

```bash
docker compose restart frontend
```

7. Smoke-Test:

```bash
./scripts/smoke-test.sh
```

8. Browser mit `Ctrl+F5` aktualisieren.
