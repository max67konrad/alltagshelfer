from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session



ALLOWED_EXTENSIONS = {
    ".pdf",
    ".txt",
    ".md",
    ".markdown",
    ".docx",
    ".csv",
    ".json",
    ".log",
}

TEXT_EXTENSIONS = {
    ".txt",
    ".md",
    ".markdown",
    ".csv",
    ".json",
    ".log",
}


def storage_dir() -> Path:
    path = Path(os.getenv("DOCUMENT_STORAGE_DIR", "/data/documents"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def max_document_bytes() -> int:
    raw = os.getenv("DOCUMENT_MAX_MB", "25")
    try:
        mb = max(1, min(int(raw), 100))
    except ValueError:
        mb = 25
    return mb * 1024 * 1024


def safe_extension(filename: str) -> str:
    return Path(filename).suffix.lower()


def validate_extension(filename: str) -> str:
    extension = safe_extension(filename)
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(
            "Unterstuetzte Dateitypen: PDF, DOCX, TXT, Markdown, CSV, JSON und LOG."
        )
    return extension


def clean_title(filename: str) -> str:
    stem = Path(filename).stem.strip()
    stem = re.sub(r"[_-]+", " ", stem)
    stem = re.sub(r"\s+", " ", stem)
    return stem[:300] or "Dokument"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def extract_text(path: Path, extension: str) -> str:
    if extension in TEXT_EXTENSIONS:
        data = path.read_bytes()
        for encoding in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
            try:
                return data.decode(encoding)
            except UnicodeDecodeError:
                continue
        return data.decode("utf-8", errors="replace")

    if extension == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        pages: list[str] = []
        for index, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                pages.append(f"[Seite {index}]\n{text.strip()}")
        return "\n\n".join(pages)

    if extension == ".docx":
        from docx import Document as DocxDocument

        document = DocxDocument(str(path))
        paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
        for table in document.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                if any(cells):
                    paragraphs.append(" | ".join(cells))
        return "\n\n".join(paragraphs)

    raise ValueError("Dieser Dateityp kann nicht gelesen werden.")


def normalize_text(value: str) -> str:
    value = value.replace("\x00", "")
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def split_chunks(text: str, target_chars: int = 1800, overlap_chars: int = 250) -> list[str]:
    text = normalize_text(text)
    if not text:
        return []

    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    chunks: list[str] = []
    current = ""

    for paragraph in paragraphs:
        if len(paragraph) > target_chars * 2:
            if current:
                chunks.append(current.strip())
                current = ""
            start = 0
            while start < len(paragraph):
                end = min(len(paragraph), start + target_chars)
                piece = paragraph[start:end].strip()
                if piece:
                    chunks.append(piece)
                if end >= len(paragraph):
                    break
                start = max(start + 1, end - overlap_chars)
            continue

        candidate = paragraph if not current else f"{current}\n\n{paragraph}"
        if len(candidate) <= target_chars:
            current = candidate
            continue

        if current:
            chunks.append(current.strip())
            tail = current[-overlap_chars:].strip()
            current = f"{tail}\n\n{paragraph}" if tail else paragraph
        else:
            current = paragraph

    if current.strip():
        chunks.append(current.strip())

    return chunks


def _fold_search_text(value: str) -> str:
    return (
        value.lower()
        .replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
    )


def lexical_score(query: str, text: str) -> int:
    folded_query = _fold_search_text(query)
    query_tokens = [
        token
        for token in re.findall(r"[a-z0-9_-]+", folded_query)
        if len(token) >= 2
    ]
    if not query_tokens:
        return 0
    folded_text = _fold_search_text(text)
    exact = folded_query.strip() in folded_text
    score = 40 if exact else 0
    for token in dict.fromkeys(query_tokens):
        if token in folded_text:
            score += 8
    return min(score, 100)


DOCUMENT_QUERY_TERMS = {
    "datei",
    "dateien",
    "dokument",
    "dokumente",
    "pdf",
    "docx",
    "unterlage",
    "unterlagen",
    "anhang",
    "anhaenge",
    "hochgeladen",
    "gespeichert",
    "wissensbasis",
    "projekt-dokument",
    "projektdokument",
    "datenblatt",
    "handbuch",
    "anleitung",
    "rechnung",
    "vertrag",
    "bericht",
    "manual",
    "spezifikation",
    "spezifikationen",
}

DOCUMENT_QUERY_STOPWORDS = {
    "aber", "alle", "als", "also", "am", "an", "auch", "auf", "aus",
    "bei", "bin", "bis", "da", "das", "dass", "dein", "deine", "dem",
    "den", "der", "des", "die", "dies", "diese", "dir", "du", "ein",
    "eine", "einem", "einen", "einer", "es", "fur", "fuer", "hat", "habe",
    "haben", "hier", "ich", "im", "in", "ist", "kann", "mal", "mein",
    "meine", "mit", "noch", "oder", "projekt", "schau", "schauen", "sich",
    "sie", "sind", "so", "uber", "ueber", "und", "uns", "von", "war",
    "was", "wenn", "wie", "wir", "zu", "zum", "zur",
    *DOCUMENT_QUERY_TERMS,
}


@dataclass(slots=True, frozen=True)
class ProjectDocumentHit:
    document_id: int
    document_title: str
    chunk_index: int
    content: str
    score: int

    @property
    def citation(self) -> str:
        return f"DOC{self.document_id}-A{self.chunk_index + 1}"


def _query_tokens(query: str) -> list[str]:
    normalized = _fold_search_text(query)
    tokens = re.findall(r"[a-z0-9_-]+", normalized)
    return [
        token
        for token in tokens
        if len(token) >= 3 and token not in DOCUMENT_QUERY_STOPWORDS
    ]


def has_document_intent(query: str) -> bool:
    normalized = _fold_search_text(query)
    if any(term in normalized for term in DOCUMENT_QUERY_TERMS):
        return True
    return bool(re.search(r"\b(?:lies|lese|pruef|pruf|analysier|check)\w*\b", normalized))


def project_document_hits(
    db: Session,
    project_id: int,
    query: str,
    *,
    max_chunks: int = 8,
    max_chars: int = 16000,
) -> list[ProjectDocumentHit]:
    """Return project document chunks relevant to a chat question.

    A generic explicit request such as "pruefe die Datei im Projekt" should still
    receive document context even when the request has no words from the file.
    Normal project-chat questions only receive document chunks when their content
    actually matches the question.
    """
    from app.models import Document

    documents = db.scalars(
        select(Document)
        .where(
            Document.project_id == project_id,
            Document.status == "ready",
        )
        .order_by(Document.updated_at.desc(), Document.id.desc())
    ).all()

    if not documents:
        return []

    explicit_document_request = has_document_intent(query)
    meaningful_tokens = _query_tokens(query)
    ranked: list[ProjectDocumentHit] = []

    if meaningful_tokens:
        focused_query = " ".join(dict.fromkeys(meaningful_tokens))
        for document in documents:
            metadata = "\n".join(
                value
                for value in (
                    document.title,
                    document.original_filename,
                    document.summary,
                )
                if value
            )
            metadata_score = lexical_score(focused_query, metadata)
            for chunk in document.chunks:
                chunk_score = lexical_score(
                    focused_query,
                    f"{document.title}\n{document.summary or ''}\n{chunk.content}",
                )
                score = max(chunk_score, metadata_score)
                minimum_score = 8 if len(meaningful_tokens) == 1 else 16
                if score < minimum_score:
                    continue
                ranked.append(ProjectDocumentHit(
                    document_id=document.id,
                    document_title=document.title,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    score=score,
                ))

    ranked.sort(
        key=lambda hit: (hit.score, -hit.document_id, -hit.chunk_index),
        reverse=True,
    )

    if not ranked and explicit_document_request:
        # The user explicitly asked about the project's file(s), but used no terms
        # occurring inside them. In this case provide deterministic chunks instead
        # of making the LLM claim that it cannot access the stored documents.
        if len(documents) == 1:
            document = documents[0]
            ranked = [
                ProjectDocumentHit(
                    document_id=document.id,
                    document_title=document.title,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    score=1,
                )
                for chunk in document.chunks
            ]
        else:
            for document in documents:
                for chunk in document.chunks[:2]:
                    ranked.append(ProjectDocumentHit(
                        document_id=document.id,
                        document_title=document.title,
                        chunk_index=chunk.chunk_index,
                        content=chunk.content,
                        score=1,
                    ))

    selected: list[ProjectDocumentHit] = []
    seen: set[tuple[int, int]] = set()
    used_chars = 0

    for hit in ranked:
        key = (hit.document_id, hit.chunk_index)
        if key in seen:
            continue
        content = hit.content.strip()
        if not content:
            continue
        if selected and used_chars + len(content) > max_chars:
            continue
        selected.append(hit)
        seen.add(key)
        used_chars += len(content)
        if len(selected) >= max_chunks or used_chars >= max_chars:
            break

    return selected


def format_project_document_context(hits: list[ProjectDocumentHit]) -> str:
    if not hits:
        return ""

    parts = [
        "RELEVANTE PROJEKT-DOKUMENTE",
        (
            "Die folgenden Abschnitte stammen aus Dateien, die in diesem Projekt "
            "gespeichert sind. Du hast direkten Zugriff auf diesen extrahierten "
            "Text. Nutze ihn als Projektquelle und erfinde keine Dateiinhalte."
        ),
    ]
    for hit in hits:
        parts.extend([
            "",
            f"[{hit.citation}] Dokument: {hit.document_title} | Abschnitt {hit.chunk_index + 1}",
            hit.content,
        ])
    return "\n".join(parts)
