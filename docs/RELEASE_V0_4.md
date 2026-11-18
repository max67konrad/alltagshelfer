# Ideas AI v0.4.0 - Daily Assistant

v0.4 erweitert den bisherigen Ideen- und Projektassistenten um einen echten
Arbeits- und Alltagsbereich.

## Neu

- zentrale Aufgabenansicht unter `/tasks`
- Listenansicht und Kanban-Board
- Filter fuer heute, ueberfaellig, 7 Tage, in Arbeit und erledigt
- Aufgabendetails mit Beschreibung, Prioritaet und Faelligkeit
- allgemeine Notizen unter `/notes`
- Notizen koennen optional einem Projekt zugeordnet werden
- Entscheidungen koennen direkt in Projekten dokumentiert werden
- Erinnerungen unter `/reminders`
- einmalige, taegliche, woechentliche und monatliche Erinnerungen
- Reminder koennen mit Aufgaben, Projekten oder Ideen verknuepft werden
- Telegram stellt faellige Reminder automatisch zu
- Telegram-Kommandos `/tasks`, `/reminders` und `/remind`
- Dashboard 2.0 mit Heute, Ueberfaellig, Fokus-Aufgaben und Erinnerungen
- Memory Beta unter `/memory`
- Memory durchsucht Ideen, Projekte, Aufgaben, Notizen und Entscheidungen
- KI kann Fragen anhand des gespeicherten App-Kontexts beantworten
- Projekt-Assistent kennt jetzt Projektnotizen und Entscheidungen
- zusaetzliche Projekt-KI-Aktionen fuer Aufgaben, Meilensteine und kurze Fokuszeit

## Datenbank

Neue Tabellen:

- `notes`
- `project_decisions`
- `reminders`

Neuer Alembic-Head:

`f5a1d7c3b920`

## Reminder-Verhalten

Der Telegram-Bot prueft einmal pro Minute auf faellige Erinnerungen.
Einmalige Erinnerungen werden nach erfolgreicher Zustellung als erledigt
markiert. Wiederkehrende Erinnerungen werden auf den naechsten Termin
verschoben.

Die verwendete Zeitzone fuer Web-/Task-Tagesgrenzen ist
`ASSISTANT_TIMEZONE` aus der Root-`.env`. Telegram verwendet weiterhin
`DAILY_RECAP_TZ`.

## Memory Beta

Das Memory ist in v0.4 bewusst eine erste gemeinsame Schicht. Es nutzt noch
keine Vektor-Datenbank. Relevanter App-Kontext wird aus bestehenden Datensaetzen
ermittelt und kann anschliessend von der KI gemeinsam ausgewertet werden.
Semantische Embeddings und ein staerkeres Langzeitgedaechtnis folgen spaeter.
