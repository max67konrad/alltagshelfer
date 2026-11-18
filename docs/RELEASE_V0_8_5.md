# v0.8.5 Reliable Assistant Actions

This patch makes assistant actions reliable without depending exclusively on structured LLM output.

## Project chat

Common explicit German commands are parsed deterministically first. Supported examples include:

- `Erstelle eine Aufgabe Backup pruefen fuer morgen.`
- `Erinnere mich morgen um 18 Uhr daran, am Projekt weiterzumachen.`
- `Leg naechsten Samstag von 14 bis 16 Uhr einen Testtermin an.`
- `Trag es ein.` after a prior explicit proposal.

If deterministic parsing cannot safely identify an action, the existing structured AI planner is still used as a fallback.

## Telegram

- `/project ID` now activates the project context.
- Normal text after `/project ID` is sent to the project chat.
- `/do <instruction>` executes natural additive actions.
- `/remind` keeps the legacy time syntax but falls back to natural-language actions when the first argument is not a fixed time.

## Safety

The action layer remains additive. Destructive actions such as deleting or archiving are still not executed automatically by AI.

## Database

No migration is required. Alembic head remains `f1c8a4d26b90`.
