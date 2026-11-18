# Alltagshelfer v0.14.1 – Update von v0.14.0

**Dein Server:** `max@10.10.10.5`; Installationsordner `/opt/ideas-ai`, Compose-Projektname weiterhin `ideas-ai`, Upload nach `/tmp/`. v0.14.0 läuft bereits. **Keine Domain nötig**, der WireGuard-Zugriff bleibt.

Dieses Update verwendet die vorhandenen iCloud-, Groq-, Telegram-, Proxmox- und VAPID-Werte; `.env` nicht überschreiben. Alte Ideen-/Business-Daten bleiben erhalten. Die einzige Datenbankänderung ergänzt Tabellen/Felder für die Chat-Verläufe.

## 1. Datei hochladen (Windows PowerShell)

```powershell
scp "$HOME\Downloads\alltagshelfer-v0.14.1.tar.gz" max@10.10.10.5:/tmp/
ssh max@10.10.10.5
```

## 2. Sicherung und Prüfung

```bash
cd /opt/ideas-ai
BACKUP_DIR="$HOME/alltagshelfer-before-v0141-$(date +%Y%m%d-%H%M%S)"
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

Bei Fehlern **nicht fortfahren**. Der Backupordner enthält die private `.env` und darf nicht veröffentlicht werden.

## 3. Entpacken, dann Images bauen

```bash
cd /opt/ideas-ai
ls -lh /tmp/alltagshelfer-v0.14.1.tar.gz
tar -tzf /tmp/alltagshelfer-v0.14.1.tar.gz | head -20
tar -xzf /tmp/alltagshelfer-v0.14.1.tar.gz -C /opt/ideas-ai

test -s .env && echo 'Hauptkonfiguration vorhanden'
test -s telegram-bot/.env && echo 'Telegram-Konfiguration vorhanden'
docker compose config --quiet && echo 'Compose-Konfiguration OK'

docker compose build api frontend
```

Der Frontend-Build ist ein **Stop-Gate**: Wenn `npm run build` oder TypeScript scheitert, **keine Migration und keinen Neustart durchführen**. Die bisherigen Container laufen zunächst weiter. Melde den Buildfehler, um einen Hotfix zu erstellen.

## 4. Chat-Datenbankmigration – jetzt verpflichtend

```bash
cd /opt/ideas-ai
docker compose run --rm api alembic upgrade head
docker compose run --rm api alembic current
```

Erwartete letzte Zeile: `0b7f4d613a52 (head)`. Frühere Chat-Nachrichten werden ohne Datenverlust in einem Archiv-Chat namens **Bisheriger Verlauf** gruppiert. Kein anderes Anwendungsmodul braucht Schemaänderungen.

## 5. Neue Version starten

```bash
cd /opt/ideas-ai
docker compose up -d --no-deps api
docker compose ps api
# Erst wenn die API healthy ist, das Frontend aktualisieren:
docker compose up -d --no-deps frontend
docker compose ps
curl -fsS http://10.10.10.5:3000/api/health
```

Die Health-Antwort enthält `"version":"0.14.1"`. Bei einem unmittelbar nach Start auftretenden 502 erst erneut prüfen, ob die API bereits `healthy` ist.

## 6. Funktionstest auf deinem iPhone 17 Pro

1. Web-App neu öffnen, falls nötig Seite aktualisieren. Die obere Leiste mit **+** und Einstellungen muss immer erreichbar sein.
2. Chat öffnen: Er füllt den verfügbaren Bereich aus, hat eine Eingabe unten und den Button **Verlauf**.
3. Einen Chat mit einer Nachricht starten, dann **Neuer Chat** wählen und einen weiteren Chat beginnen. Den ersten über Verlauf öffnen. Bisherige Nachrichten sollten im Chat „Bisheriger Verlauf“ stehen.
4. Mehrmals auf `+1 Std.` und `+15 Min.` bei einer Test-Erinnerung tippen: der Termin muss jeweils weitergeschoben werden, nicht zurückspringen.
5. Kalender öffnen → **Details anzeigen** → letzte erfolgreiche iCloud-Synchronisierung und aktive Einzelkalender prüfen. **Jetzt synchronisieren** nur bei Bedarf verwenden. Bei Fehlermeldungen keine Apple-Passwörter hier teilen.
6. Heute zeigt keinen vergangenen Termin mehr als **Nächster Termin**, außer er läuft tatsächlich noch (dann: **Läuft gerade**).
7. Bestehende Funktionen (Login, Groq, Aufgaben, Telegram, Homelab) weiter testen.

**Microsoft 365:** Der im iPhone-Kalender angezeigte Outlook-Work-Kalender ist nicht automatisch in der iCloud-Anbindung enthalten. Für direkten Zugriff müsste ein Microsoft-Graph-Login mit den vom Tenant erlaubten Berechtigungen umgesetzt werden; keine Microsoft-365-Credentials in die iCloud-Felder eintragen.

## 7. Bei Problemen zurück auf v0.14.0 (ohne Datenbank zu löschen)

Der Schema-Patch ist additiv; der alte API-Code ignoriert neue Tabellen/Spalten. Wenn die neue App nicht zuverlässig startet, die gesicherten Quelldateien zurückkopieren und die alten zwei Images neu bauen:

```bash
cd /opt/ideas-ai
# Backup-Verzeichnis anhand der Ausgabe aus Schritt 2 einsetzen:
# tar -xzf /home/max/alltagshelfer-before-v0141-.../source.tar.gz -C /opt/ideas-ai
# docker compose build api frontend
# docker compose up -d --no-deps api frontend
```

Das Backup aus Schritt 2 nicht überschreiben. Kein `docker compose down -v`, kein Löschen der Datenbankvolumes. Eine Datenbankwiederherstellung ist für den normalen Code-Rollback **nicht** nötig. Bei Datenbankproblemen vorher Diagnose durchführen.
