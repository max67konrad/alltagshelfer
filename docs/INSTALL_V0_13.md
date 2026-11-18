# Alltagshelfer v0.13.0 auf v0.12.0 einspielen

Diese Anleitung beschreibt das **In-Place-Upgrade** des bestehenden Ideas-AI-Servers, nicht die Neuinstallation. Die iCloud-Anbindung, Telegram-Zugangsdaten, Proxmox-Konfiguration und Datenbank werden beibehalten. Befehle ueber SSH **auf dem Docker-Host** ausfuehren, nicht im Proxmox-Host, sofern Docker dort nicht installiert ist.

## 0. Vorbereitung und wichtige Hinweise

- Die Beispiele verwenden `/opt/ideas-ai` und `10.10.10.5:3000`, passend zu unserer bisherigen Installation. Falls dein Pfad oder die IP inzwischen anders ist, **anpassen**. Die Linux-Befehle sind fuer eine Root-Shell gedacht (`sudo -i`), insbesondere die Backups unter `/var/backups`.
- Nimm das Backup **vor** dem Ueberschreiben der Dateien und **vor** der Datenbankmigration.
- `.env` im Projektordner und `telegram-bot/.env` werden vom Paket **nicht** ueberschrieben.
- **Niemals** `docker compose down -v` benutzen. `-v` wuerde Datenvolumes loeschen.
- Wenn in deinem bisherigen Compose ein anderer Projektname oder `docker compose -p ...` verwendet wurde, **denselben Projektnamen beibehalten**. Die neue Compose-Datei verwendet standardmaessig `ideas-ai`, damit die Datenvolumes trotz neuem App-Namen identisch bleiben.
- Auf dem Docker-Host muessen Docker Compose v2 und Internetzugriff auf PyPI/npm/Docker Hub fuer den Image-Build vorhanden sein.

### 1. Alten Zustand pruefen

```bash
cd /opt/ideas-ai
docker compose ls
docker compose ps
docker volume ls | grep postgres_data
```

**Vor dem Weitermachen pruefen:** `db`, `api`, `frontend`, `telegram-bot` sind die laufenden alten Dienste, und das PostgreSQL-Datenvolume gehoert genau zu dieser Installation. Wenn der Compose-Projektname abweicht, trage ihn vor Schritt 4 in `.env` als `COMPOSE_PROJECT_NAME=DEIN_ALTER_NAME` ein. Nicht auf gut Glueck eine neue leere Datenbank starten.

### 2. Vollstaendiges Backup

```bash
cd /opt/ideas-ai
sudo mkdir -p /var/backups/alltagshelfer
sudo chmod 700 /var/backups/alltagshelfer
umask 077
STAMP=$(date +%Y%m%d-%H%M%S)

# PostgreSQL incl. Struktur und Inhalt
docker compose exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "/var/backups/alltagshelfer/db-$STAMP.dump"

# Quellcode, Compose und .env (VORSICHT: enthaelt Secrets!)
tar --exclude='./.git' --exclude='./frontend/node_modules' --exclude='./frontend/dist' -czf "/var/backups/alltagshelfer/source-$STAMP.tar.gz" .

# Dokumente aus dem alten benannten Docker-Volume
docker compose exec -T api sh -lc 'tar -C /data/documents -czf - .' > "/var/backups/alltagshelfer/documents-$STAMP.tar.gz"

ls -lh /var/backups/alltagshelfer/*"$STAMP"*
```

Sind Dateien 0 Byte gross oder meldet `pg_dump` einen Fehler? **Nicht** fortfahren. Backups mit Secrets nicht oeffentlich teilen.

### 3. Paket auf den Host kopieren

Kopiere `alltagshelfer-v0.13.0.tar.gz` z. B. von Windows per PowerShell:

```powershell
scp .\alltagshelfer-v0.13.0.tar.gz root@10.10.10.5:/root/
```

