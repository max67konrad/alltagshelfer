# Update to v0.8.1

v0.8.1 is a code-only patch. No database migration is required.

```bash
cd /opt/ideas-ai
./scripts/backup.sh
```

Copy/extract the v0.8.1 source over `/opt/ideas-ai`, then rebuild:

```bash
cd /opt/ideas-ai
docker compose build api frontend
docker compose up -d --force-recreate api frontend
```

Do not restart the frontend after recreating the API during the DNS regression test. Wait until the API is healthy, then reload `/projects` in the browser. The frontend should resolve the new API container address automatically.

Verify nginx syntax:

```bash
docker compose exec frontend nginx -t
```

Verify the unchanged Alembic head:

```bash
docker compose exec api alembic current --check-heads
```

Then run:

```bash
./scripts/smoke-test.sh
```

Project-document test:

1. Assign a readable document to a project.
2. Ask the project chat: `Überprüfe die Datei, die im Projekt gespeichert ist.`
3. The answer must use the extracted file content and should reference a document chunk such as `[DOC1-A1]`.
