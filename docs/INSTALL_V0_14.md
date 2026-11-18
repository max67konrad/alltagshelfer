# Alltagshelfer v0.14.0 – Upgrade von der laufenden v0.13.0

**Ausgangslage:** Linux-Server `max@10.10.10.5`, Docker-Compose-Installation `/opt/ideas-ai`, Projektname `ideas-ai`, Zugriff `http://10.10.10.5:3000` über WireGuard. v0.13.0 ist bereits eingerichtet, VAPID-Werte liegen in `.env`, iCloud, Telegram, Groq und Proxmox sind produktiv.

**Wichtig:** Dieses Update installiert nichts selbst auf deinem Server. Dein funktionierendes v0.13.0 bleibt aktiv, bis du es nach Prüfung selbst einspielst. Das Paket enthält **keine** `.env`-Zugangsdaten, **keine** Datenbank und **keine** alten Daten. Es werden **keine** Datenbankmigrationen benötigt.

## 0. Vorher testen / Voraussetzungen

- Funktionierender v0.13.0-Stack, bestehendes Datenbankbackup und ein aktuelles zweites Backup.
- `FEATURE_LEGACY_ENABLED=false` bleibt bestehen.
- Keine Domain notwendig. WireGuard und HTTP funktionieren weiterhin (Web-Push benötigt später HTTPS).
- **Niemals** `docker compose down -v` oder `docker volume rm` ausführen.

## 1. Update-Datei von Windows hochladen

Lade `alltagshelfer-v0.14.0.tar.gz` nach `Downloads` herunter und führe in PowerShell aus:

```powershell
scp "$HOME\Downloads\alltagshelfer-v0.14.0.tar.gz" max@10.10.10.5:/tmp/
ssh max@10.10.10.5
```

## 2. Auf dem Server: Backup vor dem Update

```bash
cd /opt/ideas-ai
BACKUP_DIR="$HOME/alltagshelfer-before-v014-$(date +%Y%m%d-%H%M%S)"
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

Falls `pg_dump` oder eine andere Prüfung fehlschlägt: **nicht** weitermachen. Backupverzeichnis und `.env` wegen Zugangsdaten privat halten.

## 3. Update auspacken – ohne .env zu überschreiben

```bash
cd /opt/ideas-ai
ls -lh /tmp/alltagshelfer-v0.14.0.tar.gz
tar -tzf /tmp/alltagshelfer-v0.14.0.tar.gz | head -20
# Archiv enthält relative Pfade wie ./frontend/, ./backend/, ./compose.yaml

tar -xzf /tmp/alltagshelfer-v0.14.0.tar.gz -C /opt/ideas-ai

test -s .env && echo ".env vorhanden"
test -s telegram-bot/.env && echo "Telegram-.env vorhanden"
docker compose config --quiet && echo "Compose-Konfiguration OK"
```

**Keine neue `.env` nötig**, wenn die v0.13 bereits funktioniert hat. Groq-, Telegram-, Proxmox-, iCloud- und VAPID-Schlüssel **nicht** erneut erzeugen oder ändern. Der in v0.13 manuell reparierte Nginx-Host-Header ist im v0.14-Code bereits korrigiert (`$http_host` + `X-Forwarded-Host`).

## 4. Nur die geänderten Images bauen

```bash
cd /opt/ideas-ai
docker compose build api frontend
```

Der Build muss vollständig erfolgreich sein. Falls `npm run build` mit TypeScript-Fehlern endet: **nicht** neustarten; die laufenden alten Container bleiben dann bestehen. Die `calendar-sync`-, `telegram-bot`-, `push-worker`- und `db`-Images werden nicht verändert.

## 5. Neue API und Frontend aktivieren

```bash
cd /opt/ideas-ai
docker compose up -d --no-deps api
# API sollte wieder healthy werden, dann Frontend aktualisieren:
docker compose ps api
docker compose up -d --no-deps frontend

