from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AssistantActionLog,
    CalendarEvent,
    CalendarPreference,
    ExternalCalendar,
    Idea,
    Note,
    Project,
    ProjectDecision,
    ProjectMilestone,
    ProjectTask,
    Reminder,
)
from app.schemas import (
    ProjectActionResultRead,
    ProjectActionSpec,
)
from app.services.calendar_sync import CalendarSyncError, push_new_event


class ProjectActionError(ValueError):
    pass


def _tz() -> ZoneInfo:
    try:
        return ZoneInfo(os.getenv("ASSISTANT_TIMEZONE", "Europe/Berlin"))
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def _parse_dt(value: str | None, *, field: str) -> datetime:
    if not value:
        raise ProjectActionError(f"{field} fehlt")
    text = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ProjectActionError(f"{field} ist kein gueltiges ISO-Datum") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=_tz())
    return parsed.astimezone(timezone.utc)


def _optional_dt(value: str | None, *, field: str) -> datetime | None:
    if not value:
        return None
    return _parse_dt(value, field=field)


def _required(value: str | None, *, field: str, max_length: int) -> str:
    text = (value or "").strip()
    if not text:
        raise ProjectActionError(f"{field} fehlt")
    return text[:max_length]


def _optional(value: str | None, *, max_length: int | None = None) -> str | None:
    text = (value or "").strip()
    if not text:
        return None
    if max_length is not None:
        return text[:max_length]
    return text


