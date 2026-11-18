#!/usr/bin/env bash
# Read-only smoke tests for Alltagshelfer v0.14; no legacy endpoints requested.
set -euo pipefail
cd "${PROJECT_DIR:-/opt/ideas-ai}"

echo '=== Alltagshelfer v0.14: Compose ==='
docker compose ps

echo '=== Datenbankmigration ==='
docker compose exec -T api alembic current --check-heads

echo '=== Extern erreichbarer Frontend-Proxy ==='
FRONTEND_URL="${FRONTEND_URL:-http://10.10.10.5:3000}"
curl -fsS "${FRONTEND_URL}/api/health"
echo
curl -fsS "${FRONTEND_URL}/manifest.webmanifest" | grep -q 'Alltagshelfer'

echo '=== Interne API und deaktivierte alte Routen ==='
docker compose exec -T telegram-bot python - <<'PY'
import os
import httpx
key = os.environ.get('INTERNAL_API_KEY')
if not key:
    raise RuntimeError('INTERNAL_API_KEY ist im telegram-bot nicht gesetzt')
headers = {'X-Internal-API-Key': key}
with httpx.Client(base_url='http://api:8000',headers=headers,timeout=20) as client:
    for path in ['/health','/tasks?scope=personal','/notes?scope=personal','/reminders']:
        response=client.get(path)
        print(path,response.status_code)
        response.raise_for_status()
    if os.environ.get('FEATURE_LEGACY_ENABLED','false').lower() not in {'1','true','yes'}:
        for path in ['/ideas','/business/opportunities','/projects']:
            response=client.get(path)
            print('Legacy',path,response.status_code)
            if response.status_code != 404:
                raise RuntimeError(f'{path}: erwartet 404 bei deaktiviertem Legacy')
PY

echo 'Smoke-Test bestanden.'
