# Update auf v0.7.0

1. Backup erstellen:

```bash
cd /opt/ideas-ai
./scripts/backup.sh
```

2. Update-Archiv nach `/opt` entpacken.

3. Images bauen:

```bash
cd /opt/ideas-ai
docker compose build api frontend telegram-bot
```

4. Migration anwenden:

```bash
docker compose run --rm api alembic upgrade head
```

5. Services neu erstellen:

```bash
docker compose up -d --force-recreate api frontend telegram-bot
docker compose restart frontend
```

6. Smoke-Test:

```bash
./scripts/smoke-test.sh
```

7. Browser hart neu laden und `/calendar` testen.
