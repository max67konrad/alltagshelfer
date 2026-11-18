# Ideas AI - Betrieb

## Version

v0.1

## Server

Hostname:
personal-assistant

IP:
10.10.10.5

## Anwendung

URL:
http://ideas.home.arpa

## Architektur

- React Webinterface
- Nginx Frontend
- FastAPI Backend
- PostgreSQL
- Telegram Bot
- Groq API

## Docker

Status:

docker compose ps

Start:

docker compose up -d

Stop:

docker compose down

Logs:

docker compose logs --tail=100

API Logs:

docker compose logs api --tail=100

Telegram Logs:

docker compose logs telegram-bot --tail=100

## Backup

Manuelles Backup:

./scripts/backup.sh

Backup-Pfad:

/var/backups/ideas-ai

Automatisches Backup:

täglich um 03:15 Uhr

Prüfen:

crontab -l

## Netzwerk

DNS:
AdGuard Home

Domain:
ideas.home.arpa

Reverse Proxy:
Nginx Proxy Manager

NPM Ziel:
10.10.10.5:3000

## Sicherheit

PostgreSQL besitzt keinen extern veröffentlichten Port.

FastAPI besitzt keinen extern veröffentlichten Port.

Telegram Bot besitzt keinen eingehenden Port.

Zugriff auf die Weboberfläche erfolgt nur aus den internen Netzen bzw. über WireGuard.


## Authentication

Webinterface:
Login mit lokalem Benutzerkonto.

Login:
http://ideas.home.arpa

Passwörter werden mit Argon2 gehasht gespeichert.

Browser-Sessions werden serverseitig in PostgreSQL gespeichert.
Im Browser wird ein HttpOnly Session-Cookie verwendet.

Telegram:
Telegram verwendet keinen Web-Login.
Der Bot authentifiziert sich intern über einen separaten API-Key.

## Benutzer

Vorhandene Benutzer anzeigen:

docker compose exec db sh -lc \
'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT id, username, is_active FROM users;"'

Neuen Benutzer manuell erstellen:

docker compose run --rm --no-deps api \
python -m app.create_user USERNAME

## v0.2 - Recherche

SearXNG läuft ausschließlich intern im Docker-Netz und besitzt keinen Host-Port.

Status prüfen:

```bash
docker compose ps searxng
```

Logs:

```bash
docker compose logs searxng --tail=100
```

Direkter Test aus dem API-Container:

```bash
docker compose exec api python -c 'import httpx; r=httpx.get("http://searxng:8080/", timeout=10); print(r.status_code)'
```

## v0.2 - Tagesrückblick

Manuell im Telegram-Bot:

```text
/recap
```

Automatischen Abendrückblick in `telegram-bot/.env` aktivieren:

```env
DAILY_RECAP_ENABLED=true
DAILY_RECAP_TIME=20:30
DAILY_RECAP_TZ=Europe/Berlin
```

Danach:

```bash
docker compose up -d --force-recreate telegram-bot
```

## v0.2 - Smoke Test

Nach Updates:

```bash
./scripts/smoke-test.sh
```

Der Test prüft Docker-Status, Alembic-Head, API-Zugriff, interne Service-Authentifizierung und SearXNG.

## v0.3 Projekt-Workbench

Projektfortschritt wird aus den Projektaufgaben berechnet. Aufgaben, Meilensteine und Projekt-Chat werden in PostgreSQL gespeichert.

Neue Tabellen:

- `project_tasks`
- `project_milestones`
- `project_messages`

Aktuellen Alembic-Stand pruefen:

```bash
docker compose exec api alembic current --check-heads
```

Telegram-Schnellzugriff:

```text
/projects
/project <ID>
/task <PROJEKT-ID> <Aufgabe>
```

## v0.6 Aktuelles / Daily Brief

Der Bereich `/news` nutzt das interne SearXNG und den konfigurierten Groq-API-Zugang. SearXNG bleibt ohne oeffentlichen Host-Port.

Der automatische Telegram Daily Brief wird in der Weboberflaeche unter `Aktuelles -> Aktuelles personalisieren` aktiviert. Uhrzeit und Umfang werden in PostgreSQL gespeichert; es ist keine zusaetzliche `.env`-Variable erforderlich.

Telegram prueft einmal pro Minute, ob ein Brief faellig ist. Nach erfolgreicher Zustellung wird der Versand in `news_preferences.last_telegram_brief_at` markiert, damit pro lokalem Tag nur ein automatischer Brief gesendet wird.

## Kalender / v0.7

Der interne Assistant-Kalender ist unter `/calendar` erreichbar.

Wichtige API-Endpunkte:

- `GET /calendar/preferences`
- `GET /calendar/events`
- `POST /calendar/events`
- `GET /calendar/day/YYYY-MM-DD`
- `POST /calendar/plan`
- `POST /calendar/plans/{id}/apply`

Der KI-Tagesplaner schreibt einen Vorschlag zuerst nur in `day_plans`. Erst mit "Fokusbloecke in Kalender uebernehmen" werden daraus `calendar_events` mit `source=planner`.

Apple- und Google-Kalender sind in v0.7 noch nicht synchronisiert. `source` und `external_id` sind fuer spaetere Connectoren vorbereitet.

## Calendar Sync (v0.9)

Der Service `calendar-sync` prueft verbundene externe Kalender standardmaessig einmal pro Minute darauf, ob das konfigurierte Sync-Intervall erreicht ist.

Status:

```bash
docker compose ps calendar-sync
docker compose logs calendar-sync --tail=100
```

Die iCloud-Verbindung wird im Web unter `Kalender -> Kalender-Hub` eingerichtet.
Es wird ein Apple App-spezifisches Passwort verwendet, nicht das normale Apple-Account-Passwort.

Die Zugangsdaten liegen verschluesselt in PostgreSQL. Optional kann ein eigener Schluessel ueber `CALENDAR_CREDENTIAL_KEY` gesetzt werden. Wenn die Variable leer ist, wird der vorhandene `INTERNAL_API_KEY` als Schluesselbasis verwendet.
