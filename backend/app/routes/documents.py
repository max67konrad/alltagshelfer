from __future__ import annotations

import hashlib
import os
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import Document, DocumentChunk, Project
from app.schemas import (
    DocumentAskRequest,
    DocumentAskResponse,
    DocumentAskSource,
    DocumentDetailRead,
    DocumentRead,
    DocumentSummaryRead,
    DocumentUpdate,
)
from app.services.ai import AIServiceError, plain_completion
from app.services.documents import (
    clean_title,
    extract_text,
    lexical_score,
    max_document_bytes,
    normalize_text,
    split_chunks,
    storage_dir,
    validate_extension,
)


router = APIRouter(
    prefix="/documents",
    tags=["documents"],
    dependencies=[Depends(require_auth)],
)

DbSession = Annotated[Session, Depends(get_db)]


def _validate_project(db: Session, project_id: int | None) -> Project | None:
    if project_id is None:
        return None
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _read(db: Session, document: Document) -> DocumentRead:
    project = db.get(Project, document.project_id) if document.project_id else None
    return DocumentRead(
        id=document.id,
        title=document.title,
        original_filename=document.original_filename,
        mime_type=document.mime_type,
        size_bytes=document.size_bytes,
        sha256=document.sha256,
        status=document.status,
        summary=document.summary,
        project_id=document.project_id,
        project_title=project.title if project else None,
        chunk_count=len(document.chunks),
        created_at=document.created_at,
        updated_at=document.updated_at,
    )


def _detail(db: Session, document: Document) -> DocumentDetailRead:
    base = _read(db, document)
    return DocumentDetailRead(
        **base.model_dump(),
        preview=document.extracted_text[:16000],
    )


def _stored_path(document: Document) -> Path:
    root = storage_dir().resolve()
    path = (root / document.stored_filename).resolve()
    if root not in path.parents:
        raise HTTPException(status_code=500, detail="Invalid document path")
    return path


@router.get("", response_model=list[DocumentRead])
def list_documents(
    db: DbSession,
    query: str | None = Query(default=None, max_length=300),
    project_id: int | None = None,
):
    statement = select(Document).order_by(Document.updated_at.desc())
    if project_id is not None:
        statement = statement.where(Document.project_id == project_id)
    documents = db.scalars(statement).all()

    if query and query.strip():
        needle = query.strip()
        scored: list[tuple[int, Document]] = []
        for document in documents:
            metadata = "\n".join(
                value for value in [
                    document.title,
                    document.original_filename,
                    document.summary,
                ]
                if value
            )
            score = lexical_score(needle, metadata)
            for chunk in document.chunks:
                score = max(score, lexical_score(needle, chunk.content))
                if score >= 100:
                    break
            if score:
                scored.append((score, document))
        scored.sort(key=lambda item: (item[0], item[1].updated_at), reverse=True)
        documents = [item[1] for item in scored]

    return [_read(db, document) for document in documents]


@router.post("/upload", response_model=DocumentDetailRead, status_code=status.HTTP_201_CREATED)
async def upload_document(
    db: DbSession,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    project_id: int | None = Form(default=None),
):
    if not file.filename:
        raise HTTPException(status_code=422, detail="Filename missing")

    try:
        extension = validate_extension(file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc

    project = _validate_project(db, project_id)
    root = storage_dir()
    token = uuid.uuid4().hex
    temp_path = root / f".{token}.upload"
    stored_filename = f"{token}{extension}"
    final_path = root / stored_filename
    limit = max_document_bytes()
    size = 0
    digest = hashlib.sha256()
    persisted = False

    try:
        with temp_path.open("wb") as handle:
            while True:
                block = await file.read(1024 * 1024)
                if not block:
                    break
                size += len(block)
                if size > limit:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Dokument ist groesser als {limit // (1024 * 1024)} MB.",
                    )
                digest.update(block)
                handle.write(block)

        if size == 0:
            raise HTTPException(status_code=422, detail="Empty document")

        checksum = digest.hexdigest()
        duplicate = db.scalar(select(Document).where(Document.sha256 == checksum))
        if duplicate is not None:
            raise HTTPException(
                status_code=409,
                detail=f"Dieses Dokument ist bereits als '{duplicate.title}' gespeichert.",
            )

        try:
            text = normalize_text(extract_text(temp_path, extension))
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Text konnte nicht aus dem Dokument gelesen werden: {exc}",
            ) from exc

        if not text:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Im Dokument wurde kein maschinenlesbarer Text gefunden. "
                    "OCR fuer gescannte PDFs und Bilder kommt in einer spaeteren Ausbaustufe."
                ),
            )

        chunks = split_chunks(text)
        if not chunks:
            raise HTTPException(status_code=422, detail="Document contains no indexable text")

        os.replace(temp_path, final_path)
        document = Document(
            title=(title or "").strip()[:300] or clean_title(file.filename),
            original_filename=file.filename[:500],
            stored_filename=stored_filename,
            mime_type=(file.content_type or None),
            size_bytes=size,
            sha256=checksum,
            status="ready",
            extracted_text=text,
            project_id=project.id if project else None,
        )
        db.add(document)
        db.flush()
        for index, content in enumerate(chunks):
            db.add(DocumentChunk(
                document_id=document.id,
                chunk_index=index,
                content=content,
            ))
        db.commit()
        persisted = True
        db.refresh(document)
        return _detail(db, document)
    except Exception:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        if final_path.exists() and not persisted:
            final_path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()