Falls du dich mit einem anderen Benutzer verbindest, Zielpfad entsprechend waehlen. Dann per SSH in der vorhandenen Installation auspacken:

```bash
cd /opt/ideas-ai
tar -xzf /root/alltagshelfer-v0.13.0.tar.gz -C /opt/ideas-ai
```

Die neuen Dateien werden ueberschrieben. Die **bestehende `.env` und `telegram-bot/.env` bleiben erhalten**.

### 4. Konfiguration in `.env` ergaenzen

```bash
cd /opt/ideas-ai
nano .env
```

Setze bzw. ergaenze diese Werte (**keine** zweiten, widerspruechlichen Zeilen anhaengen):

```dotenv
# Standardmaessig AUS, alte Daten bleiben gespeichert
FEATURE_LEGACY_ENABLED=false

# Nur benoetigt, wenn dein altes Compose einen anderen Projektnamen hatte:
# COMPOSE_PROJECT_NAME=ideas-ai

# Optionaler ProxMenux-Monitor (mit Read-only-API-Token)
PROXMENUX_URL=
PROXMENUX_API_TOKEN=
PROXMENUX_VERIFY_SSL=true

# Web Push (Schluessel folgen in Schritt 6)
VAPID_PRIVATE_KEY=
VAPID_PUBLIC_KEY=
VAPID_SUBJECT=mailto:deine-echte-mailadresse@example.com

# Zunaechst leer lassen, bis du die externe HTTPS-Adresse eingerichtet hast
PUBLIC_ORIGIN=
CLOUDFLARE_TUNNEL_TOKEN=
```

Bestehende `POSTGRES_*`, `INTERNAL_API_KEY`, `GROQ_API_KEY`, `CALENDAR_CREDENTIAL_KEY`, `HOMELAB_CREDENTIAL_KEY` und alle anderen alten Secrets **nicht** aendern. Auch `AUTH_COOKIE_NAME=ideas_session` bewusst lassen; die alte Session-Struktur bleibt erhalten.

**Im internen HTTP-Testbetrieb** `AUTH_COOKIE_SECURE=false` lassen. **Sobald HTTPS ueber Cloudflare Tunnel fertig ist, auf `AUTH_COOKIE_SECURE=true` setzen** und `PUBLIC_ORIGIN=https://deine-domain.example` hinterlegen. HTTP-Login ueber IP ist mit Secure-Cookies dann nicht mehr nutzbar.

### 5. Images und additive Datenbankmigration

```bash
cd /opt/ideas-ai

docker compose build api frontend calendar-sync telegram-bot push-worker

docker compose up -d db

# Auf dem bestehenden DB-Volume (siehe Schritt 1)
docker compose run --rm api alembic upgrade head
```

Die neue Migration `3af4ce9012bc` legt ausschliesslich `push_subscriptions` und `push_deliveries` an. **Sie loescht keine Ideen, Projekte, Chancen, Notizen oder Termine.**

### 6. VAPID fuer Push einmalig generieren

```bash
docker compose run --rm api python -m app.generate_vapid
```

Die Ausgabe enthaelt **einen privaten** und **einen oeffentlichen** Schluessel. Trage beide in die vorhandene `.env` ein (`VAPID_PRIVATE_KEY`, `VAPID_PUBLIC_KEY`) und setze `VAPID_SUBJECT=mailto:<deine-echte-adresse>`. Den privaten Schluessel **nicht weitergeben** und dauerhaft sichern. Bei einem neuen Schluesselpaar muessen alle iPhones Push erneut abonnieren.

### 7. Alltagshelfer hochfahren

```bash
cd /opt/ideas-ai
docker compose up -d --build --remove-orphans
docker compose ps
docker compose logs --tail=80 api frontend telegram-bot push-worker calendar-sync

# Optional: read-only Funktionstest; erwartet standardmaessig deaktivierte Legacy-Routen
bash scripts/smoke-test.sh

curl -fsS http://10.10.10.5:3000/api/health
curl -fsS http://10.10.10.5:3000/manifest.webmanifest
```