docker compose ps
curl -fsS http://10.10.10.5:3000/api/health
```

Erwartet: `{ "status":"ok", "name":"Alltagshelfer", "version":"0.14.0" }` (ohne Rücksicht auf die Reihenfolge der JSON-Felder).

**Keine Alembic-Migration erforderlich.** Der vorhandene DB-Stand `3af4ce9012bc (head)` bleibt unverändert.

## 6. Am PC und iPhone testen

1. Am PC `http://10.10.10.5:3000` hart neu laden (`Strg + F5`).
2. Als vorhandener Benutzer anmelden (Nginx-Fix gegen `403 Unerlaubter Origin` ist integriert).
3. **Heute:** Aktualisieren, nächster Termin, überfällige Aufgaben/Erinnerungen.
4. **+ oben:** Eine Testaufgabe, eine Erinnerung (z. B. in 1 Stunde) und eine Notiz anlegen.
5. **Erinnerungen:** Test-Erinnerung um 15 Minuten verschieben.
6. **Einstellungen:** Die Homelab-Kachel aus-/einschalten. Änderungen gelten nur auf diesem Gerät.
7. **Homelab:** Proxmox anzeigen; ProxMenux erst nach eigener API-Konfiguration.
8. **Telegram:** Eine normale Nachricht und einen `/task`-Befehl testen.
9. **iPhone:** Mobilfunk + WireGuard On-Demand einschalten; Alltagshelfer aus dem bestehenden Homescreen-Icon starten.

Falls iOS noch alte Assets anzeigt: Homescreen-App schließen und erneut öffnen; im Safari-Tab die Seite erneut laden. Erst bei dauerhaft veralteter Anzeige Website-Daten/Service Worker prüfen. **Nicht** zuerst App-Daten oder Cookies löschen.

## 7. ProxMenux später (optional)

Das Dashboard wurde von dir bereits unabhängig installiert. Für die App braucht es **nur** die Leserechte:

1. In ProxMenux Monitor (üblicherweise TCP 8008) einen dedizierten read-only Token erzeugen – nicht das Proxmox-Rootpasswort verwenden.
2. In `/opt/ideas-ai/.env` die **tatsächliche interne** URL und den Token setzen:

```dotenv
PROXMENUX_URL=http://DEINE-PROXMOX-IP:8008
PROXMENUX_API_TOKEN=DEIN_READ_ONLY_TOKEN
PROXMENUX_VERIFY_SSL=true
```

3. Nur API neu erstellen: `docker compose up -d --no-deps --force-recreate api`.
4. Homelab aufrufen. Die Integration ruft nur GET-Endpunkte auf; ProxMenux überwacht weiterhin selbst und sendet wie bisher Telegram-Warnungen. Der Token bleibt serverseitig.

API-Dokumentation: https://proxmenux.com/en/docs/monitor/api/

## 8. Fehlerdiagnose / Rückweg

```bash
cd /opt/ideas-ai
docker compose ps
docker compose logs --tail=100 api frontend
docker compose exec -T api alembic current
```

Falls ein Fehler nach dem Update auftritt, zuerst Logs sichern und prüfen. Um zur **v0.13.0-Software** zurückzukehren, kannst du das vorhin erstellte Quellcode-Backup wieder einspielen:

```bash
cd /opt/ideas-ai
# Hier DEINEN konkreten Backup-Pfad einsetzen:
BACKUP_DIR="$HOME/alltagshelfer-before-v014-YYYYMMDD-HHMMSS"
tar -xzf "$BACKUP_DIR/source.tar.gz" -C /opt/ideas-ai
docker compose build api frontend
docker compose up -d --no-deps api frontend
```

Die Migrationen bleiben unverändert, daher ist für diesen reinen Software-Rollback **kein Datenbank-Restore vorgesehen**. Ein Datenbank-Restore würde zwischenzeitlich angelegte Aufgaben/Erinnerungen verlieren; nie leichtfertig durchführen.

## Grenzen von v0.14

- Die bestehenden Homescreen-Icons funktionieren über WireGuard und HTTP. Ein iOS-Service-Worker/Web-Push benötigt HTTPS (ein VPN-Tunnel macht die HTTP-Origin nicht sicher).
- Native iOS-Widgets auf dem Homescreen oder Sperrbildschirm benötigen weiterhin eine native iOS-WidgetKit-App. Die in v0.14 einstellbaren **Kacheln innerhalb Alltagshelfer** sind nicht das Gleiche.
- Der ProxMenux-Status kann erst nach Eintragung deiner realen Monitor-URL und eines Tokens geladen werden. Es ist keine automatische Remote-Verbindung zu deinem Server enthalten.