@router.get("/{document_id}", response_model=DocumentDetailRead)
def get_document(document_id: int, db: DbSession):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return _detail(db, document)


@router.patch("/{document_id}", response_model=DocumentDetailRead)
def update_document(document_id: int, payload: DocumentUpdate, db: DbSession):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    data = payload.model_dump(exclude_unset=True)
    if "project_id" in data:
        project = _validate_project(db, data["project_id"])
        document.project_id = project.id if project else None
    if "title" in data and data["title"] is not None:
        clean = data["title"].strip()
        if not clean:
            raise HTTPException(status_code=422, detail="Title must not be empty")
        document.title = clean

    db.commit()
    db.refresh(document)
    return _detail(db, document)



@router.get("/{document_id}/download")
def download_document(document_id: int, db: DbSession):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    path = _stored_path(document)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored file not found")
    return FileResponse(
        path=str(path),
        media_type=document.mime_type or "application/octet-stream",
        filename=document.original_filename,
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: int, db: DbSession):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    path = _stored_path(document)
    db.delete(document)
    db.commit()
    path.unlink(missing_ok=True)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{document_id}/summarize", response_model=DocumentSummaryRead)
def summarize_document(document_id: int, db: DbSession):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    text = document.extracted_text[:28000]
    try:
        summary = plain_completion(
            """
Du fasst ein Dokument fuer eine persoenliche Wissensbasis zusammen.
Antworte auf Deutsch. Nutze ausschliesslich den gelieferten Dokumenttext.
Struktur:
- Kurzfassung in 3-6 Saetzen
- wichtigste Fakten als Stichpunkte
- relevante Termine, Fristen, Zahlen oder Entscheidungen, falls vorhanden
- offene Fragen oder Risiken, falls vorhanden
Keine Fakten erfinden.
""",
            f"DOKUMENT: {document.title}\n\n{text}",
            max_completion_tokens=1800,
            temperature=0.1,
        )
    except AIServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    document.summary = summary.strip()
    db.commit()
    db.refresh(document)
    return DocumentSummaryRead(id=document.id, summary=document.summary or "")


@router.post("/{document_id}/ask", response_model=DocumentAskResponse)
def ask_document(document_id: int, payload: DocumentAskRequest, db: DbSession):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    ranked = [
        (lexical_score(payload.query, chunk.content), chunk)
        for chunk in document.chunks
    ]
    ranked.sort(key=lambda item: (item[0], -item[1].chunk_index), reverse=True)
    selected = [item[1] for item in ranked if item[0] > 0][:8]
    if not selected:
        selected = list(document.chunks[:6])

    sources = [
        DocumentAskSource(
            chunk_index=chunk.chunk_index,
            excerpt=chunk.content[:900],
        )
        for chunk in selected
    ]
    source_text = "\n\n".join(
        f"[{index}] Abschnitt {chunk.chunk_index + 1}\n{chunk.content}"
        for index, chunk in enumerate(selected, start=1)
    )

    try:
        answer = plain_completion(
            """
Du beantwortest Fragen zu genau einem Dokument.
Regeln:
- Antworte auf Deutsch.
- Verwende nur die gelieferten Dokumentabschnitte.
- Wenn die Antwort nicht enthalten ist, sage das klar.
- Verweise bei Fakten mit [1], [2] usw. auf die Abschnitte.
- Keine erfundenen Informationen.
""",
            f"DOKUMENT: {document.title}\nFRAGE: {payload.query}\n\nABSCHNITTE:\n{source_text}",
            max_completion_tokens=1400,
            temperature=0.1,
        )
    except AIServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return DocumentAskResponse(answer=answer, sources=sources)
