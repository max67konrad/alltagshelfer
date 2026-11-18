# Alltagshelfer v0.15.0 – ProxMenux Monitor

**Vollständiges Update-Paket auf Basis der installierten v0.14.1.** Es ersetzt Quellcodedateien, aber enthält **keine** `.env`, keine produktiven Zugangsdaten und keine Datenbankdaten. Docker-Compose-Projektname **`ideas-ai`** und Volumes bleiben erhalten.

## Neu in v0.15

- ProxMenux Monitor als eigene, vollständig **read-only** Homelab-Übersicht: Host / Uptime, CPU und RAM, Gesundheitsstatus, aktive Warnungen, VMs/LXCs, Backups, Benachrichtigungshistorie.
- Suche und Filter für VMs/LXCs; responsive Darstellung für iPhone-Homescreen und Desktop.
- Proxmox-API weiterhin separat: Bei fehlenden ProxMenux-Gästedaten wird auf den bestehenden Proxmox-Snapshot zurückgegriffen.
- Fehler pro API-Bereich statt globalem Ausfall. Rückmeldungen für ungültige Tokens, TLS-/Netzwerkprobleme und ältere API-Versionen.
- Konfigurationsabhängiger Cache (60 Sekunden), fünf Daten-Endpunkte parallel, manuelle Aktualisierung mit fünf Sekunden Mindestabstand. **Kein neuer Poller** und keine weiteren dauerhaften Container.
- Server-seitiger Zugriff mit Bearer-Token; nur feste GET-Endpunkte; Secret bleibt im Backend. API-Antworten für die App sind auf ausgewählte Felder reduziert.
- Ohne konfiguriertes ProxMenux entstehen keine Abfragen zu ProxMenux selbst. Alte Ideen-/Business-/News-/Projektfunktionen bleiben mit `FEATURE_LEGACY_ENABLED=false` inaktiv und unberührt.

## Nicht geändert

- Vorhandene Groq-Chats, iCloud-Kalender, Telegram-Bot, Aufgaben, Erinnerungen, Web-Push-Vorbereitung, Datenbankmigrationen und WireGuard-Zugriff bleiben erhalten.
- Es gibt **keine neue Datenbankmigration**, keine Proxmox-Steuerbefehle und keine Server-Update-Automatik.
- ProxMenux ist *pro Host*: Seine Backups und VM-Liste beziehen sich auf den lokalen ProxMenux-Node, nicht automatisch auf den gesamten Cluster.
- iOS-Web-Push braucht weiterhin HTTPS; native Widgets erfordern später eine iOS-Erweiterung.

## Installation und Tests

- **Installationsanleitung:** `docs/INSTALL_V0_15.md`
- **Release-Notes:** `docs/RELEASE_V0_15.md`
- 13 fokussierte ProxMenux-Backend-Tests bestanden (mit Mock-Daten und isolierter Auth-Importhilfe aufgrund fehlender optionaler Laufzeitpakete im Testcontainer).
- Backend-Syntax und geänderte TypeScript-/TSX-Syntax geprüft, isolierte Strukturtypprüfung erfolgreich. **Vollständiger Docker-Vite-Build muss auf dem Nutzer-Server vor dem Update erfolgreich durchlaufen**, da diese Erstellungsumgebung keine npm-Registry erreicht.

## Konfiguration (später beim Verbinden)

```dotenv
PROXMENUX_URL=http://DEIN-PROXMOX-HOST:8008
PROXMENUX_API_TOKEN=DEIN_READ_ONLY_TOKEN
PROXMENUX_VERIFY_SSL=true
```

Nur serverseitig unter `/opt/ideas-ai/.env` eintragen. ProxMenux-Tokens niemals im Chat teilen. Empfehlenswert: Token-Scope `read_only` in ProxMenux unter Sicherheit → API-Tokens. ProxMenux muss von der Alltagshelfer-VM aus erreichbar sein. `http` ist für ein abgeschottetes Homelab vertretbar, `https` mit verifiziertem Zertifikat ist vorzuziehen.
