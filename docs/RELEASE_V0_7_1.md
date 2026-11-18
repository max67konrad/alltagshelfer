# v0.7.1 - Structured Memory Fix

This release fixes temporal questions in Memory.

## Key changes

- Calendar, task and reminder questions no longer depend on keyword similarity.
- German relative dates such as heute, morgen, uebermorgen, weekdays and week ranges are parsed deterministically.
- Time ranges such as `13 bis 14 Uhr`, `zwischen 13 und 14 Uhr` and dayparts such as `Abend` are supported.
- Exact calendar overlaps are queried directly from PostgreSQL.
- Due tasks, pending reminders and saved day plans can be included in structured answers.
- `Wann ist mein naechster Termin?` uses the calendar directly.
- Availability queries such as `Wann habe ich diese Woche 2 Stunden frei?` calculate free slots from calendar events.
- Memory search now includes reminders and day plans.
- Temporal questions return deterministic answers and do not allow the LLM to invent schedule data.

## Regression case

With an event from 13:00 to 14:00, the question:

`Was mach ich heute ab 13 Uhr bis 14 Uhr?`

must return that calendar event as the first source.
