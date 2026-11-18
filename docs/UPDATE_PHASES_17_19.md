# Update package: phases 17-19

This source package builds on the completed phase 16 state.

## Phase 17

- New ideas are saved immediately to the inbox.
- Web creation no longer starts an automatic AI analysis.
- Telegram creation no longer starts an automatic AI analysis.
- Telegram has `/analyze` for an explicit basic analysis.
- Inbox filtered views automatically move on when an idea leaves the current filter.

## Phase 18

- `/search` is now functional.
- Keyword search checks idea text, AI fields, categories and tags.
- AI search can find ideas by meaning instead of exact wording.
- Every idea has an on-demand similar-ideas search.

The AI search currently uses the configured Groq model as a semantic ranker. It does
not require an embedding database yet. A dedicated vector memory can replace this
implementation later without changing the user-facing search flow.

## Phase 19

Every idea now has explicit AI modes:

- Weiterdenken
- Schwachstellen
- MVP
- Technik
- Aufwand
- Business
- Umsetzungsplan

AI modes only run on explicit user action. Their results are stored in PostgreSQL in
the new `idea_ai_outputs` table and remain visible after a reload.

## Database migration

New Alembic head:

`8f3c1e7a9b20_add_idea_ai_outputs`

Run `alembic upgrade head` before using the AI-mode history.
