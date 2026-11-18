from datetime import datetime, timezone
import os
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import (
    Document,
    Idea,
    Project,
    ProjectIdea,
    Note,
    ProjectDecision,
    ProjectMessage,
    ProjectMilestone,
    ProjectTask,
    ResearchRun,
)
from app.schemas import (
    ProjectChatRequest,
    ProjectChatResponse,
    ProjectCreate,
    ProjectMessageRead,
    ProjectMilestoneCreate,
    ProjectMilestoneRead,
    ProjectMilestoneUpdate,
    ProjectRead,
    ProjectTaskCreate,
    ProjectTaskRead,
    ProjectTaskUpdate,
    ProjectUpdate,
)
from app.services.ai import (
    AIServiceError,
    continue_project,
    plan_project_actions,
)
from app.services.documents import (
    format_project_document_context,
    project_document_hits,
)
from app.services.project_actions import (
    execute_project_actions,
    format_action_results,
)
from app.services.action_intent import plan_explicit_actions


router = APIRouter(
    prefix="/projects",
    tags=["projects"],
    dependencies=[
        Depends(require_auth)
    ],
)

DbSession = Annotated[
    Session,
    Depends(get_db),
]


def _get_project(
    db: Session,
    project_id: int,
) -> Project:
    project = db.get(
        Project,
        project_id,
    )

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found",
        )

    return project


def _touch_project(
    project: Project,
) -> None:
    project.updated_at = datetime.now(
        timezone.utc
    )


