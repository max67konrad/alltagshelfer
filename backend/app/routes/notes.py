from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import Note, Project, ProjectDecision
from app.schemas import (
    NoteCreate,
    NoteRead,
    NoteUpdate,
    ProjectDecisionCreate,
    ProjectDecisionRead,
)


router = APIRouter(
    tags=["notes"],
    dependencies=[Depends(require_auth)],
)

DbSession = Annotated[Session, Depends(get_db)]


def _validate_project(
    db: Session,
    project_id: int | None,
) -> None:
    if project_id is None:
        return
    if db.get(Project, project_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )


@router.get("/notes", response_model=list[NoteRead])
def list_notes(
    db: DbSession,
    project_id: int | None = None,
    scope: Literal["all", "personal"] = "all",
):
    statement = select(Note).order_by(
        Note.is_pinned.desc(),
        Note.updated_at.desc(),
        Note.id.desc(),
    )
    if scope == "personal":
        from app.services.daily import INBOX_PROJECT_TITLE
        statement = statement.outerjoin(Project).where(or_(
            Note.project_id.is_(None), Project.title == INBOX_PROJECT_TITLE
        ))
    if project_id is not None:
        statement = statement.where(Note.project_id == project_id)
    return db.scalars(statement).all()


@router.post(
    "/notes",
    response_model=NoteRead,
    status_code=status.HTTP_201_CREATED,
)
def create_note(
    payload: NoteCreate,
    db: DbSession,
):
    _validate_project(db, payload.project_id)
    note = Note(
        project_id=payload.project_id,
        title=payload.title.strip(),
        content=payload.content.strip(),
        is_pinned=payload.is_pinned,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@router.get("/notes/{note_id}", response_model=NoteRead)
def get_note(note_id: int, db: DbSession):
    note = db.get(Note, note_id)
    if note is None:
        raise HTTPException(
            status_code=404,
            detail="Note not found",
        )
    return note


@router.patch("/notes/{note_id}", response_model=NoteRead)
def update_note(
    note_id: int,
    payload: NoteUpdate,
    db: DbSession,
):
    note = db.get(Note, note_id)
    if note is None:
        raise HTTPException(
            status_code=404,
            detail="Note not found",
        )

    data = payload.model_dump(exclude_unset=True)
    if "project_id" in data:
        _validate_project(db, data["project_id"])

    if "title" in data:
        title = data["title"]
        if title is None or not title.strip():
            raise HTTPException(
                status_code=422,
                detail="Note title cannot be empty",
            )
        data["title"] = title.strip()

    if "content" in data and data["content"] is not None:
        data["content"] = data["content"].strip()

    for field, value in data.items():
        setattr(note, field, value)

    db.commit()
    db.refresh(note)
    return note


@router.delete(
    "/notes/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_note(note_id: int, db: DbSession):
    note = db.get(Note, note_id)
    if note is None:
        raise HTTPException(
            status_code=404,
            detail="Note not found",
        )
    db.delete(note)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/projects/{project_id}/decisions",
    response_model=list[ProjectDecisionRead],
)
def list_project_decisions(
    project_id: int,
    db: DbSession,
):
    _validate_project(db, project_id)
    return db.scalars(
        select(ProjectDecision)
        .where(ProjectDecision.project_id == project_id)
        .order_by(
            ProjectDecision.created_at.desc(),
            ProjectDecision.id.desc(),
        )
    ).all()


@router.post(
    "/projects/{project_id}/decisions",
    response_model=ProjectDecisionRead,
    status_code=status.HTTP_201_CREATED,
)
def create_project_decision(
    project_id: int,
    payload: ProjectDecisionCreate,
    db: DbSession,
):
    _validate_project(db, project_id)
    decision = ProjectDecision(
        project_id=project_id,
        title=payload.title.strip(),
        decision=payload.decision.strip(),
        reason=(
            payload.reason.strip()
            if payload.reason
            and payload.reason.strip()
            else None
        ),
    )
    db.add(decision)
    db.commit()
    db.refresh(decision)
    return decision


@router.delete(
    "/projects/{project_id}/decisions/{decision_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_project_decision(
    project_id: int,
    decision_id: int,
    db: DbSession,
):
    decision = db.get(ProjectDecision, decision_id)
    if (
        decision is None
        or decision.project_id != project_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Decision not found",
        )
    db.delete(decision)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
