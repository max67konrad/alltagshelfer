from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Idea, Project, ProjectTask, Reminder
from app.schemas import AssistantExecutedActionRead


@dataclass
class LifecyclePlan:
    action: str
    entity_type: str
    entity_id: int
    title: str
    requires_confirmation: bool = False


def _norm(value: str) -> str:
    value = (
        value.lower()
        .replace("ä", "a")
        .replace("ö", "o")
        .replace("ü", "u")
        .replace("ß", "ss")
    )
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def _detect_entity_type(text: str) -> str | None:
    value = _norm(text)
    if re.search(r"\b(aufgabe|task|todo)\b", value):
        return "task"
    if re.search(r"\bprojekt\b", value):
        return "project"
    if re.search(r"\bidee\b", value):
        return "idea"
    if re.search(r"\b(erinnerung|reminder)\b", value):
        return "reminder"
    return None


def _detect_action(text: str) -> str | None:
    value = _norm(text)
    if re.search(r"\b(losch|loesch|delete|endgultig entfernen|endgueltig entfernen)\w*\b", value):
        return "delete"
    if re.search(r"\barchivier\w*\b", value):
        return "archive"
    if re.search(r"\b(wiederherstell\w*|aus dem archiv hol\w*)\b", value):
        return "restore"
    if re.search(r"\b(wieder offn\w*|wiederoffn\w*|auf offen setz\w*)\b", value):
        return "reopen"
    if re.search(r"\b(erledigt|erledige|abhak\w*|abschliess\w*|abschließ\w*|fertig markieren)\b", value):
        return "complete"
    return None


def _explicit_id(text: str, entity_type: str) -> int | None:
    patterns = {
        "task": r"(?:aufgabe|task|todo)\s*(\d+)",
        "project": r"projekt\s*(\d+)",
        "idea": r"idee\s*(\d+)",
        "reminder": r"(?:erinnerung|reminder)\s*(\d+)",
    }
    normalized = _norm(text)
    match = re.search(patterns[entity_type], normalized)
    if match:
        return int(match.group(1))
    match = re.search(r"#\s*(\d+)", text)
    return int(match.group(1)) if match else None


def _quoted_title(text: str) -> str | None:
    match = re.search(r'["„](.+?)["“]', text)
    return match.group(1).strip() if match else None


def _model(entity_type: str):
    return {
        "task": ProjectTask,
        "project": Project,
        "idea": Idea,
        "reminder": Reminder,
    }[entity_type]


def _candidate_query(entity_type: str, project_id: int | None):
    model = _model(entity_type)
    stmt = select(model).order_by(model.id.desc()).limit(500)
    if entity_type == "task" and project_id is not None:
        stmt = (
            select(ProjectTask)
            .where(ProjectTask.project_id == project_id)
            .order_by(ProjectTask.id.desc())
            .limit(500)
        )
    return stmt


def _title_in_text(title: str, text: str) -> bool:
    needle = _norm(title)
    haystack = _norm(text)
    if not needle:
        return False
    # Word-boundary style containment. This keeps a task named "test" from
    # accidentally matching a word such as "testen".
    return f" {needle} " in f" {haystack} "


def _resolve(
    db: Session,
    entity_type: str,
    text: str,
    *,
    project_id: int | None = None,
):
    model = _model(entity_type)
    entity_id = _explicit_id(text, entity_type)
    if entity_id is not None:
        entity = db.get(model, entity_id)
        if (
            entity_type == "task"
            and project_id is not None
            and entity is not None
            and entity.project_id != project_id
        ):
            return None
        return entity

    # If the UI has an explicit project context, commands such as
    # "archiviere dieses Projekt" should target that selected project.
    if entity_type == "project" and project_id is not None:
        value = _norm(text)
        if re.search(r"\b(dieses|diesem|das|mein|aktuelles|aktuelle)\s+projekt\b", value):
            return db.get(Project, project_id)

    candidates = list(db.scalars(_candidate_query(entity_type, project_id)).all())

    quoted = _quoted_title(text)
    if quoted:
        needle = _norm(quoted)
        exact = [item for item in candidates if _norm(item.title) == needle]
        if len(exact) == 1:
            return exact[0]
        partial = [item for item in candidates if needle and needle in _norm(item.title)]
        return partial[0] if len(partial) == 1 else None

    # Natural language lifecycle commands usually contain the existing title:
    # "Loesche die Aufgabe Test im Projekt Roller Tuning Shop".
    # Prefer an exact normalized title occurrence and only proceed when it is
    # unambiguous. This is intentionally conservative for destructive actions.
    title_matches = [item for item in candidates if _title_in_text(item.title, text)]
    if len(title_matches) == 1:
        return title_matches[0]

    # If several candidate titles occur (for example one title is contained in
    # another), prefer the longest unique title. Still refuse exact ties.
    if len(title_matches) > 1:
        longest = max(len(_norm(item.title)) for item in title_matches)
        best = [item for item in title_matches if len(_norm(item.title)) == longest]
        if len(best) == 1:
            return best[0]

    return None