def project_read(
    project: Project,
) -> ProjectRead:
    idea_ids = sorted(
        link.idea_id
        for link in project.idea_links
    )

    visible_tasks = [
        task for task in project.tasks
        if task.status != "archived"
    ]
    task_total = len(visible_tasks)
    task_done = sum(
        1
        for task in visible_tasks
        if task.status == "done"
    )
    progress_percent = (
        round(task_done / task_total * 100)
        if task_total
        else 0
    )

    milestone_total = len(
        project.milestones
    )
    milestone_done = sum(
        1
        for milestone in project.milestones
        if milestone.status == "done"
    )

    return ProjectRead(
        id=project.id,
        title=project.title,
        description=project.description,
        goal=project.goal,
        status=project.status,
        source_idea_id=project.source_idea_id,
        idea_ids=idea_ids,
        task_total=task_total,
        task_done=task_done,
        progress_percent=progress_percent,
        milestone_total=milestone_total,
        milestone_done=milestone_done,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def _initial_task_titles(
    next_steps: str | None,
) -> list[str]:
    if not next_steps:
        return []

    titles: list[str] = []

    for raw_line in next_steps.splitlines():
        title = re.sub(
            r"^\s*(?:(?:[-*])|(?:\d+[.)]))\s*",
            "",
            raw_line,
        ).strip()

        if not title:
            continue

        title = title[:300]

        if title not in titles:
            titles.append(title)

        if len(titles) >= 5:
            break

    return titles


def _validate_milestone(
    db: Session,
    project_id: int,
    milestone_id: int | None,
) -> None:
    if milestone_id is None:
        return

    milestone = db.get(
        ProjectMilestone,
        milestone_id,
    )

    if (
        milestone is None
        or milestone.project_id != project_id
    ):
        raise HTTPException(
            status_code=422,
            detail="Milestone does not belong to project",
        )


def _project_context(
    db: Session,
    project: Project,
) -> str:
    idea_lines: list[str] = []

    for link in project.idea_links[:20]:
        idea = link.idea
        idea_lines.append(
            f"- Idee #{idea.id}: {idea.title} | "
            f"{(idea.summary or idea.original_text)[:500]}"
        )

    milestone_lines = [
        (
            f"- #{item.id} [{item.status}] {item.title}"
            + (
                f" | Zieltermin: {item.target_date.date().isoformat()}"
                if item.target_date
                else ""
            )
        )
        for item in project.milestones[:30]
    ]

    task_lines = [
        (
            f"- #{item.id} [{item.status}] [{item.priority}] {item.title}"
            + (
                f" | Meilenstein #{item.milestone_id}"
                if item.milestone_id
                else ""
            )
            + (
                f" | Faellig: {item.due_date.date().isoformat()}"
                if item.due_date
                else ""
            )
        )
        for item in project.tasks[:60]
        if item.status != "archived"
    ]

    research_runs = db.scalars(
        select(ResearchRun)
        .where(
            ResearchRun.project_id == project.id
        )
        .order_by(
            ResearchRun.created_at.desc(),
            ResearchRun.id.desc(),
        )
        .limit(3)
    ).all()

    research_lines = [
        f"- {run.query}: {run.summary[:900]}"
        for run in research_runs
    ]

    notes = db.scalars(
        select(Note)
        .where(Note.project_id == project.id)
        .order_by(Note.updated_at.desc())
        .limit(10)
    ).all()
    note_lines = [
        f"- {note.title}: {note.content[:700]}"
        for note in notes
    ]

    documents = db.scalars(
        select(Document)
        .where(Document.project_id == project.id)
        .order_by(Document.updated_at.desc())
        .limit(10)
    ).all()
    document_lines = [
        f"- Dokument #{document.id}: {document.title} | {(document.summary or document.extracted_text[:700])}"
        for document in documents
    ]

    decisions = db.scalars(
        select(ProjectDecision)
        .where(ProjectDecision.project_id == project.id)
        .order_by(ProjectDecision.created_at.desc())
        .limit(10)
    ).all()
    decision_lines = [
        (
            f"- {decision.title}: {decision.decision[:600]}"
            + (f" | Grund: {decision.reason[:400]}" if decision.reason else "")
        )
        for decision in decisions
    ]

    return "\n".join(
        [
            f"Projekt: {project.title}",
            f"Status: {project.status}",
            f"Beschreibung: {project.description or '(leer)'}",
            f"Ziel: {project.goal or '(leer)'}",
            "",
            "VERKNUEPFTE IDEEN",
            *(idea_lines or ["- keine"]),
            "",
            "MEILENSTEINE",
            *(milestone_lines or ["- keine"]),
            "",
            "AUFGABEN",
            *(task_lines or ["- keine"]),
            "",
            "LETZTE RECHERCHE",
            *(research_lines or ["- keine"]),
            "",
            "PROJEKTNOTIZEN",
            *(note_lines or ["- keine"]),
            "",
            "DOKUMENTE / WISSEN",
            *(document_lines or ["- keine"]),
            "",
            "ENTSCHEIDUNGEN",
            *(decision_lines or ["- keine"]),
        ]
    )


def _looks_like_action_request(text: str) -> bool:
    normalized = " ".join(text.lower().split())
    patterns = (
        r"\btrag(?:e)?\b",
        r"\beintragen\b",
        r"\berstell(?:e)?\b",
        r"\banlegen\b",
        r"\bleg(?:e)?\b.+\ban\b",
        r"\bfueg(?:e)?\b.+\bhinzu\b",
        r"\bfüg(?:e)?\b.+\bhinzu\b",
        r"\bspeicher(?:e)?\b",
        r"\berinner(?:e)?\b",
        r"\buebernimm\b",
        r"\bübernimm\b",
        r"\bmach (?:das|es)\b",
        r"\bplane?\b.+\bein\b",
    )
    return any(re.search(pattern, normalized) for pattern in patterns)


@router.get(
    "",
    response_model=list[ProjectRead],
)
def list_projects(
    db: DbSession,
):
    projects = db.scalars(
        select(Project)
        .order_by(
            Project.updated_at.desc(),
            Project.id.desc(),
        )
    ).all()

    return [
        project_read(project)
        for project in projects
    ]


@router.post(
    "",
    response_model=ProjectRead,
    status_code=status.HTTP_201_CREATED,
)
def create_project(
    payload: ProjectCreate,
    db: DbSession,
):
    project = Project(
        title=payload.title.strip(),
        description=(
            payload.description.strip()
            if payload.description
            else None
        ),
        goal=(
            payload.goal.strip()
            if payload.goal
            else None
        ),
    )

    db.add(project)
    db.commit()
    db.refresh(project)

    return project_read(project)


@router.post(
    "/from-idea/{idea_id}",
    response_model=ProjectRead,
)
def create_project_from_idea(
    idea_id: int,
    db: DbSession,
):
    idea = db.get(
        Idea,
        idea_id,
    )

    if idea is None:
        raise HTTPException(
            status_code=404,
            detail="Idea not found",
        )

    existing = db.scalar(
        select(Project)
        .where(
            Project.source_idea_id == idea_id
        )
    )

    if existing is not None:
        return project_read(existing)

    project = Project(
        title=idea.title[:200],
        description=(
            idea.summary
            or idea.original_text
        ),
        goal=(
            idea.solution
            or idea.mvp
        ),
        source_idea_id=idea.id,
        status="planning",
    )

    db.add(project)
    db.flush()

    db.add(
        ProjectIdea(
            project_id=project.id,
            idea_id=idea.id,
        )
    )

    for task_title in _initial_task_titles(
        idea.next_steps
    ):
        db.add(
            ProjectTask(
                project_id=project.id,
                title=task_title,
                priority="normal",
                status="todo",
            )
        )

    if idea.status in {
        "inbox",
        "developing",
    }:
        idea.status = "implementing"

    db.commit()
    db.refresh(project)

    return project_read(project)


@router.get(
    "/{project_id}/tasks",
    response_model=list[ProjectTaskRead],
)
def list_project_tasks(
    project_id: int,
    db: DbSession,
):
    _get_project(db, project_id)

    return db.scalars(
        select(ProjectTask)
        .where(
            ProjectTask.project_id == project_id
        )
        .order_by(
            ProjectTask.id.desc()
        )
    ).all()


@router.post(
    "/{project_id}/tasks",
    response_model=ProjectTaskRead,
    status_code=status.HTTP_201_CREATED,
)
def create_project_task(
    project_id: int,
    payload: ProjectTaskCreate,
    db: DbSession,
):
    project = _get_project(
        db,
        project_id,
    )
    _validate_milestone(
        db,
        project_id,
        payload.milestone_id,
    )

    task = ProjectTask(
        project_id=project_id,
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

    db.add(task)
    _touch_project(project)
    db.commit()
    db.refresh(task)

    return task


@router.patch(
    "/{project_id}/tasks/{task_id}",
    response_model=ProjectTaskRead,
)
def update_project_task(
    project_id: int,
    task_id: int,
    payload: ProjectTaskUpdate,
    db: DbSession,
):
    project = _get_project(
        db,
        project_id,
    )
    task = db.get(
        ProjectTask,
        task_id,
    )

    if (
        task is None
        or task.project_id != project_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Task not found",
        )

    data = payload.model_dump(
        exclude_unset=True
    )

    if "milestone_id" in data:
        _validate_milestone(
            db,
            project_id,
            data["milestone_id"],
        )

    for field in (
        "title",
        "description",
    ):
        if field in data:
            value = data[field]
            data[field] = (
                value.strip()
                if isinstance(value, str)
                and value.strip()
                else None
            )

    if (
        "title" in data
        and data["title"] is None
    ):
        raise HTTPException(
            status_code=422,
            detail="Task title cannot be empty",
        )

    if "status" in data:
        if (
            data["status"] == "done"
            and task.status != "done"
        ):
            task.completed_at = datetime.now(
                timezone.utc
            )
        elif data["status"] in {"todo", "doing"}:
            task.completed_at = None

    for field, value in data.items():
        setattr(task, field, value)

    _touch_project(project)
    db.commit()
    db.refresh(task)

    return task


@router.delete(
    "/{project_id}/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_project_task(
    project_id: int,
    task_id: int,
    db: DbSession,
):
    project = _get_project(
        db,
        project_id,
    )
    task = db.get(
        ProjectTask,
        task_id,
    )

    if (
        task is None
        or task.project_id != project_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Task not found",
        )

    db.delete(task)
    _touch_project(project)
    db.commit()

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )


@router.get(
    "/{project_id}/milestones",
    response_model=list[ProjectMilestoneRead],
)
def list_project_milestones(
    project_id: int,
    db: DbSession,
):
    _get_project(db, project_id)

    return db.scalars(
        select(ProjectMilestone)
        .where(
            ProjectMilestone.project_id == project_id
        )
        .order_by(
            ProjectMilestone.id.desc()
        )
    ).all()


@router.post(
    "/{project_id}/milestones",
    response_model=ProjectMilestoneRead,
    status_code=status.HTTP_201_CREATED,
)
def create_project_milestone(
    project_id: int,
    payload: ProjectMilestoneCreate,
    db: DbSession,
):
    project = _get_project(
        db,
        project_id,
    )

    milestone = ProjectMilestone(
        project_id=project_id,
        title=payload.title.strip(),
        description=(
            payload.description.strip()
            if payload.description
            and payload.description.strip()
            else None
        ),
        target_date=payload.target_date,
    )

    db.add(milestone)
    _touch_project(project)
    db.commit()
    db.refresh(milestone)

    return milestone


@router.patch(
    "/{project_id}/milestones/{milestone_id}",
    response_model=ProjectMilestoneRead,
)
def update_project_milestone(
    project_id: int,
    milestone_id: int,
    payload: ProjectMilestoneUpdate,
    db: DbSession,
):
    project = _get_project(
        db,
        project_id,
    )
    milestone = db.get(
        ProjectMilestone,
        milestone_id,
    )

    if (
        milestone is None
        or milestone.project_id != project_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Milestone not found",
        )

    data = payload.model_dump(
        exclude_unset=True
    )

    for field in (
        "title",
        "description",
    ):
        if field in data:
            value = data[field]
            data[field] = (
                value.strip()
                if isinstance(value, str)
                and value.strip()
                else None
            )

    if (
        "title" in data
        and data["title"] is None
    ):
        raise HTTPException(
            status_code=422,
            detail="Milestone title cannot be empty",
        )

    for field, value in data.items():
        setattr(milestone, field, value)

    _touch_project(project)
    db.commit()
    db.refresh(milestone)

    return milestone


@router.delete(
    "/{project_id}/milestones/{milestone_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_project_milestone(
    project_id: int,
    milestone_id: int,
    db: DbSession,
):
    project = _get_project(
        db,
        project_id,
    )
    milestone = db.get(
        ProjectMilestone,
        milestone_id,
    )

    if (
        milestone is None
        or milestone.project_id != project_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Milestone not found",
        )

    db.delete(milestone)
    _touch_project(project)
    db.commit()

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )


