# Ideas AI v0.3

v0.3 macht aus der bisherigen Projekt-Grundlage einen echten Arbeitsbereich fuer die Umsetzung.

## Neu

- Projektfortschritt anhand erledigter Aufgaben
- beim Umwandeln einer analysierten Idee werden vorhandene naechste Schritte direkt als erste Aufgaben uebernommen
- Aufgaben mit `offen`, `in Arbeit` und `erledigt`
- Prioritaeten `niedrig`, `normal` und `hoch`
- optionale Faelligkeit fuer Aufgaben
- Aufgaben koennen einem Meilenstein zugeordnet werden
- Meilensteine mit Zieltermin und Erledigt-Status
- persistenter Projekt-Chat
- Projekt-KI kennt Projektziel, Beschreibung, Aufgaben, Meilensteine, verknuepfte Ideen und letzte Recherche
- Schnellaktionen im Projekt-Chat fuer naechste Schritte, Blocker und Status-Zusammenfassung
- Projektfortschritt im Dashboard und in der Projektliste
- Telegram `/project <ID>` fuer Projektstatus und offene Aufgaben
- Telegram `/task <PROJECT_ID> <Text>` zum schnellen Anlegen einer Aufgabe
- Recherchebereiche sind standardmaessig kompakt eingeklappt
- einzelne alte Recherchelaeufe sind ebenfalls einklappbar

## Datenbank

Neue Tabellen:

- `project_tasks`
- `project_milestones`
- `project_messages`

Alembic Head:

`e4b8c2d97f31`

## Update von v0.2.1

1. Backup erstellen.
2. Dateien von v0.3 einspielen.
3. API, Frontend und Telegram-Bot neu bauen.
4. `alembic upgrade head` ausfuehren.
5. Services neu erstellen.
6. Smoke-Test starten.

Bestehende Ideen, Projekte, Rechercheergebnisse und Chats bleiben erhalten.
