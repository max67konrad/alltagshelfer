# Alltagshelfer v0.15.0 – ProxMenux als Homelab-Zentrale

## Highlights

1. **Neues Homelab-Dashboard:** ProxMenux-Systemzustand, CPU und RAM mit Balken, Uptime und Hostinformationen, Health-Kategorien und aktive Meldungen.
2. **VMs & LXCs:** Suche nach Name/VMID, Filter laufend/gestoppt, Read-only-Status; vorhandene Proxmox-API bleibt als Fallback verfügbar.
3. **Backups:** Übersicht der von der lokalen ProxMenux-Instanz gemeldeten Sicherungen mit Speicher, Größe und Datum; **keine** Garantie für Backup-Vollständigkeit.
4. **Benachrichtigungen:** Letzte ProxMenux-Ereignisse in der App. Telegram bleibt alleiniger Benachrichtigungskanal, solange kein HTTPS-Web-Push eingerichtet ist; die Anzeige verursacht keine doppelten Telegram-Nachrichten.
5. **Resilienz:** API-Bereiche unabhängig, Caching, keine zusätzlichen Worker, keine unkontrollierten Retries, Klartext-Token wird nicht an Browser ausgegeben.

## Dokumentierte ProxMenux-Endpunkte (nur GET)

`/api/system`, `/api/health/status`, `/api/health/active-errors`, `/api/info`, `/api/vms`, `/api/backups`, `/api/health/details`, `/api/notifications/history?limit=12`.

Serverseitige Alltagshelfer-API: `GET /api/proxmenux/summary`, `GET /api/proxmenux/details` (mit optionalem `?refresh=true`), alter `/history`-Endpunkt bleibt aus Kompatibilitätsgründen bestehen. Alle Endpunkte erfordern die bestehende Alltagshelfer-Anmeldung.

## Grenzen

- Die API-Antworten können sich zwischen ProxMenux-Versionen unterscheiden. Normalisierung unterstützt übliche Listen- und Wrapper-Formate, die genaue Darstellung muss nach Token-Einrichtung gegen die tatsächlich installierte ProxMenux-Version getestet werden.
- Die ProxMenux-Seite darf keine VMs starten/stoppen, Snapshots anlegen, Updates starten oder Host-Kommandos ausführen. Für spätere Steuerfunktionen ist ein neues Berechtigungskonzept und eine getrennte Bestätigung nötig.
- Es wird nichts über lokale Groq-/Ollama-Modelle berechnet. Kein Datenbankschema wurde geändert.
- `FEATURE_LEGACY_ENABLED=false` bleibt Standard. Die alte Codebasis wird nicht gelöscht.

## Teststatus

13 gezielte Mock-Backend-Tests bestanden, Syntax und isolierte Frontend-Strukturtypen geprüft. Kompletten Docker-Frontend-Build unter normalem npm-Registry-Zugang vor `docker compose up` auf dem Server durchführen.
