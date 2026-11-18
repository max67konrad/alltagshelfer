# Update auf v0.9.0

1. Backup erstellen.
2. Paket ueber `/opt/ideas-ai` entpacken.
3. Images bauen: `docker compose build api frontend calendar-sync telegram-bot`.
4. Migration: `docker compose run --rm api alembic upgrade head`.
5. Starten: `docker compose up -d --force-recreate api frontend calendar-sync telegram-bot`.
6. `./scripts/smoke-test.sh` ausfuehren.
7. Im Web unter Kalender -> Kalender-Hub iCloud verbinden.

Neuer Alembic-Head: `0b9e72d4a1f3`.
