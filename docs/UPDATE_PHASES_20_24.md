# Update: Phasen 20 bis 24

Dieses Paket baut auf dem Stand nach Phase 19 auf und schliesst den geplanten v0.2-Funktionsumfang ab.

## Phase 20 - Web-Recherche

- interne SearXNG-Instanz als Docker-Service
- kurze Recherche fuer Ideen und Projekte
- Deep Research mit mehreren Suchanfragen
- KI-Zusammenfassung mit nummerierten Quellen
- Rechercheergebnisse werden dauerhaft in PostgreSQL gespeichert
- Quellen bleiben anklickbar und nachvollziehbar

Die Recherche wird nur auf Wunsch gestartet. Es gibt keine automatische grosse Recherche im Hintergrund.

## Phase 21 - Projekte

- echte Projektliste unter `/projects`
- Projekt-Detailseiten unter `/projects/:id`
- Projekt manuell erstellen
- Idee direkt in ein Projekt umwandeln
- Status: Planung, Aktiv, Pausiert, Erledigt, Archiviert
- Beschreibung und Ziel bearbeiten
- mehrere Ideen mit einem Projekt verknuepfen
- Recherche direkt auf Projekte anwenden

Eine Idee, die als Ausgangspunkt in ein Projekt umgewandelt wird, wechselt bei Bedarf von Inbox/Entwicklung zu `implementing`.

## Phase 22 - Telegram 2.0

- Inline-Buttons fuer Ideen
- Favoriten direkt in Telegram umschalten
- Status direkt in Telegram aendern
- KI-Modi ueber Buttons starten
- kurze und tiefe Recherche ueber Buttons starten
- Idee in Projekt umwandeln
- `/projects`
- Sprachnachrichten werden transkribiert und als neue Idee gespeichert

Die Transkription laeuft ueber das Backend. Der Telegram-Container benoetigt keinen eigenen Groq-Key.

## Phase 23 - Proaktiver Assistent

- manueller Tagesrueckblick auf dem Dashboard
- `/recap` in Telegram
- optionaler automatischer Telegram-Abendrueckblick

Telegram-Konfiguration:

```env
DAILY_RECAP_ENABLED=true
DAILY_RECAP_TIME=20:30
DAILY_RECAP_TZ=Europe/Berlin
```

Der automatische Rueckblick ist standardmaessig deaktiviert und muss bewusst eingeschaltet werden.

## Phase 24 - Stabilisierung

- neuer Smoke-Test `scripts/smoke-test.sh`
- Alembic-Head-Pruefung
- Service-Auth-Pruefung
- SearXNG-Erreichbarkeit
- v0.2 Release-Dokumentation

## Neue Umgebungsvariablen

Root `.env`:

```env
AUDIO_MODEL=whisper-large-v3-turbo
ASSISTANT_TIMEZONE=Europe/Berlin
```

Telegram `.env` optional:

```env
DAILY_RECAP_ENABLED=false
DAILY_RECAP_TIME=20:30
DAILY_RECAP_TZ=Europe/Berlin
```

## Datenbankmigration

Neuer Alembic-Head:

```text
c7a91f42d6e0
```

Die Migration legt an:

- `projects`
- `project_ideas`
- `research_runs`
- `research_sources`
