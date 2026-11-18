# v0.8.0 - Knowledge Base

v0.8 adds a persistent document and knowledge-base module on top of the v0.7.1 structured Memory fix.

## Documents

Supported initial formats:

- PDF with extractable text
- DOCX
- TXT
- Markdown
- CSV
- JSON
- LOG

Uploaded originals are stored in a dedicated Docker volume. Extracted text and searchable chunks are stored in PostgreSQL.

## Knowledge features

- Upload and index documents.
- Optional project assignment.
- Rename and reassign documents.
- Search document content.
- AI summary on demand.
- Ask questions about one document using retrieved document chunks.
- Download the original file.
- Delete original and indexed data together.
- Documents participate in global Memory search and Memory questions.

## Security and limits

- The upload endpoint only accepts an allowlist of file extensions.
- Default maximum file size is 25 MB and can be changed with DOCUMENT_MAX_MB.
- Stored filenames are random UUIDs and are never taken directly from the uploaded filename.
- Downloads require normal Assistant authentication.
- Scanned/image-only PDFs are rejected for now because OCR is not part of v0.8.

## Backup

The standard backup script now also creates a documents archive from `/data/documents`.
