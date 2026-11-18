# Update to v0.8.3

v0.8.3 adds the first write-capable assistant action layer to the project chat.

## Install

```bash
cd /opt/ideas-ai
./scripts/backup.sh

cd /opt
tar -xzf /tmp/ideas-ai-v0.8.3-assistant-actions.tar.gz -C /opt

cd /opt/ideas-ai
docker compose build api frontend
docker compose run --rm api alembic upgrade head
docker compose up -d --force-recreate api frontend
```

New Alembic head: `f1c8a4d26b90`.

## Test

Open a project and use the project chat:

- `Erstelle eine Aufgabe "Backup pruefen" mit hoher Prioritaet fuer Freitag.`
- `Leg dafuer Freitag einen ganztägigen Kalendereintrag an.`
- `Erinnere mich Freitag um 18 Uhr daran.`
- `Speichere den Gedanken als neue Idee.`
- `Erstelle daraus ein neues Projekt.`

The assistant should confirm the created entity and the project page should refresh automatically.
