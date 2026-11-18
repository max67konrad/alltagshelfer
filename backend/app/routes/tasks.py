from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import Project, ProjectMilestone, ProjectTask
from app.schemas import (
    GlobalTaskCreate,
    GlobalTaskRead,
    ProjectTaskUpdate,
)


router = APIRouter(
    prefix="/tasks",
    tags=["tasks"],
    dependencies=[Depends(require_auth)],
)

DbSession = Annotated[Session, Depends(get_db)]
TaskScope = Literal[
    "all",
    "open",
    "today",
    "overdue",
    "week",
    "doing",
    "done",
    "archived",
    "personal",
    "personal_all",
]


def _timezone() -> ZoneInfo:
    try:
        return ZoneInfo(
            os.getenv("ASSISTANT_TIMEZONE", "Europe/Berlin")
        )
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def _day_bounds() -> tuple[datetime, datetime, datetime]:
    now_local = datetime.now(_timezone())
    start_local = now_local.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    tomorrow_local = start_local + timedelta(days=1)
    week_end_local = start_local + timedelta(days=7)
    return (
        start_local.astimezone(timezone.utc),
        tomorrow_local.astimezone(timezone.utc),
        week_end_local.astimezone(timezone.utc),
    )


def _get_task(db: Session, task_id: int) -> ProjectTask:
    task = db.get(ProjectTask, task_id)
    if task is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found",
        )
    return task


def _validate_milestone(
    db: Session,
    project_id: int,
    milestone_id: int | None,
) -> None:
    if milestone_id is None:
        return

    milestone = db.get(ProjectMilestone, milestone_id)
    if (
        milestone is None
        or milestone.project_id != project_id
    ):
        raise HTTPException(
            status_code=422,
            detail="Milestone does not belong to project",
        )


def _task_read(task: ProjectTask) -> GlobalTaskRead:
    return GlobalTaskRead(
        id=task.id,
        project_id=task.project_id,
        project_title=task.project.title,
        milestone_id=task.milestone_id,
        milestone_title=(
            task.milestone.title
            if task.milestone
            else None
        ),
        title=task.title,
        description=task.description,
        status=task.status,
        priority=task.priority,
        due_date=task.due_date,
        completed_at=task.completed_at,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


@router.get("", response_model=list[GlobalTaskRead])
def list_tasks(
    db: DbSession,
    scope: TaskScope = Query(default="open"),
    project_id: int | None = Query(default=None),
):
    statement = select(ProjectTask).order_by(
        ProjectTask.due_date.asc().nullslast(),
        ProjectTask.priority.desc(),
        ProjectTask.id.desc(),
    )

    if scope in ("personal", "personal_all"):
        from app.services.daily import INBOX_PROJECT_TITLE
        statement = statement.join(Project).where(Project.title == INBOX_PROJECT_TITLE)
        if scope == "personal":
            statement = statement.where(ProjectTask.status.not_in(["done", "archived"]))
    if project_id is not None:
        statement = statement.where(
            ProjectTask.project_id == project_id
        )

    start, tomorrow, week_end = _day_bounds()
    now = datetime.now(timezone.utc)

    if scope == "open":
        statement = statement.where(
            ProjectTask.status != "done",
            ProjectTask.status != "archived"
        )
    elif scope == "today":
        statement = statement.where(
            ProjectTask.status != "done",
            ProjectTask.status != "archived",
            ProjectTask.due_date >= start,
            ProjectTask.due_date < tomorrow,
        )
    elif scope == "overdue":
        statement = statement.where(
            ProjectTask.status != "done",
            ProjectTask.status != "archived",
            ProjectTask.due_date.is_not(None),
            ProjectTask.due_date < now,
        )
    elif scope == "week":
        statement = statement.where(
            ProjectTask.status != "done",
            ProjectTask.status != "archived",
            ProjectTask.due_date.is_not(None),
            ProjectTask.due_date >= start,
            ProjectTask.due_date < week_end,
        )
    elif scope == "doing":
        statement = statement.where(
            ProjectTask.status == "doing"
        )
    elif scope == "done":
        statement = statement.where(
            ProjectTask.status == "done"
        )
    elif scope == "archived":
        statement = statement.where(
            ProjectTask.status == "archived"
        )

    tasks = db.scalars(statement).all()
    return [_task_read(task) for task in tasks]


@router.post(
    "",
    response_model=GlobalTaskRead,
    status_code=status.HTTP_201_CREATED,
)
def create_task(
    payload: GlobalTaskCreate,
    db: DbSession,
):
    project = db.get(Project, payload.project_id) if payload.project_id is not None else None
    if payload.project_id is None:
        from app.services.daily import get_or_create_inbox_project
        project = get_or_create_inbox_project(db)
    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    _validate_milestone(
        db,
        project.id,
        payload.milestone_id,
    )

    task = ProjectTask(
        project_id=project.id,
        milestone_id=payload.milestone_id,
        title=payload.title.strip(),
        description=(
            payload.description.strip()
            if payload.description
            and payload.description.strip()
            else None
        ),
        priority=payload.priority,
        due_date=payload.due_date,
    )
    project.updated_at = datetime.now(timezone.utc)
    db.add(task)
    db.commit()
    db.refresh(task)
    return _task_read(task)


@router.patch(
    "/{task_id}",
    response_model=GlobalTaskRead,
)
def update_task(
    task_id: int,
    payload: ProjectTaskUpdate,
    db: DbSession,
):
    task = _get_task(db, task_id)
    data = payload.model_dump(exclude_unset=True)

    if "milestone_id" in data:
        _validate_milestone(
            db,
            task.project_id,
            data["milestone_id"],
        )

    for field in ("title", "description"):
        if field in data:
            value = data[field]
            data[field] = (
                value.strip()
                if isinstance(value, str)
                and value.strip()
                else None
            )

    if "title" in data and data["title"] is None:
        raise HTTPException(
            status_code=422,
            detail="Task title cannot be empty",
        )

    if "status" in data:
        if (
            data["status"] == "done"
            and task.status != "done"
        ):
            task.completed_at = datetime.now(timezone.utc)
        elif data["status"] in {"todo", "doing"}:
            task.completed_at = None

    for field, value in data.items():
        setattr(task, field, value)

    task.project.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(task)
    return _task_read(task)


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_task(
    task_id: int,
    db: DbSession,
):
    task = _get_task(db, task_id)
    project = task.project
    db.delete(task)
    project.updated_at = datetime.now(timezone.utc)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
