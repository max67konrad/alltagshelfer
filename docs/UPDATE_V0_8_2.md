# Update to v0.8.2

No database migration is required.

```bash
cd /opt/ideas-ai
./scripts/backup.sh
cd /opt
tar -xzf /tmp/ideas-ai-v0.8.2-daily-brief-fix.tar.gz -C /opt
cd /opt/ideas-ai
docker compose build api frontend telegram-bot
docker compose up -d --force-recreate api frontend telegram-bot
```

Then create a fresh Daily Brief in the web UI or run `/brief` in Telegram.