Erwartet bei `/api/health`: `{"status":"ok","name":"Alltagshelfer","version":"0.13.0"}`. Der Manifest-Name soll `Alltagshelfer` sein. Im Browser `http://10.10.10.5:3000` aufrufen und mit dem bestehenden Benutzer anmelden.

`searxng` wird im normalen Betrieb nicht mehr gestartet; ein ggf. noch vorhandener alter Container kann durch `--remove-orphans` entfernt werden. Dies loescht keine PostgreSQL-Daten.

### 8. ProxMenux anbinden (optional)

1. In **ProxMenux Monitor** (nicht in Proxmox selbst) einen dedizierten **Read-only** REST-API-Token erstellen. Siehe https://proxmenux.com/en/docs/monitor/api/ .
2. Interne URL eintragen, haeufig `http://PROXMOX-IP:8008` – den tatsaechlichen Port in deiner Installation pruefen. **Keine ProxMenux-Oberflaeche ins Internet stellen.**
3. In `.env` setzen: `PROXMENUX_URL=http://...:8008` und `PROXMENUX_API_TOKEN=...`; bei HTTPS ein vertrauenswuerdiges Zertifikat bevorzugen und `PROXMENUX_VERIFY_SSL=true` beibehalten.
4. `docker compose up -d --force-recreate api` ausfuehren und in der App unter **Homelab** Status und Verlauf anschauen.

Die vorhandene Proxmox-Read-only-Verbindung aus v0.12 bleibt separat erhalten und ist unter **Homelab → Einstellungen (Zahnrad)** erreichbar. ProxMenux Telegram-Warnungen bleiben direkt bei ProxMenux konfiguriert.

### 9. Ohne VPN auf dem iPhone: Cloudflare Tunnel (optional, empfohlen)

Voraussetzung: Eine **eigene Domain in Cloudflare** und Zugriff auf Cloudflare Zero Trust. **Das Update kann dein Konto, die Domain oder den Tunnel nicht selbst erstellen.**

1. In Cloudflare Zero Trust/Networking → **Tunnels** einen Tunnel anlegen und den **Docker Token** kopieren.
2. Unter den Routen einen **Published Application** Hostname wie `alltagshelfer.deinedomain.de` auf den Docker-internen Dienst **`http://frontend:80`** leiten. Der `cloudflared`-Container befindet sich im gleichen Docker-Netzwerk wie `frontend`.
3. **Cloudflare Access** mit einer restriktiven Policy und MFA/One-Time-PIN fuer deine eigene Identitaet vor die Anwendung schalten. Der Login der Alltagshelfer-App ist ein zusaetzlicher Schutz, aber **kein Ersatz** fuer den Access-Schutz. Die API, Proxmox und ProxMenux niemals separat oeffentlich bereitstellen.
4. In `/opt/ideas-ai/.env` setzen:

```dotenv
PUBLIC_ORIGIN=https://alltagshelfer.deinedomain.de
AUTH_COOKIE_SECURE=true
CLOUDFLARE_TUNNEL_TOKEN=dein_tunnel_token
```

5. Dienste neu starten und Tunnel aktivieren:

```bash
cd /opt/ideas-ai
docker compose up -d --force-recreate api frontend
docker compose --profile tunnel up -d cloudflared
docker compose --profile tunnel ps
```

Die App unter **`https://alltagshelfer.deinedomain.de`** pruefen (auch per Mobilfunk). Mit `AUTH_COOKIE_SECURE=true` musst du dich ueber HTTPS anmelden; der IP-Zugriff per HTTP kann dann keine gueltige Login-Session mehr setzen.

Referenz: https://developers.cloudflare.com/tunnel/get-started/ 

### 10. Auf dem iPhone 17 Pro installieren und Push einschalten

