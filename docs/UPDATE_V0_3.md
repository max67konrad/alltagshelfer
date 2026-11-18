# Update auf v0.3

## 1. Backup

```bash
cd /opt/ideas-ai
./scripts/backup.sh
```

## 2. Paket einspielen

Das v0.3 Archiv wird nach `/opt` entpackt, sodass `/opt/ideas-ai` aktualisiert wird.

## 3. Images bauen

```bash
cd /opt/ideas-ai
docker compose build api frontend telegram-bot
```

## 4. Migration

```bash
docker compose run --rm api alembic upgrade head
```

Erwarteter Head:

`e4b8c2d97f31`

## 5. Services aktualisieren

```bash
docker compose up -d --force-recreate api frontend telegram-bot
docker compose restart frontend
```

## 6. Test

```bash
./scripts/smoke-test.sh
```

Danach im Browser `Ctrl+F5` und ein Projekt oeffnen.
