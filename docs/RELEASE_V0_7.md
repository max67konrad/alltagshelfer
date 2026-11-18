# Release v0.7.0 - Kalender & Tagesplanung

v0.7 erweitert den Personal Assistant um eine eigene Zeit- und Planungsschicht.

## Neu

- eigener Bereich `/calendar`
- Wochenstreifen und Tagesagenda
- manuelle Termine mit Titel, Beschreibung, Ort und optionalem Projektbezug
- Termine bearbeiten und loeschen
- Kalender-Einstellungen fuer Zeitzone, Tagesrahmen und Fokusblock-Laenge
- KI-Tagesplaner, der feste Termine respektiert und offene Aufgaben priorisiert
- persistente Tagesplaene
- Uebernahme vorgeschlagener Fokusbloecke in den Kalender
- Schutz vor doppeltem Uebernehmen eines Tagesplans
- Aufgaben und Erinnerungen direkt in der Tagesansicht
- Dashboard zeigt heutige Termine
- Daily Brief kennt heutige Kalendertermine
- Telegram: `/today`, `/calendar`, `/plan`

## Datenbank

Neue Tabellen:

- `calendar_preferences`
- `calendar_events`
- `day_plans`

Alembic Head:

`d9a73c1f5e20`

## Apple / Google Kalender

Die Datenstruktur besitzt bereits `source` und `external_id`, damit spaeter eine echte Synchronisation mit Apple Calendar oder Google Calendar ergaenzt werden kann. v0.7 arbeitet zunaechst mit dem internen Assistant-Kalender. Eine native Apple-Anbindung ist fuer die spaetere iPhone-App vorgesehen.

## Tagesplaner

Der Tagesplaner verwendet:

- feste Kalendertermine
- offene und ueberfaellige Aufgaben
- Aufgabenstatus und Prioritaet
- Erinnerungen
- den konfigurierten Tagesrahmen
- einen optionalen Wunsch des Benutzers

Die KI darf feste Termine nicht ueberplanen. Das Backend validiert die vorgeschlagenen Bloecke erneut. Falls der KI-Aufruf scheitert oder keine brauchbaren Bloecke liefert, gibt es einen einfachen deterministischen Fallback-Plan.
