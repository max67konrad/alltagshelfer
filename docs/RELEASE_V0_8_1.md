# v0.8.1 - Project knowledge and connection stability

This patch keeps the v0.8 database schema unchanged and focuses on two regressions found during real use.

## Project documents in project chat

- The project assistant now retrieves relevant text chunks from documents assigned to the current project.
- Explicit requests such as "check the file stored in this project" load document context even when the request contains no words from the file itself.
- Normal project questions only inject matching document chunks to avoid unnecessarily large AI prompts.
- Document-backed answers are instructed to reference chunk IDs such as `[DOC3-A2]`.
- The assistant is explicitly told not to claim that it cannot access a project document when extracted project-document text was provided.
- Document matching now treats German umlaut spellings such as `ü` and `ue` consistently.

## Project page resilience

- A temporary failure while loading research, tasks, milestones, chat, notes, decisions, or documents no longer makes an existing project disappear.
- The project itself loads first; optional areas load independently and show a warning when only one area failed.
- Project and document GET requests retry short network/502/503/504 failures.
- Frontend nginx continues to use Docker DNS dynamically and now refreshes the resolver cache every five seconds.

## Regression fix

Two v0.8 project routes accidentally used `Document` while looking up an `Idea`. This affected idea-to-project and add-idea-to-project operations. Both routes now correctly use the `Idea` model and are covered by a regression test.

## Database

No Alembic migration is required for v0.8.1. The database head stays `e8c42f6d1a90`.
