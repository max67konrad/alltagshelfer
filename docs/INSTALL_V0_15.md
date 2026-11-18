# Alltagshelfer v0.15.0 einspielen

**Zielsystem:** `max@10.10.10.5`, App `/opt/ideas-ai`, Docker-Compose-Projekt `ideas-ai`, Upload nach `/tmp`. Vorhandene v0.14.1 läuft bis zum Containerneustart weiter.

## 1. Download und SCP (Windows PowerShell)

```powershell
scp "$HOME\Downloads\alltagshelfer-v0.15.0.tar.gz" max@10.10.10.5:/tmp/
ssh max@10.10.10.5
```

## 2. Backup, bevor Dateien überschrieben werden

```bash
cd /opt/ideas-ai
BACKUP_DIR="$HOME/alltagshelfer-before-v015-$(date +%Y%m%d-%H%M%S)"
mkdir -m 700 "$BACKUP_DIR"
umask 077

docker compose exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$BACKUP_DIR/database.dump"
tar --exclude='./.git' --exclude='./frontend/node_modules' --exclude='./frontend/dist' -czf "$BACKUP_DIR/source.tar.gz" .
docker compose exec -T api sh -lc 'tar -C /data/documents -czf - .' > "$BACKUP_DIR/documents.tar.gz"

docker compose exec -T db pg_restore -l < "$BACKUP_DIR/database.dump" > /dev/null \
  && tar -tzf "$BACKUP_DIR/source.tar.gz" > /dev/null \
  && tar -tzf "$BACKUP_DIR/documents.tar.gz" > /dev/null \
  && echo "Backup erfolgreich: $BACKUP_DIR"
```

Das Backup enthält auch die bestehende `.env` mit Secrets; es bleibt privat unter `/home/max`.

## 3. Archiv prüfen und entpacken

```bash
cd /opt/ideas-ai
ls -lh /tmp/alltagshelfer-v0.15.0.tar.gz
tar -tzf /tmp/alltagshelfer-v0.15.0.tar.gz | head -15
# Die Namen beginnen mit ./ oder Unterordnern – keine absoluten Pfade.
tar -xzf /tmp/alltagshelfer-v0.15.0.tar.gz -C /opt/ideas-ai

test -s .env && echo '.env vorhanden'
test -s telegram-bot/.env && echo 'Telegram-.env vorhanden'
docker compose config --quiet && echo 'Compose OK'
```

**Keine Datenbankmigration:** v0.15.0 verändert keine Tabellen. Bestehende Chats, iCloud-Daten, VAPID-Keys und Telegram-Konfiguration bleiben erhalten.

## 4. Images bauen – nur bei Erfolg neu starten

```bash
cd /opt/ideas-ai
docker compose build api frontend
```

Nur wenn **beide Images erfolgreich gebaut** sind:

```bash
docker compose up -d --no-deps api
docker compose ps api
```

Prüfen, dass `api` nach dem Start als `healthy` angezeigt wird. Erst danach:

```bash
docker compose up -d --no-deps frontend
docker compose ps
curl -i http://10.10.10.5:3000/api/health
```

Unmittelbar nach dem Neustart kann kurz `502 Bad Gateway` erscheinen; nach `healthy` erneut testen. Bei dauerhaften Fehlern:

```bash
docker compose logs --tail=100 api frontend
```

## 5. iPhone testen

Über WireGuard (On-Demand für Mobilfunk) `http://10.10.10.5:3000` in Safari/Homescreen-App öffnen, Homelab aufrufen. Ohne API-Token zeigt die neue Seite eine sichere Einrichtungsanleitung; die bisherige Proxmox-API bleibt erreichbar.

## 6. ProxMenux verbinden (optional, separat)

1. ProxMenux Monitor unter `http://DEIN-PROXMOX-HOST:8008` öffnen.
2. Unter **Sicherheit → API-Tokens** einen Token mit **read_only**-Scope erstellen, z. B. `Alltagshelfer`. Keine Full-Admin-Berechtigungen vergeben.
3. Auf dem Alltagshelfer-Server in `/opt/ideas-ai/.env` bestehende, **leere** Einträge aktualisieren (nicht doppelt einfügen):

```dotenv
PROXMENUX_URL=http://DEIN-PROXMOX-HOST:8008
PROXMENUX_API_TOKEN=DEIN_PRIVATER_READ_ONLY_TOKEN
PROXMENUX_VERIFY_SSL=true
```

4. Dateiberechtigungen prüfen (`chmod 600 /opt/ideas-ai/.env` nur wenn der Besitzer sie weiter bearbeiten darf). Token nicht hier in den Chat schicken.
5. Prüfen, ob der Host aus der VM erreichbar ist:

```bash
curl -I --connect-timeout 5 http://DEIN-PROXMOX-HOST:8008/api/health
```

`401` bei diesem Test ist bei aktivierter Authentifizierung möglich und bedeutet zumindest, dass der Dienst antwortet.

6. **Nur** den API-Container mit aktualisierter `.env` neu erstellen:

```bash
cd /opt/ideas-ai
docker compose up -d --no-deps --force-recreate api
docker compose ps api
```

7. Nach `healthy` Homelab-Seite neu öffnen, Status und CPU/RAM, VMs/LXCs, Backups und Meldungen prüfen. Sollten manche Sektionen leer sein, zeigt v0.15 die jeweilige API-Fehlerklasse an.

Optionaler authentifizierter Test **direkt im API-Container**, ohne Token auszugeben:

```bash
docker compose exec api python -c 'import os,httpx; u=os.environ["PROXMENUX_URL"].rstrip("/"); t=os.environ["PROXMENUX_API_TOKEN"]; r=httpx.get(u+"/api/system",headers={"Authorization":"Bearer "+t},timeout=5,follow_redirects=False,verify=os.environ.get("PROXMENUX_VERIFY_SSL","true").lower()!="false"); print("ProxMenux HTTP",r.status_code)'
```

Das Skript gibt nur den HTTP-Status aus, **nie den Token**. `200` ist für die eigentliche Integration erforderlich. Andere Codes bitte ohne Secrets melden.

## 7. Falls ein Rollback nötig ist

*Das Database-Backup bleibt erhalten. v0.15 enthält keine DB-Migration.*

Den Backup-Pfad aus Schritt 2 verwenden (z. B. `/home/max/alltagshelfer-before-v015-...`):

```bash
cd /opt/ideas-ai
BACKUP_DIR="$HOME/alltagshelfer-before-v015-DATUM-UHRZEIT"
tar -xzf "$BACKUP_DIR/source.tar.gz" -C /opt/ideas-ai
docker compose build api frontend
docker compose up -d --no-deps api
# Wenn api healthy:
docker compose up -d --no-deps frontend
```

Die Backups sind sensible Dateien und sollten nicht als öffentlich erreichbare Downloads abgelegt werden.
