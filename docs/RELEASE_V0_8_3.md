# v0.8.3 - Assistant Actions

Der Projekt-Assistent kann explizit beauftragte, additive Aenderungen jetzt selbst ausfuehren.

Unterstuetzt werden:

- Aufgabe im aktuellen Projekt anlegen
- Meilenstein im aktuellen Projekt anlegen
- Projektnotiz anlegen
- Entscheidung dokumentieren
- Kalendereintrag fuer das aktuelle Projekt anlegen
- Erinnerung fuer das aktuelle Projekt anlegen
- neue globale Idee in der Inbox anlegen
- neues globales Projekt anlegen

Beispiele:

- `Trag das als Aufgabe ein.`
- `Erinnere mich Freitag um 18 Uhr daran.`
- `Leg dafuer am 21. August einen Kalendereintrag an.`
- `Speichere den Gedanken als neue Idee.`
- `Erstelle daraus ein neues Projekt.`

Die Aktionsplanung verwendet Projektkontext und die letzte Chat-Historie. Dadurch kann ein kurzer Folgeauftrag wie `trage es ein` den unmittelbar zuvor beschriebenen Vorschlag uebernehmen.

## Sicherheit

v0.8.3 erlaubt ueber die KI bewusst nur additive Aktionen. Loeschen, Archivieren oder andere destruktive Aenderungen werden noch nicht ueber den Chat ausgefuehrt.

Jede Aktion wird in `assistant_action_logs` protokolliert. Gleiche Requests mit identischem Aktionsplan werden idempotent behandelt und nicht doppelt angelegt.

Alembic-Head: `f1c8a4d26b90`.
