# Update to v0.8.0

v0.8 includes the v0.7.1 structured Memory fixes and adds a database migration plus persistent document storage.

1. Run the existing backup script.
2. Replace application files.
3. Rebuild API and frontend.
4. Run `alembic upgrade head`.
5. Recreate API and frontend.
6. Run the smoke test.

New Alembic head: `e8c42f6d1a90`.

The first API rebuild downloads `pypdf` and `python-docx` from PyPI.

Recommended tests:

- Upload a small TXT or Markdown file first.
- Search for a phrase that only appears inside the document.
- Ask a question about the document.
- Generate a summary.
- Ask the same subject from global Memory and verify the document appears as a source.
- Download the original file.
- Link the document to a project.
