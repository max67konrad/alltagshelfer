import os
from datetime import datetime, time, timedelta, timezone
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import Idea, Project, ProjectTask, Reminder
from app.schemas import DailyRecapRead
from app.services.ai import (
    AIServiceError,
    build_daily_recap,
)


router = APIRouter(
    prefix="/assistant",
    tags=["assistant"],
    dependencies=[
        Depends(require_auth)
    ],
)

DbSession = Annotated[
    Session,
    Depends(get_db),
]


def _timezone() -> ZoneInfo:
    name = os.getenv(
        "ASSISTANT_TIMEZONE",
        "Europe/Berlin",
    )

    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def _fallback_recap(
    new_ideas: list[Idea],
    changed_ideas: list[Idea],
    active_projects: list[Project],
) -> str:
    lines = [
        "Tagesrueckblick",
        "",
        f"- Neue Ideen: {len(new_ideas)}",
        f"- Weiter bearbeitete Ideen: {len(changed_ideas)}",
        f"- Aktive/geplante Projekte: {len(active_projects)}",
    ]

    if new_ideas:
        lines.extend([
            "",
            "Neue Ideen:",
            *[
                f"- #{idea.id} {idea.title}"
                for idea in new_ideas[:5]
            ],
        ])

    if active_projects:
        lines.extend([
            "",
            "Projekte im Blick:",
            *[
                f"- #{project.id} {project.title} [{project.status}]"
                for project in active_projects[:5]
            ],
        ])

    if not new_ideas and not changed_ideas:
        lines.extend([
            "",
            "Heute gab es keine neuen oder geaenderten Ideen.",
        ])

    return "\n".join(lines)


@router.get(
    "/recap",
    response_model=DailyRecapRead,
)
def daily_recap(
    db: DbSession,
):
    tz = _timezone()
    now_local = datetime.now(tz)
    start_local = datetime.combine(
        now_local.date(),
        time.min,
        tzinfo=tz,
    )
    start_utc = start_local.astimezone(
        timezone.utc
    )

    new_ideas = list(
        db.scalars(
            select(Idea)
            .where(
                Idea.created_at >= start_utc,
                Idea.status != "archived",
            )
            .order_by(
                Idea.created_at.desc()
            )
        ).all()
    )

    changed_ideas = list(
        db.scalars(
            select(Idea)
            .where(
                Idea.updated_at >= start_utc,
                Idea.created_at < start_utc,
                Idea.status != "archived",
            )
            .order_by(
                Idea.updated_at.desc()
            )
        ).all()
    )

    active_projects = list(
        db.scalars(
            select(Project)
            .where(
                Project.status.in_([
                    "planning",
                    "active",
                ])
            )
            .order_by(
                Project.updated_at.desc()
            )
            .limit(10)
        ).all()
    )

    tomorrow_utc = (start_local + timedelta(days=1)).astimezone(timezone.utc)
    now_utc = datetime.now(timezone.utc)

    due_tasks = list(
        db.scalars(
            select(ProjectTask)
            .where(
                ProjectTask.status != "done",
            ProjectTask.status != "archived",
                ProjectTask.due_date >= start_utc,
                ProjectTask.due_date < tomorrow_utc,
            )
            .order_by(ProjectTask.due_date.asc())
            .limit(15)
        ).all()
    )

    overdue_tasks = list(
        db.scalars(
            select(ProjectTask)
            .where(
                ProjectTask.status != "done",
            ProjectTask.status != "archived",
                ProjectTask.due_date.is_not(None),
                ProjectTask.due_date < now_utc,
                ProjectTask.due_date < start_utc,
            )
            .order_by(ProjectTask.due_date.asc())
            .limit(15)
        ).all()
    )

    active_reminders = list(
        db.scalars(
            select(Reminder)
            .where(Reminder.status == "pending")
            .order_by(Reminder.due_at.asc())
            .limit(10)
        ).all()
    )

    status_text = "\n".join(
        [
            f"Datum: {now_local.date().isoformat()}",
            f"Neue Ideen: {len(new_ideas)}",
            *[
                f"- Neue Idee #{idea.id}: {idea.title}"
                for idea in new_ideas[:8]
            ],
            "",
            f"Bearbeitete aeltere Ideen: {len(changed_ideas)}",
            *[
                f"- Idee #{idea.id}: {idea.title} [{idea.status}]"
                for idea in changed_ideas[:8]
            ],
            "",
            f"Aktive/geplante Projekte: {len(active_projects)}",
            *[
                f"- Projekt #{project.id}: {project.title} [{project.status}]"
                for project in active_projects[:8]
            ],
            "",
            f"Heute faellige Aufgaben: {len(due_tasks)}",
            *[
                f"- Aufgabe #{task.id}: {task.title} [{task.priority}]"
                for task in due_tasks[:8]
            ],
            "",
            f"Ueberfaellige Aufgaben: {len(overdue_tasks)}",
            *[
                f"- Aufgabe #{task.id}: {task.title} [{task.priority}]"
                for task in overdue_tasks[:8]
            ],
            "",
            f"Aktive Erinnerungen: {len(active_reminders)}",
            *[
                f"- {reminder.title} @ {reminder.due_at.isoformat()}"
                for reminder in active_reminders[:8]
            ],
        ]
    )

    fallback = _fallback_recap(
        new_ideas,
        changed_ideas,
        active_projects,
    )

    try:
        content = build_daily_recap(
            status_text
        )
    except AIServiceError:
        content = fallback

    return DailyRecapRead(
        content=content,
        new_ideas=len(new_ideas),
        changed_ideas=len(changed_ideas),
        active_projects=len(active_projects),
        due_tasks=len(due_tasks),
        overdue_tasks=len(overdue_tasks),
        active_reminders=len(active_reminders),
        created_at=datetime.now(timezone.utc),
    )
