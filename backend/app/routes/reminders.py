from __future__ import annotations

import calendar
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import Idea, Project, ProjectTask, Reminder
from app.schemas import ReminderCreate, ReminderRead, ReminderUpdate


router = APIRouter(
    prefix="/reminders",
    tags=["reminders"],
    dependencies=[Depends(require_auth)],
)

DbSession = Annotated[Session, Depends(get_db)]


def _get_reminder(db: Session, reminder_id: int) -> Reminder:
    reminder = db.get(Reminder, reminder_id)
    if reminder is None:
        raise HTTPException(
            status_code=404,
            detail="Reminder not found",
        )
    return reminder


def _validate_links(
    db: Session,
    *,
    task_id: int | None,
    project_id: int | None,
    idea_id: int | None,
) -> None:
    if task_id is not None and db.get(ProjectTask, task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if project_id is not None and db.get(Project, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    if idea_id is not None and db.get(Idea, idea_id) is None:
        raise HTTPException(status_code=404, detail="Idea not found")


def _next_month(value: datetime) -> datetime:
    if value.month == 12:
        year = value.year + 1
        month = 1
    else:
        year = value.year
        month = value.month + 1
    day = min(
        value.day,
        calendar.monthrange(year, month)[1],
    )
    return value.replace(
        year=year,
        month=month,
        day=day,
    )


@router.get("", response_model=list[ReminderRead])
def list_reminders(
    db: DbSession,
    include_done: bool = False,
):
    statement = select(Reminder)
    if not include_done:
        statement = statement.where(
            Reminder.status == "pending"
        )
    statement = statement.order_by(
        Reminder.status.asc(),
        Reminder.due_at.asc(),
        Reminder.id.desc(),
    )
    return db.scalars(statement).all()


@router.post(
    "",
    response_model=ReminderRead,
    status_code=status.HTTP_201_CREATED,
)
def create_reminder(
    payload: ReminderCreate,
    db: DbSession,
):
    _validate_links(
        db,
        task_id=payload.task_id,
        project_id=payload.project_id,
        idea_id=payload.idea_id,
    )
    reminder = Reminder(
        title=payload.title.strip(),
        message=(
            payload.message.strip()
            if payload.message
            and payload.message.strip()
            else None
        ),
        due_at=payload.due_at,
        repeat_rule=payload.repeat_rule,
        task_id=payload.task_id,
        project_id=payload.project_id,
        idea_id=payload.idea_id,
        status="pending",
    )
    db.add(reminder)
    db.commit()
    db.refresh(reminder)
    return reminder


@router.patch(
    "/{reminder_id}",
    response_model=ReminderRead,
)
def update_reminder(
    reminder_id: int,
    payload: ReminderUpdate,
    db: DbSession,
):
    reminder = _get_reminder(db, reminder_id)
    data = payload.model_dump(exclude_unset=True)
    for field in ("title", "message"):
        if field in data and isinstance(data[field], str):
            value = data[field].strip()
            data[field] = value or None
    if "title" in data and data["title"] is None:
        raise HTTPException(
            status_code=422,
            detail="Reminder title cannot be empty",
        )
    for field, value in data.items():
        setattr(reminder, field, value)
    db.commit()
    db.refresh(reminder)
    return reminder


@router.delete(
    "/{reminder_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_reminder(
    reminder_id: int,
    db: DbSession,
):
    reminder = _get_reminder(db, reminder_id)
    db.delete(reminder)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/due", response_model=list[ReminderRead])
def due_reminders(db: DbSession):
    now = datetime.now(timezone.utc)
    return db.scalars(
        select(Reminder)
        .where(
            Reminder.status == "pending",
            Reminder.due_at <= now,
        )
        .order_by(Reminder.due_at.asc())
        .limit(50)
    ).all()


@router.post(
    "/{reminder_id}/delivered",
    response_model=ReminderRead,
)
def mark_delivered(
    reminder_id: int,
    db: DbSession,
):
    reminder = _get_reminder(db, reminder_id)
    now = datetime.now(timezone.utc)
    reminder.last_delivered_at = now

    if reminder.repeat_rule == "daily":
        reminder.due_at = reminder.due_at + timedelta(days=1)
    elif reminder.repeat_rule == "weekly":
        reminder.due_at = reminder.due_at + timedelta(days=7)
    elif reminder.repeat_rule == "monthly":
        reminder.due_at = _next_month(reminder.due_at)
    else:
        reminder.status = "done"

    db.commit()
    db.refresh(reminder)
    return reminder