1. In **Safari** deine neue HTTPS-Domain oeffnen und bei Cloudflare Access sowie Alltagshelfer anmelden.
2. **Teilen → Zum Home-Bildschirm** auswaehlen, als App hinzufuegen.
3. Die neue **Alltagshelfer-App ueber ihr eigenes Icon starten** (nicht nur im Safari-Tab).
4. **Einstellungen → Benachrichtigungen → Mitteilungen aktivieren**; die Systemabfrage bestaetigen.
5. **Test-Push senden**, dann im Bereich **Erinnerungen** eine faellige Test-Erinnerung anlegen.
6. Neben Web Push werden die bisherigen Telegram-Erinnerungen weiter verschickt. Die Zeiten folgen weiterhin `ASSISTANT_TIMEZONE=Europe/Berlin`.

**iPhone-Push funktioniert in installierten Home-Screen-Web-Apps ab iOS 16.4, nicht als beliebige Safari-Registerkarte.** **Echte iOS-Widgets auf Home-/Sperrbildschirm sind mit dieser PWA noch nicht umsetzbar.**

### 11. Fehlerdiagnose

```bash
cd /opt/ideas-ai
docker compose ps
docker compose logs --tail=120 api
docker compose logs --tail=120 push-worker telegram-bot
docker compose exec api alembic current
```

Typische Ursachen:

- **Unbekannte alte Login-Daten / leere DB:** Falsches Compose-Projekt, dadurch anderes Postgres-Volume. Sofort stoppen und alten Projektnamen bzw. Volumename pruefen; **keine** neue Migration ins falsche Volume als Loesung betrachten.
- **`403 Unerlaubter Origin`:** `PUBLIC_ORIGIN` stimmt nicht exakt mit `https://hostname` (ohne Pfad und Slash am Ende) ueberein. Aktuelle HTTPS-Domain eintragen und `api` neu starten.
- **iPhone-Push nicht moeglich:** HTTPS erforderlich; PWA muss als Homescreen-App gestartet sein; VAPID-Schluessel muessen korrekt gesetzt sein; auf iOS Mitteilungen erlauben.
- **ProxMenux offline:** Token, URL, Port oder Docker-Netzwerkrouting pruefen. API ist optional; der Rest der App funktioniert unabhaengig.
- **Bildschirm zeigt noch Ideas AI:** Browserdaten/alten Service Worker pruefen; im Browser hart aktualisieren. Das neue `sw.js` und `manifest.webmanifest` werden nicht dauerhaft gecacht.
- **Frontend-Image kann nicht bauen:** Docker-Host braucht Zugriff auf npm Registry; dort `docker compose build --no-cache frontend` versuchen, sobald Internet funktioniert.

## Rueckweg und Datenschutz

Wenn das Update fehlschlaegt, **nicht** die Datenbankvolumes loeschen. Sichere zuerst aktuelle Logs. Das `source-$STAMP.tar.gz` enthaelt den alten Quellcode mit `.env`, `db-$STAMP.dump` ist dein alter DB-Stand, und `documents-$STAMP.tar.gz` die Dateien. Weil die Migration additive Tabellen anlegt, kann man die alte Anwendung in der Regel ohne DB-Restore aus dem Quellcode-Backup starten. Bei erzwungenem Rueckrollen auf einen alten DB-Stand den Dump nur nach gesonderter Pruefung sicher wiederherstellen; ein Restore ueberschreibt zwischenzeitliche neue Inhalte.

**Hinweis:** Altes Frontend und alle Legacy-Module bleiben als Dateien im Projekt. `FEATURE_LEGACY_ENABLED=false` schaltet ihre API-Routen und Hintergrundjobs ab. `FEATURE_LEGACY_ENABLED=true` stellt die Backend-Routen wieder bereit; die fruehere Navigation muesste fuer die Anzeige der alten Seiten separat wiederhergestellt werden. Es wird nichts aus PostgreSQL geloescht.
