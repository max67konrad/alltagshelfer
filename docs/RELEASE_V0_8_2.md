# v0.8.2 - Daily Brief and News Quality

This patch makes the Daily Brief deterministic, compact and source-safe.

## Changes

- Daily Brief no longer asks the LLM to turn the whole personal state into an unstructured text block.
- Exact calendar/tasks/reminders/projects are rendered into short sections.
- Inbox is shown as a count instead of dumping every idea title.
- Only one strong business opportunity is shown.
- News are capped by brief length and require relevance/importance >= 6.
- Generic news index/section pages are excluded from the brief.
- News title matching normalizes German umlauts before generic-page detection.
- No Alembic migration. Database head remains `e8c42f6d1a90`.