def plan_lifecycle_action(
    db: Session,
    text: str,
    *,
    project_id: int | None = None,
) -> LifecyclePlan | None:
    value = _norm(text)
    if value.startswith(("was ", "welche ", "welcher ", "wie ", "wann ", "warum ")) or text.strip().endswith("?"):
        return None

    action = _detect_action(text)
    entity_type = _detect_entity_type(text)
    if action is None or entity_type is None:
        return None

    entity = _resolve(db, entity_type, text, project_id=project_id)
    if entity is None:
        return None

    return LifecyclePlan(
        action=action,
        entity_type=entity_type,
        entity_id=entity.id,
        title=entity.title,
        requires_confirmation=(action == "delete"),
    )


def _url(entity_type: str, entity) -> str | None:
    if entity_type == "task":
        return f"/tasks?task={entity.id}"
    if entity_type == "project":
        return f"/projects/{entity.id}"
    if entity_type == "idea":
        return f"/ideas/{entity.id}"
    if entity_type == "reminder":
        return "/reminders"
    return None


def execute_lifecycle_action(db: Session, plan: LifecyclePlan) -> AssistantExecutedActionRead:
    model = _model(plan.entity_type)
    entity = db.get(model, plan.entity_id)
    if entity is None:
        return AssistantExecutedActionRead(
            action=plan.action,
            status="failed",
            entity_type=plan.entity_type,
            entity_id=plan.entity_id,
            title=plan.title,
            message="Eintrag wurde nicht mehr gefunden.",
            url=None,
        )

    if plan.action == "delete":
        db.delete(entity)
        db.commit()
        return AssistantExecutedActionRead(
            action="delete",
            status="done",
            entity_type=plan.entity_type,
            entity_id=plan.entity_id,
            title=plan.title,
            message=f"Endgueltig geloescht: {plan.title}",
            url=None,
        )

    if plan.entity_type == "task":
        if plan.action == "complete":
            entity.status = "done"
            entity.completed_at = datetime.now(timezone.utc)
        elif plan.action == "reopen":
            entity.status = "todo"
            entity.completed_at = None
        elif plan.action == "archive":
            entity.status = "archived"
        elif plan.action == "restore":
            entity.status = "todo"
            entity.completed_at = None
        else:
            raise ValueError("unsupported task action")

    elif plan.entity_type == "project":
        mapping = {"complete": "done", "reopen": "active", "archive": "archived", "restore": "active"}
        entity.status = mapping[plan.action]

    elif plan.entity_type == "idea":
        mapping = {"complete": "done", "reopen": "developing", "archive": "archived", "restore": "inbox"}
        entity.status = mapping[plan.action]

    elif plan.entity_type == "reminder":
        mapping = {"complete": "done", "reopen": "pending", "archive": "archived", "restore": "pending"}
        entity.status = mapping[plan.action]

    db.commit()
    message_map = {
        "complete": "Als erledigt markiert",
        "reopen": "Wieder geoeffnet",
        "archive": "Archiviert",
        "restore": "Wiederhergestellt",
    }
    return AssistantExecutedActionRead(
        action=plan.action,
        status="done",
        entity_type=plan.entity_type,
        entity_id=plan.entity_id,
        title=plan.title,
        message=f"{message_map[plan.action]}: {plan.title}",
        url=_url(plan.entity_type, entity),
    )
