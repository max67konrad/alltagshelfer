# Alltagshelfer v0.16.1 – ruhigeres Design und einheitliches Branding

## Änderungen

- Ruhigeres Dark-Mode-Design statt auffälliger Neon-Glows, einheitliches Logo auf Login, Sidebar, Mobil-Header und PWA.
- Unveränderte Breite und Anordnung auf Ultrawide, unveränderte Navigation und Funktionen.
- Neue App-Icons werden beim Frontend-Build automatisch erzeugt; erforderlich ist der normale Docker-Frontend-Build.
- Versionstexte auf v0.16.1 synchronisiert, einschließlich der API und Service-Worker-Cache-Kennung.
- Keine Migrationen oder Änderungen an Datenbank, Groq, iCloud, Telegram oder ProxMenux.

## Update nach Merge

SSH auf VM personal-assistant:

    cd ~/alltagshelfer-github
    git pull --ff-only origin main

    sudo rsync -a \
      --exclude='.git/' --exclude='.env' --exclude='.env.*' \
      --exclude='node_modules/' --exclude='dist/' --exclude='.venv/' \
      --exclude='backups/' --exclude='*.dump' --exclude='*.sqlite*' \
      ~/alltagshelfer-github/ /opt/ideas-ai/

    cd /opt/ideas-ai
    docker compose config --quiet
    docker compose build api frontend
    docker compose up -d --no-deps api frontend
    docker compose ps api frontend
    curl -fsS http://10.10.10.5:3000/api/health

Erwartete API-Ausgabe: {"status":"ok","name":"Alltagshelfer","version":"0.16.1"}.

Keine Docker-Volumes löschen, kein Compose-Projekt umbenennen und niemals .env in das Repository übertragen. rsync ohne --delete erhält private Dateien.

## Sichtprüfung

- Am Desktop links unten v0.16.1, gleiches Ultrawide-Layout, weniger Glows und Farbverläufe.
- Strg+K / Schnellerfassung, Kalender, Aufgaben und Erinnerungen testen.
- Homelab weiterhin nur ProxMenux.
- Anmeldemaske zeigt neues Logo; Anmelden funktioniert.
- iPhone-PWA und App-Icon testen. Bei bereits installierter PWA muss das Home-Screen-Icon eventuell neu hinzugefügt werden; iOS speichert es teilweise separat.
- Gegebenenfalls privaten Browser-Tab zur Cachekontrolle verwenden.

Im Fehlerfall: docker compose logs --tail=80 api frontend. Es gibt keine Datenbankmigration.
