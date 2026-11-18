# Alltagshelfer v0.16.0: Desktop + ProxMenux-only

## Inhalt

- Die alte Proxmox-API bleibt als Quellcode im Projekt, wird aber standardmäßig nicht mehr registriert.
- Der bisherige Homelab-Setup-Link leitet ohne Laden der Legacy-Ansicht nach /homelab um.
- Nur ProxMenux liefert den Status für Homelab-Seite und KI-Kontext.
- Keine alten HTTP-Servicechecks oder direkten Proxmox-Requests im normalen Betrieb.
- Alte Design-Dateien bleiben im Repository, werden aber nicht mehr ins aktive Bundle importiert. Ein eigenes, kleines Login-Stylesheet bleibt erhalten.
- Desktop: einklappbare Navigation, Strg+K beziehungsweise Cmd+K mit Navigation und Schnellerfassung.
- Auf der Startseite wird bei ausgeblendeter Homelab-Kachel kein ProxMenux-Status geladen.
- GitHub Actions prüft den Frontend-Build, die UI-Bereinigung und die Backend-Tests.

## Kompatibilität und Sicherheit

Keine Datenbankmigration. Es werden weder Tabellen noch gespeicherte Inhalte gelöscht. Der Docker-Compose-Projektname ideas-ai bleibt erhalten, damit dieselben Volumes verwendet werden.

PROXMENUX_URL und PROXMENUX_API_TOKEN bleiben in der serverseitigen .env; niemals im Frontend oder auf GitHub. Der alte Proxmox-Router kann nur mit FEATURE_DIRECT_PROXMOX_ENABLED=true explizit wieder aktiviert werden.

## Installation nach Merge des Pull Requests

Wichtig: Erst die GitHub-Tests prüfen und den PR in main mergen.

### 1. Backup der laufenden VM

    cd /opt/ideas-ai
    umask 077
    BACKUP_DIR="$HOME/alltagshelfer-before-v016-$(date +%Y%m%d-%H%M%S)"
    mkdir -m 700 "$BACKUP_DIR"

    docker compose exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$BACKUP_DIR/database.dump"
    tar --exclude='./.git' --exclude='./frontend/node_modules' --exclude='./frontend/dist' -czf "$BACKUP_DIR/source.tar.gz" .
    docker compose exec -T api sh -lc 'tar -C /data/documents -czf - .' > "$BACKUP_DIR/documents.tar.gz"

    docker compose exec -T db pg_restore -l < "$BACKUP_DIR/database.dump" > /dev/null
    tar -tzf "$BACKUP_DIR/source.tar.gz" > /dev/null
    tar -tzf "$BACKUP_DIR/documents.tar.gz" > /dev/null

Alle drei Prüfungen müssen fehlerfrei enden.

### 2. Aktualisierten Quellcode abrufen

    cd "$HOME/alltagshelfer-github"
    git pull --ff-only origin main
    node scripts/verify-active-ui.mjs

### 3. Nur den Quellcode, niemals Secrets, übernehmen

    command -v rsync
    rsync -a --exclude='.git/' --exclude='.env' --exclude='.env.*' --exclude='node_modules/' --exclude='dist/' --exclude='backups/' --exclude='*.dump' --exclude='*.sqlite*' "$HOME/alltagshelfer-github/" /opt/ideas-ai/

Rsync gegebenenfalls vorher installieren. Keinesfalls rsync --delete verwenden. Bestehende .env, Dokumente, Datenbank-Volumes und Zugangsdaten bleiben damit erhalten.

### 4. Einstellungen kontrollieren

In /opt/ideas-ai/.env:

    FEATURE_LEGACY_ENABLED=false
    FEATURE_DIRECT_PROXMOX_ENABLED=false

Variablen nur einmal setzen. Vorhandene ProxMenux-/Groq-/iCloud-Werte nicht verändern.

### 5. Bauen und erst danach aktivieren

    cd /opt/ideas-ai
    docker compose config --quiet
    docker compose build api frontend

Nur bei erfolgreichem Build:

    docker compose up -d --no-deps api
    docker compose ps api
    docker compose up -d --no-deps frontend
    docker compose ps
    curl -i http://10.10.10.5:3000/api/health

Ein kurzer HTTP 502 während des API-Starts ist möglich. Sobald die API healthy meldet, erneut prüfen.

### 6. Funktionstests

- Laptop: Navigation einklappen, Strg+K öffnen, mit Pfeiltasten auswählen, Aufgabe/Notiz erfassen.
- iPhone: Header, Schnellerfassung, Kalender, Chat und Navigation.
- Homelab: ProxMenux Status, CPU/RAM, VMs/LXCs, Backup-Info, Ereignisse und Health.
- /homelab/setup: Weiterleitung auf /homelab.
- KI-Chat: Homelab-Frage sowie normale Kalender-/Aufgabenfrage.
- iCloud, Erinnerungen und Telegram weiterhin funktionsfähig.

## Rückfall

Bei Problemen die Quelle aus source.tar.gz wiederherstellen und betroffene Images neu bauen. Die Datenbank nicht ohne eigenen Grund zurückspielen. Keine Volumes löschen, insbesondere kein docker compose down -v.

Das Update auf GitHub wird nicht automatisch auf der VM installiert. Eine erfolgreiche Live-Verifikation steht bis zum manuellen Test aus.