def _fingerprint(project_id: int | None, request_text: str, actions: list[ProjectActionSpec]) -> str:
    payload = {
        "project_id": project_id,
        "request": " ".join(request_text.lower().split()),
        "actions": [action.model_dump(mode="json") for action in actions],
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _result_from_log(log: AssistantActionLog, *, duplicate: bool = False) -> ProjectActionResultRead:
    return ProjectActionResultRead(
        action=log.action_type,
        status="already_done" if duplicate and log.status == "created" else log.status,
        entity_type=log.entity_type,
        entity_id=log.entity_id,
        title=log.title,
        message=(
            f"Bereits ausgefuehrt: {log.result_message}"
            if duplicate and log.status == "created"
            else log.result_message
        ),
        url=_entity_url(log.entity_type, log.entity_id, log.project_id),
    )


def _entity_url(entity_type: str | None, entity_id: int | None, project_id: int | None) -> str | None:
    if entity_type == "task" and project_id:
        return f"/projects/{project_id}"
    if entity_type == "milestone" and project_id:
        return f"/projects/{project_id}"
    if entity_type == "note" and project_id:
        return f"/projects/{project_id}"
    if entity_type == "decision" and project_id:
        return f"/projects/{project_id}"
    if entity_type == "calendar_event":
        return "/calendar"
    if entity_type == "reminder":
        return "/reminders"
    if entity_type == "idea" and entity_id:
        return f"/ideas/{entity_id}"
    if entity_type == "project" and entity_id:
        return f"/projects/{entity_id}"
    return None


def _execute_one(
    db: Session,
    current_project: Project | None,
    action: ProjectActionSpec,
) -> tuple[str, int, str, str]:
    if action.action == "create_task":
        if current_project is None:
            raise ProjectActionError("Fuer eine Aufgabe muss ein Projekt ausgewaehlt sein")
        title = _required(action.title, field="Aufgabentitel", max_length=300)
        priority = action.priority or "normal"
        task = ProjectTask(
            project_id=current_project.id,
            title=title,
            description=_optional(action.description, max_length=5000),
            priority=priority,
            due_date=_optional_dt(action.due_at, field="Faelligkeit"),
        )
        db.add(task)
        db.flush()
        return "task", task.id, title, f"Aufgabe #{task.id} angelegt: {title}"

    if action.action == "create_milestone":
        if current_project is None:
            raise ProjectActionError("Fuer einen Meilenstein muss ein Projekt ausgewaehlt sein")
        title = _required(action.title, field="Meilensteintitel", max_length=200)
        milestone = ProjectMilestone(
            project_id=current_project.id,
            title=title,
            description=_optional(action.description, max_length=5000),
            target_date=_optional_dt(action.target_at, field="Zieltermin"),
        )
        db.add(milestone)
        db.flush()
        return "milestone", milestone.id, title, f"Meilenstein #{milestone.id} angelegt: {title}"

    if action.action == "create_note":
        if current_project is None:
            raise ProjectActionError("Fuer eine Projektnotiz muss ein Projekt ausgewaehlt sein")
        title = _required(action.title, field="Notiztitel", max_length=200)
        content = _optional(action.content) or _optional(action.description) or ""
        note = Note(
            project_id=current_project.id,
            title=title,
            content=content[:20000],
            is_pinned=False,
        )
        db.add(note)
        db.flush()
        return "note", note.id, title, f"Projektnotiz #{note.id} angelegt: {title}"

    if action.action == "create_decision":
        if current_project is None:
            raise ProjectActionError("Fuer eine Projektentscheidung muss ein Projekt ausgewaehlt sein")
        title = _required(action.title, field="Entscheidungstitel", max_length=200)
        decision_text = _required(action.decision, field="Entscheidung", max_length=10000)
        decision = ProjectDecision(
            project_id=current_project.id,
            title=title,
            decision=decision_text,
            reason=_optional(action.reason, max_length=10000),
        )
        db.add(decision)
        db.flush()
        return "decision", decision.id, title, f"Entscheidung #{decision.id} dokumentiert: {title}"

    if action.action == "create_calendar_event":
        title = _required(action.title, field="Termintitel", max_length=300)
        start_at = _parse_dt(action.start_at, field="Terminstart")
        all_day = bool(action.all_day)
        if all_day:
            local = start_at.astimezone(_tz())
            start_local = local.replace(hour=0, minute=0, second=0, microsecond=0)
            start_at = start_local.astimezone(timezone.utc)
            end_at = (start_local + timedelta(days=1)).astimezone(timezone.utc)
        else:
            end_at = _optional_dt(action.end_at, field="Terminende") or (start_at + timedelta(hours=1))
            if end_at <= start_at:
                raise ProjectActionError("Terminende muss nach dem Start liegen")
        event = CalendarEvent(
            title=title,
            description=_optional(action.description, max_length=10000),
            start_at=start_at,
            end_at=end_at,
            all_day=all_day,
            location=_optional(action.location, max_length=300),
            source="assistant",
            project_id=current_project.id if current_project is not None else None,
        )
        db.add(event)
        db.flush()

        pref = db.scalar(select(CalendarPreference).order_by(CalendarPreference.id).limit(1))
        target = (
            db.get(ExternalCalendar, pref.default_external_calendar_id)
            if pref is not None and pref.default_external_calendar_id is not None
            else None
        )
        if target is not None and target.enabled and target.writable:
            try:
                push_new_event(db, event, target, commit=False)
            except CalendarSyncError as exc:
                # The user asked for a real calendar action. If the configured external
                # target is unavailable, do not silently claim that iCloud was updated.
                raise ProjectActionError(f"Kalender-Sync fehlgeschlagen: {exc}") from exc

        return "calendar_event", event.id, title, f"Kalendereintrag #{event.id} angelegt: {title}"

    if action.action == "create_reminder":
        title = _required(action.title, field="Erinnerungstitel", max_length=200)
        reminder = Reminder(
            title=title,
            message=_optional(action.message, max_length=5000) or _optional(action.description, max_length=5000),
            due_at=_parse_dt(action.due_at, field="Erinnerungszeit"),
            repeat_rule=action.repeat_rule,
            status="pending",
            project_id=current_project.id if current_project is not None else None,
        )
        db.add(reminder)
        db.flush()
        return "reminder", reminder.id, title, f"Erinnerung #{reminder.id} angelegt: {title}"

    if action.action == "create_idea":
        original_text = _required(
            action.original_text or action.description or action.content,
            field="Ideentext",
            max_length=10000,
        )
        title = _optional(action.title, max_length=200) or original_text.splitlines()[0][:120]
        idea = Idea(
            title=title,
            original_text=original_text,
            status="inbox",
            source="web",
        )
        db.add(idea)
        db.flush()
        return "idea", idea.id, title, f"Idee #{idea.id} in der Inbox angelegt: {title}"

    if action.action == "create_project":
        title = _required(action.title, field="Projekttitel", max_length=200)
        project = Project(
            title=title,
            description=_optional(action.description),
            goal=_optional(action.goal),
            status="planning",
        )
        db.add(project)
        db.flush()
        return "project", project.id, title, f"Projekt #{project.id} angelegt: {title}"

    raise ProjectActionError(f"Nicht unterstuetzte Aktion: {action.action}")


def execute_project_actions(
    db: Session,
    current_project: Project | None,
    request_text: str,
    actions: list[ProjectActionSpec],
) -> list[ProjectActionResultRead]:
    if not actions:
        return []

    project_id = current_project.id if current_project is not None else None
    fingerprint = _fingerprint(project_id, request_text, actions)
    existing = list(
        db.scalars(
            select(AssistantActionLog)
            .where(AssistantActionLog.request_fingerprint == fingerprint)
            .order_by(AssistantActionLog.action_index)
        ).all()
    )
    if len(existing) == len(actions):
        return [_result_from_log(log, duplicate=True) for log in existing]

    by_index = {log.action_index: log for log in existing}
    results: list[ProjectActionResultRead] = []

    for index, action in enumerate(actions):
        if index in by_index:
            results.append(_result_from_log(by_index[index], duplicate=True))
            continue

        payload = action.model_dump(mode="json")
        try:
            entity_type, entity_id, title, message = _execute_one(
                db,
                current_project,
                action,
            )
            log = AssistantActionLog(
                project_id=project_id,
                request_fingerprint=fingerprint,
                action_index=index,
                action_type=action.action,
                entity_type=entity_type,
                entity_id=entity_id,
                title=title,
                status="created",
                payload=payload,
                result_message=message,
                request_text=request_text,
            )
            db.add(log)
            results.append(
                ProjectActionResultRead(
                    action=action.action,
                    status="created",
                    entity_type=entity_type,
                    entity_id=entity_id,
                    title=title,
                    message=message,
                    url=_entity_url(entity_type, entity_id, project_id),
                )
            )
        except ProjectActionError as exc:
            title = (action.title or action.action)[:300]
            message = f"Aktion nicht ausgefuehrt: {exc}"
            db.add(
                AssistantActionLog(
                    project_id=project_id,
                    request_fingerprint=fingerprint,
                    action_index=index,
                    action_type=action.action,
                    entity_type=None,
                    entity_id=None,
                    title=title,
                    status="failed",
                    payload=payload,
                    result_message=message,
                    request_text=request_text,
                )
            )
            results.append(
                ProjectActionResultRead(
                    action=action.action,
                    status="failed",
                    title=title,
                    message=message,
                )
            )

    if current_project is not None:
        current_project.updated_at = datetime.now(timezone.utc)
    db.commit()
    return results


def format_action_results(results: list[ProjectActionResultRead]) -> str:
    if not results:
        return ""
    created = [item for item in results if item.status in {"created", "already_done"}]
    failed = [item for item in results if item.status == "failed"]
    lines: list[str] = []
    if created:
        lines.append("Erledigt.")
        for item in created:
            prefix = "- Schon vorhanden:" if item.status == "already_done" else "-"
            lines.append(f"{prefix} {item.message}")
    if failed:
        if lines:
            lines.append("")
        lines.append("Nicht alles konnte ausgefuehrt werden:")
        lines.extend(f"- {item.message}" for item in failed)
    return "\n".join(lines)