@router.get(
    "/{project_id}/messages",
    response_model=list[ProjectMessageRead],
)
def list_project_messages(
    project_id: int,
    db: DbSession,
):
    _get_project(db, project_id)

    return db.scalars(
        select(ProjectMessage)
        .where(
            ProjectMessage.project_id == project_id
        )
        .order_by(ProjectMessage.id)
    ).all()


@router.post(
    "/{project_id}/chat",
    response_model=ProjectChatResponse,
)
def chat_with_project(
    project_id: int,
    payload: ProjectChatRequest,
    db: DbSession,
):
    project = _get_project(
        db,
        project_id,
    )

    history_rows = db.scalars(
        select(ProjectMessage)
        .where(
            ProjectMessage.project_id == project_id
        )
        .order_by(ProjectMessage.id)
    ).all()

    history = [
        {
            "role": row.role,
            "content": row.content,
        }
        for row in history_rows
    ]

    user_content = payload.content.strip()
    document_hits = project_document_hits(
        db,
        project.id,
        user_content,
    )
    project_context = _project_context(
        db,
        project,
    )
    document_context = format_project_document_context(
        document_hits
    )
    if document_context:
        project_context = (
            project_context
            + "\n\n"
            + document_context
        )

    action_results = []
    try:
        is_action_request = _looks_like_action_request(user_content)
        action_plan = None

        if is_action_request:
            timezone_name = os.getenv(
                "ASSISTANT_TIMEZONE",
                "Europe/Berlin",
            )
            try:
                local_tz = ZoneInfo(timezone_name)
            except ZoneInfoNotFoundError:
                timezone_name = "Europe/Berlin"
                local_tz = ZoneInfo("Europe/Berlin")

            now_local = datetime.now(local_tz).isoformat(timespec="minutes")

            # First handle common German commands deterministically. This makes
            # explicit actions reliable even when structured LLM output fails.
            action_plan = plan_explicit_actions(
                history,
                user_content,
                now_local=now_local,
                timezone_name=timezone_name,
            )

            if not action_plan.actions:
                try:
                    action_plan = plan_project_actions(
                        project_context,
                        history,
                        user_content,
                        now_local=now_local,
                        timezone_name=timezone_name,
                    )
                except AIServiceError:
                    action_plan = None

        if action_plan is not None and action_plan.actions:
            action_results = execute_project_actions(
                db,
                project,
                user_content,
                action_plan.actions,
            )
            assistant_content = format_action_results(
                action_results
            )
        elif is_action_request:
            assistant_content = (
                "Ich habe erkannt, dass du etwas in der App ändern möchtest, "
                "konnte die Aktion aber nicht sicher genug bestimmen. "
                "Nenne bitte kurz Typ und Zeitpunkt, z. B. "
                "'Erstelle eine Aufgabe Backup prüfen für morgen' oder "
                "'Erinnere mich morgen um 18 Uhr daran, am Projekt weiterzumachen'."
            )
        else:
            assistant_content = continue_project(
                project_context,
                history,
                user_content,
            )
    except AIServiceError as exc:
        raise HTTPException(
            status_code=502,
            detail="AI service unavailable",
        ) from exc

    user_message = ProjectMessage(
        project_id=project_id,
        role="user",
        content=user_content,
    )
    assistant_message = ProjectMessage(
        project_id=project_id,
        role="assistant",
        content=assistant_content,
    )

    db.add_all([
        user_message,
        assistant_message,
    ])
    _touch_project(project)
    db.commit()
    db.refresh(user_message)
    db.refresh(assistant_message)

    return ProjectChatResponse(
        user_message=ProjectMessageRead.model_validate(
            user_message
        ),
        assistant_message=ProjectMessageRead.model_validate(
            assistant_message
        ),
        executed_actions=action_results,
    )


@router.get(
    "/{project_id}",
    response_model=ProjectRead,
)
def get_project(
    project_id: int,
    db: DbSession,
):
    return project_read(
        _get_project(
            db,
            project_id,
        )
    )


@router.patch(
    "/{project_id}",
    response_model=ProjectRead,
)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: DbSession,
):
    project = _get_project(
        db,
        project_id,
    )

    data = payload.model_dump(
        exclude_unset=True
    )

    for field in (
        "title",
        "description",
        "goal",
    ):
        if field in data:
            value = data[field]
            data[field] = (
                value.strip()
                if isinstance(value, str)
                and value.strip()
                else None
            )

    if (
        "title" in data
        and data["title"] is None
    ):
        raise HTTPException(
            status_code=422,
            detail="Project title cannot be empty",
        )

    for field, value in data.items():
        setattr(
            project,
            field,
            value,
        )

    db.commit()
    db.refresh(project)

    return project_read(project)


@router.post(
    "/{project_id}/ideas/{idea_id}",
    response_model=ProjectRead,
)
def add_idea_to_project(
    project_id: int,
    idea_id: int,
    db: DbSession,
):
    project = _get_project(
        db,
        project_id,
    )
    idea = db.get(
        Idea,
        idea_id,
    )

    if idea is None:
        raise HTTPException(
            status_code=404,
            detail="Idea not found",
        )

    existing = db.scalar(
        select(ProjectIdea)
        .where(
            ProjectIdea.project_id == project_id,
            ProjectIdea.idea_id == idea_id,
        )
    )

    if existing is None:
        db.add(
            ProjectIdea(
                project_id=project_id,
                idea_id=idea_id,
            )
        )
        _touch_project(project)
        db.commit()
        db.refresh(project)

    return project_read(project)


@router.delete(
    "/{project_id}/ideas/{idea_id}",
    response_model=ProjectRead,
)
def remove_idea_from_project(
    project_id: int,
    idea_id: int,
    db: DbSession,
):
    project = _get_project(
        db,
        project_id,
    )

    link = db.scalar(
        select(ProjectIdea)
        .where(
            ProjectIdea.project_id == project_id,
            ProjectIdea.idea_id == idea_id,
        )
    )

    if link is not None:
        db.delete(link)
        _touch_project(project)
        db.commit()
        db.refresh(project)

    return project_read(project)


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_project(
    project_id: int,
    db: DbSession,
):
    project = _get_project(
        db,
        project_id,
    )

    db.delete(project)
    db.commit()

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
