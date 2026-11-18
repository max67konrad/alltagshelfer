from __future__ import annotations

import os

from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth import require_auth, require_user
from app.database import get_db
from app.models import (
    CalendarEvent,
    CalendarIntegration,
    CalendarPreference,
    ExternalCalendar,
    DayPlan,
    Project,
    ProjectTask,
    Reminder,
)
from app.schemas import (
    CalendarDayRead,
    CalendarEventCreate,
    CalendarEventRead,
    CalendarEventUpdate,
    CalendarIntegrationCreate,
    CalendarIntegrationRead,
    CalendarIntegrationUpdate,
    CalendarPreferenceRead,
    CalendarPreferenceUpdate,
    CalendarSyncRead,
    ExternalCalendarRead,
    ExternalCalendarUpdate,
    DayPlanItemRead,
    DayPlanRead,
    DayPlanRequest,
    GlobalTaskRead,
)
from app.services.ai import AIServiceError, generate_day_plan
from app.services.calendar_sync import (
    CalendarSyncError,
    CalendarSyncConflict,
    ICLOUD_SERVER_URL,
    discover_calendars,
    disconnect_integration,
    encrypt_secret,
    push_new_event,
    sync_integration,
    update_remote_event,
    delete_remote_event,
)


router = APIRouter(
    prefix="/calendar",
    tags=["calendar"],
    dependencies=[Depends(require_auth)],
)

DbSession = Annotated[Session, Depends(get_db)]


def _get_pref(db: Session) -> CalendarPreference:
    pref = db.scalar(select(CalendarPreference).order_by(CalendarPreference.id).limit(1))
    if pref is None:
        pref = CalendarPreference(
            timezone="Europe/Berlin",
            day_start="08:00",
            day_end="22:00",
            default_focus_minutes=60,
        )
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


def _tz(pref: CalendarPreference) -> ZoneInfo:
    try:
        return ZoneInfo(pref.timezone)
    except ZoneInfoNotFoundError:
        return ZoneInfo("Europe/Berlin")


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _parse_date_key(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid date") from exc


def _parse_hhmm(value: str) -> tuple[int, int]:
    try:
        hour_text, minute_text = value.split(":", 1)
        hour = int(hour_text)
        minute = int(minute_text)
        if not 0 <= hour <= 23 or not 0 <= minute <= 59:
            raise ValueError
        return hour, minute
    except (ValueError, AttributeError) as exc:
        raise HTTPException(status_code=422, detail=f"Invalid time: {value}") from exc


def _minutes(value: str) -> int:
    hour, minute = _parse_hhmm(value)
    return hour * 60 + minute


def _date_bounds(pref: CalendarPreference, date_key: str) -> tuple[datetime, datetime]:
    target = _parse_date_key(date_key)
    tz = _tz(pref)
    start = datetime.combine(target, time.min, tzinfo=tz)
    end = start + timedelta(days=1)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def _work_bounds(pref: CalendarPreference, date_key: str) -> tuple[datetime, datetime]:
    target = _parse_date_key(date_key)
    tz = _tz(pref)
    sh, sm = _parse_hhmm(pref.day_start)
    eh, em = _parse_hhmm(pref.day_end)
    start = datetime(target.year, target.month, target.day, sh, sm, tzinfo=tz)
    end = datetime(target.year, target.month, target.day, eh, em, tzinfo=tz)
    if end <= start:
        raise HTTPException(status_code=422, detail="day_end must be after day_start")
    return start, end


def _validate_links(
    db: Session,
    *,
    project_id: int | None,
    task_id: int | None,
) -> tuple[Project | None, ProjectTask | None]:
    project = db.get(Project, project_id) if project_id is not None else None
    if project_id is not None and project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    task = db.get(ProjectTask, task_id) if task_id is not None else None
    if task_id is not None and task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    if task is not None:
        if project is not None and task.project_id != project.id:
            raise HTTPException(status_code=422, detail="Task does not belong to project")
        if project is None:
            project = task.project

    return project, task


def _event_read(db: Session, event: CalendarEvent) -> CalendarEventRead:
    project = db.get(Project, event.project_id) if event.project_id else None
    task = db.get(ProjectTask, event.task_id) if event.task_id else None
    external_calendar = (
        db.get(ExternalCalendar, event.external_calendar_id)
        if event.external_calendar_id
        else None
    )
    return CalendarEventRead(
        id=event.id,
        title=event.title,
        description=event.description,
        start_at=event.start_at,
        end_at=event.end_at,
        all_day=event.all_day,
        location=event.location,
        source=event.source,
        external_id=event.external_id,
        integration_id=event.integration_id,
        external_calendar_id=event.external_calendar_id,
        external_calendar_name=external_calendar.name if external_calendar else None,
        read_only=event.read_only,
        project_id=event.project_id,
        project_title=project.title if project else None,
        task_id=event.task_id,
        task_title=task.title if task else None,
        created_at=event.created_at,
        updated_at=event.updated_at,
    )


def _task_read(task: ProjectTask) -> GlobalTaskRead:
    return GlobalTaskRead(
        id=task.id,
        project_id=task.project_id,
        project_title=task.project.title,
        milestone_id=task.milestone_id,
        milestone_title=task.milestone.title if task.milestone else None,
        title=task.title,
        description=task.description,
        status=task.status,
        priority=task.priority,
        due_date=task.due_date,
        completed_at=task.completed_at,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


def _day_tasks(db: Session, day_end_utc: datetime) -> list[ProjectTask]:
    statement = select(ProjectTask).where(
        ProjectTask.status != "done",
        ProjectTask.status != "archived",
    )
    if os.getenv("FEATURE_LEGACY_ENABLED", "false").lower() not in {"true", "1", "yes"}:
        from app.services.daily import INBOX_PROJECT_TITLE
        statement = statement.join(Project).where(Project.title == INBOX_PROJECT_TITLE)
    tasks = db.scalars(statement.order_by(
        ProjectTask.due_date.asc().nullslast(), ProjectTask.id.desc(),
    )).all()

    priority_rank = {"high": 0, "normal": 1, "low": 2}

    def rank(task: ProjectTask) -> tuple[int, int, float, int]:
        due = _aware(task.due_date) if task.due_date else None
        urgent = 0 if due is not None and due < day_end_utc else 1
        doing = 0 if task.status == "doing" else 1
        due_ts = due.timestamp() if due else 9_999_999_999.0
        return (
            urgent,
            doing,
            priority_rank.get(task.priority, 1),
            int(due_ts),
        )

    tasks.sort(key=rank)
    return tasks[:30]


def _busy_intervals(
    events: list[CalendarEvent],
    tz: ZoneInfo,
    date_key: str,
) -> list[tuple[int, int]]:
    target = _parse_date_key(date_key)
    intervals: list[tuple[int, int]] = []
    for event in events:
        if event.all_day:
            continue
        start_local = _aware(event.start_at).astimezone(tz)
        end_local = _aware(event.end_at).astimezone(tz)
        if start_local.date() > target or end_local.date() < target:
            continue
        start_min = 0 if start_local.date() < target else start_local.hour * 60 + start_local.minute
        end_min = 24 * 60 if end_local.date() > target else end_local.hour * 60 + end_local.minute
        intervals.append((start_min, end_min))
    return sorted(intervals)


def _overlaps(start: int, end: int, intervals: list[tuple[int, int]]) -> bool:
    return any(start < busy_end and end > busy_start for busy_start, busy_end in intervals)


def _sanitize_ai_items(
    raw_items: list[object],
    *,
    pref: CalendarPreference,
    events: list[CalendarEvent],
    tasks: list[ProjectTask],
    projects: dict[int, Project],
    date_key: str,
) -> list[dict[str, object]]:
    start_limit = _minutes(pref.day_start)
    end_limit = _minutes(pref.day_end)
    fixed = _busy_intervals(events, _tz(pref), date_key)
    accepted: list[tuple[int, int]] = []
    task_ids = {task.id for task in tasks}
    project_ids = set(projects)
    result: list[dict[str, object]] = []

    for raw in raw_items:
        data = raw.model_dump() if hasattr(raw, "model_dump") else dict(raw)  # type: ignore[arg-type]
        try:
            start = _minutes(str(data.get("start", "")))
            end = _minutes(str(data.get("end", "")))
        except HTTPException:
            continue

        kind = str(data.get("kind", "focus"))
        if start < start_limit or end > end_limit or end <= start:
            continue
        if kind != "note" and (_overlaps(start, end, fixed) or _overlaps(start, end, accepted)):
            continue

        task_id = data.get("task_id")
        if not isinstance(task_id, int) or task_id not in task_ids:
            task_id = None

        project_id = data.get("project_id")
        if not isinstance(project_id, int) or project_id not in project_ids:
            project_id = None
        if task_id is not None:
            task = next((item for item in tasks if item.id == task_id), None)
            if task is not None:
                project_id = task.project_id

        item = {
            "start": f"{start // 60:02d}:{start % 60:02d}",
            "end": f"{end // 60:02d}:{end % 60:02d}",
            "title": str(data.get("title") or "Fokusblock")[:300],
            "kind": kind if kind in {"task", "focus", "break", "note"} else "focus",
            "reason": str(data.get("reason") or "Sinnvoller Block fuer den Tag")[:1000],
            "task_id": task_id,
            "project_id": project_id,
        }
        result.append(item)
        if kind != "note":
            accepted.append((start, end))

    result.sort(key=lambda item: str(item["start"]))
    return result


def _fallback_plan(
    *,
    pref: CalendarPreference,
    events: list[CalendarEvent],
    tasks: list[ProjectTask],
    date_key: str,
) -> tuple[str, list[dict[str, object]]]:
    start_limit = _minutes(pref.day_start)
    end_limit = _minutes(pref.day_end)
    busy = _busy_intervals(events, _tz(pref), date_key)
    focus = max(30, min(pref.default_focus_minutes, 120))
    result: list[dict[str, object]] = []
    cursor = start_limit

    for task in tasks[:8]:
        duration = focus
        placed = False
        while cursor + duration <= end_limit:
            overlap = next(
                ((a, b) for a, b in busy if cursor < b and cursor + duration > a),
                None,
            )
            if overlap is not None:
                cursor = max(cursor, overlap[1])
                continue
            result.append({
                "start": f"{cursor // 60:02d}:{cursor % 60:02d}",
                "end": f"{(cursor + duration) // 60:02d}:{(cursor + duration) % 60:02d}",
                "title": task.title,
                "kind": "task",
                "reason": "Offene Aufgabe passend zu Prioritaet und Faelligkeit.",
                "task_id": task.id,
                "project_id": task.project_id,
            })
            busy.append((cursor, cursor + duration))
            busy.sort()
            cursor += duration + 15
            placed = True
            break
        if not placed:
            break

    if not result:
        return (
            "Der Tag ist bereits stark belegt oder es gibt keine passenden offenen Aufgaben. Plane bewusst Puffer ein.",
            [],
        )
    return (
        f"Fallback-Plan mit {len(result)} realistischen Fokusbloecken. Du kannst ihn vor dem Uebernehmen noch pruefen.",
        result,
    )


def _plan_read(plan: DayPlan) -> DayPlanRead:
    return DayPlanRead(
        id=plan.id,
        date_key=plan.date_key,
        summary=plan.summary,
        items=[DayPlanItemRead.model_validate(item) for item in (plan.items or [])],
        created_at=plan.created_at,
        updated_at=plan.updated_at,
    )


@router.get("/integrations", response_model=list[CalendarIntegrationRead])
def list_integrations(db: DbSession):
    return db.scalars(
        select(CalendarIntegration).order_by(CalendarIntegration.id.asc())
    ).all()


@router.get("/external-calendars", response_model=list[ExternalCalendarRead])
def list_external_calendars(db: DbSession):
    return db.scalars(
        select(ExternalCalendar).order_by(ExternalCalendar.integration_id, ExternalCalendar.name)
    ).all()


@router.post(
    "/integrations/icloud",
    response_model=CalendarIntegrationRead,
    status_code=status.HTTP_201_CREATED,
)
def connect_icloud(
    payload: CalendarIntegrationCreate,
    db: DbSession,
    _user=Depends(require_user),
):
    # Test credentials before anything is persisted. Passwords are never returned by the API.
    try:
        discover_calendars(
            provider="apple",
            server_url=ICLOUD_SERVER_URL,
            username=payload.username.strip(),
            password=payload.password,
        )
    except CalendarSyncError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    integration = db.scalar(
        select(CalendarIntegration).where(CalendarIntegration.provider == "apple")
    )
    if integration is not None and integration.username != payload.username.strip():
        disconnect_integration(db, integration)
        integration = None

    if integration is None:
        integration = CalendarIntegration(
            provider="apple",
            label=payload.label.strip(),
            server_url=ICLOUD_SERVER_URL,
            username=payload.username.strip(),
            secret_encrypted=encrypt_secret(payload.password),
            enabled=True,
            sync_interval_minutes=5,
            lookback_days=30,
            lookahead_days=365,
        )
        db.add(integration)
    else:
        integration.label = payload.label.strip()
        integration.username = payload.username.strip()
        integration.secret_encrypted = encrypt_secret(payload.password)
        integration.server_url = ICLOUD_SERVER_URL
        integration.enabled = True
        integration.last_error = None
    db.commit()
    db.refresh(integration)

    try:
        sync_integration(db, integration)
    except CalendarSyncError as exc:
        # Credentials were valid during discovery, so keep the integration and surface the sync issue.
        integration.last_error = str(exc)
        db.commit()
    db.refresh(integration)
    return integration


@router.patch(
    "/integrations/{integration_id}",
    response_model=CalendarIntegrationRead,
)
def update_integration(
    integration_id: int,
    payload: CalendarIntegrationUpdate,
    db: DbSession,
    _user=Depends(require_user),
):
    integration = db.get(CalendarIntegration, integration_id)
    if integration is None:
        raise HTTPException(status_code=404, detail="Calendar integration not found")
    data = payload.model_dump(exclude_unset=True)
    if "label" in data and data["label"] is not None:
        data["label"] = data["label"].strip()
    for field, value in data.items():
        setattr(integration, field, value)
    db.commit()
    db.refresh(integration)
    return integration


@router.post(
    "/integrations/{integration_id}/sync",
    response_model=CalendarSyncRead,
)
def sync_calendar_integration(integration_id: int, db: DbSession):
    integration = db.get(CalendarIntegration, integration_id)
    if integration is None:
        raise HTTPException(status_code=404, detail="Calendar integration not found")
    try:
        result = sync_integration(db, integration)
    except CalendarSyncError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return CalendarSyncRead(**result.__dict__)


@router.delete("/integrations/{integration_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_integration(
    integration_id: int,
    db: DbSession,
    _user=Depends(require_user),
):
    integration = db.get(CalendarIntegration, integration_id)
    if integration is None:
        raise HTTPException(status_code=404, detail="Calendar integration not found")
    disconnect_integration(db, integration)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch(
    "/external-calendars/{calendar_id}",
    response_model=ExternalCalendarRead,
)
def update_external_calendar(
    calendar_id: int,
    payload: ExternalCalendarUpdate,
    db: DbSession,
    _user=Depends(require_user),
):
    calendar = db.get(ExternalCalendar, calendar_id)
    if calendar is None:
        raise HTTPException(status_code=404, detail="External calendar not found")
    data = payload.model_dump(exclude_unset=True)
    if "enabled" in data:
        calendar.enabled = bool(data["enabled"])
    if data.get("is_default_target") is True:
        if not calendar.writable:
            raise HTTPException(status_code=422, detail="Dieser iCloud-Kalender ist nicht beschreibbar.")
        others = db.scalars(select(ExternalCalendar)).all()
        for other in others:
            other.is_default_target = other.id == calendar.id
        calendar.enabled = True
        pref = _get_pref(db)
        pref.default_external_calendar_id = calendar.id
    elif data.get("is_default_target") is False and calendar.is_default_target:
        calendar.is_default_target = False
        pref = _get_pref(db)
        if pref.default_external_calendar_id == calendar.id:
            pref.default_external_calendar_id = None
    db.commit()
    db.refresh(calendar)
    return calendar


@router.get("/preferences", response_model=CalendarPreferenceRead)
def get_preferences(db: DbSession):
    return _get_pref(db)


@router.patch("/preferences", response_model=CalendarPreferenceRead)
def update_preferences(payload: CalendarPreferenceUpdate, db: DbSession):
    pref = _get_pref(db)
    data = payload.model_dump(exclude_unset=True)
    if "timezone" in data:
        try:
            ZoneInfo(data["timezone"])
        except ZoneInfoNotFoundError as exc:
            raise HTTPException(status_code=422, detail="Unknown timezone") from exc
    if "default_external_calendar_id" in data:
        target_id = data["default_external_calendar_id"]
        if target_id is not None:
            target = db.get(ExternalCalendar, target_id)
            if target is None or not target.enabled or not target.writable:
                raise HTTPException(status_code=422, detail="External calendar not available")
            for item in db.scalars(select(ExternalCalendar)).all():
                item.is_default_target = item.id == target.id
        else:
            for item in db.scalars(select(ExternalCalendar)).all():
                item.is_default_target = False
    for field, value in data.items():
        setattr(pref, field, value)
    if _minutes(pref.day_end) <= _minutes(pref.day_start):
        raise HTTPException(status_code=422, detail="Tagesende muss nach Tagesstart liegen")
    db.commit()
    db.refresh(pref)
    return pref


@router.get("/events", response_model=list[CalendarEventRead])
def list_events(
    db: DbSession,
    start: datetime | None = Query(default=None),
    end: datetime | None = Query(default=None),
):
    now = datetime.now(timezone.utc)
    range_start = _aware(start) if start else now - timedelta(days=7)
    range_end = _aware(end) if end else now + timedelta(days=30)
    if range_end <= range_start:
        raise HTTPException(status_code=422, detail="end must be after start")
    # An intentionally disabled iCloud calendar must not keep showing its
    # previously synced events in the dashboard. Keep records in the database.
    events = db.scalars(
        select(CalendarEvent)
        .outerjoin(ExternalCalendar, ExternalCalendar.id == CalendarEvent.external_calendar_id)
        .outerjoin(CalendarIntegration, CalendarIntegration.id == CalendarEvent.integration_id)
        .where(
            CalendarEvent.start_at < range_end,
            CalendarEvent.end_at > range_start,
            or_(CalendarEvent.external_calendar_id.is_(None), ExternalCalendar.enabled.is_(True)),
            or_(CalendarEvent.integration_id.is_(None), CalendarIntegration.enabled.is_(True)),
        )
        .order_by(CalendarEvent.start_at.asc(), CalendarEvent.id.asc())
    ).all()
    return [_event_read(db, event) for event in events]


@router.post("/events", response_model=CalendarEventRead, status_code=status.HTTP_201_CREATED)
def create_event(payload: CalendarEventCreate, db: DbSession):
    start_at = _aware(payload.start_at)
    end_at = _aware(payload.end_at)
    if end_at <= start_at:
        raise HTTPException(status_code=422, detail="Terminende muss nach dem Start liegen")
    project, task = _validate_links(db, project_id=payload.project_id, task_id=payload.task_id)
    external_calendar = None
    if payload.external_calendar_id is not None:
        external_calendar = db.get(ExternalCalendar, payload.external_calendar_id)
        if external_calendar is None or not external_calendar.enabled or not external_calendar.writable:
            raise HTTPException(status_code=422, detail="iCloud-Kalender nicht verfuegbar oder schreibgeschuetzt.")
    event = CalendarEvent(
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description and payload.description.strip() else None,
        start_at=start_at,
        end_at=end_at,
        all_day=payload.all_day,
        location=payload.location.strip() if payload.location and payload.location.strip() else None,
        source="manual",
        project_id=project.id if project else None,
        task_id=task.id if task else None,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    if external_calendar is not None:
        try:
            push_new_event(db, event, external_calendar)
        except CalendarSyncError as exc:
            db.delete(event)
            db.commit()
            raise HTTPException(status_code=502, detail=str(exc)) from exc
    return _event_read(db, event)


@router.patch("/events/{event_id}", response_model=CalendarEventRead)
def update_event(event_id: int, payload: CalendarEventUpdate, db: DbSession):
    event = db.get(CalendarEvent, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Calendar event not found")
    if event.read_only:
        raise HTTPException(
            status_code=409,
            detail="Dieser iCloud-Termin ist schreibgeschuetzt. Bearbeite ihn in Apple Kalender.",
        )
    expected_remote = {
        "title": event.title,
        "description": event.description,
        "start_at": event.start_at,
        "end_at": event.end_at,
        "all_day": event.all_day,
        "location": event.location,
    }
    data = payload.model_dump(exclude_unset=True)
    project_id = data.get("project_id", event.project_id)
    task_id = data.get("task_id", event.task_id)
    project, task = _validate_links(db, project_id=project_id, task_id=task_id)
    if "title" in data:
        data["title"] = data["title"].strip()
    for field in ("description", "location"):
        if field in data and isinstance(data[field], str):
            data[field] = data[field].strip() or None
    if "start_at" in data:
        data["start_at"] = _aware(data["start_at"])
    if "end_at" in data:
        data["end_at"] = _aware(data["end_at"])
    data["project_id"] = project.id if project else None
    data["task_id"] = task.id if task else None
    candidate_start = data.get("start_at", event.start_at)
    candidate_end = data.get("end_at", event.end_at)
    if _aware(candidate_end) <= _aware(candidate_start):
        raise HTTPException(status_code=422, detail="Terminende muss nach dem Start liegen")
    for field, value in data.items():
        setattr(event, field, value)
    try:
        if event.external_calendar_id is not None:
            db.flush()
            update_remote_event(db, event, expected=expected_remote)
        db.commit()
    except CalendarSyncConflict as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except CalendarSyncError as exc:
        db.rollback()
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    db.refresh(event)
    return _event_read(db, event)


@router.delete("/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(event_id: int, db: DbSession):
    event = db.get(CalendarEvent, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Calendar event not found")
    if event.read_only:
        raise HTTPException(
            status_code=409,
            detail="Dieser iCloud-Termin ist schreibgeschuetzt. Loesche ihn in Apple Kalender.",
        )
    try:
        if event.external_calendar_id is not None:
            delete_remote_event(db, event)
        db.delete(event)
        db.commit()
    except CalendarSyncConflict as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except CalendarSyncError as exc:
        db.rollback()
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/day/{date_key}", response_model=CalendarDayRead)
def get_day(date_key: str, db: DbSession):
    pref = _get_pref(db)
    start_utc, end_utc = _date_bounds(pref, date_key)
    events = db.scalars(
        select(CalendarEvent)
        .where(CalendarEvent.start_at < end_utc, CalendarEvent.end_at > start_utc)
        .order_by(CalendarEvent.start_at.asc())
    ).all()
    tasks = _day_tasks(db, end_utc)
    reminders = db.scalars(
        select(Reminder)
        .where(
            Reminder.status == "pending",
            Reminder.due_at >= start_utc,
            Reminder.due_at < end_utc,
        )
        .order_by(Reminder.due_at.asc())
    ).all()
    plan = db.scalar(select(DayPlan).where(DayPlan.date_key == date_key))
    return CalendarDayRead(
        date_key=date_key,
        events=[_event_read(db, event) for event in events],
        tasks=[_task_read(task) for task in tasks],
        reminders=reminders,
        plan=_plan_read(plan) if plan else None,
    )


@router.post("/plan", response_model=DayPlanRead)
def create_day_plan(payload: DayPlanRequest, db: DbSession):
    pref = _get_pref(db)
    start_utc, end_utc = _date_bounds(pref, payload.date_key)
    work_start, work_end = _work_bounds(pref, payload.date_key)
    tz = _tz(pref)
    events = db.scalars(
        select(CalendarEvent)
        .where(CalendarEvent.start_at < end_utc, CalendarEvent.end_at > start_utc)
        .order_by(CalendarEvent.start_at.asc())
    ).all()
    tasks = _day_tasks(db, end_utc)
    reminders = db.scalars(
        select(Reminder)
        .where(
            Reminder.status == "pending",
            Reminder.due_at >= start_utc,
            Reminder.due_at < end_utc,
        )
        .order_by(Reminder.due_at.asc())
    ).all()
    projects = {
        project.id: project
        for project in db.scalars(
            select(Project).where(Project.status.in_(["planning", "active"]))
        ).all()
    }

    event_lines: list[str] = []
    for event in events:
        start_local = _aware(event.start_at).astimezone(tz)
        end_local = _aware(event.end_at).astimezone(tz)
        if event.all_day:
            event_lines.append(f"- GANZTAEGIG: {event.title}")
        else:
            event_lines.append(
                f"- {start_local:%H:%M}-{end_local:%H:%M}: {event.title}"
                + (f" ({event.location})" if event.location else "")
            )

    now_utc = datetime.now(timezone.utc)
    task_lines: list[str] = []
    for task in tasks:
        due_text = "ohne Termin"
        if task.due_date:
            due = _aware(task.due_date)
            if due < now_utc:
                due_text = "UEBERFAELLIG"
            else:
                due_text = due.astimezone(tz).strftime("faellig %d.%m. %H:%M")
        task_lines.append(
            f"- Task-ID {task.id}; Projekt-ID {task.project_id}; {task.title}; "
            f"Status {task.status}; Prioritaet {task.priority}; {due_text}"
        )

    reminder_lines = [
        f"- {_aware(item.due_at).astimezone(tz):%H:%M}: {item.title}"
        for item in reminders
    ]

    context = "\n".join([
        f"DATUM: {payload.date_key}",
        f"PLANBARE ZEIT: {work_start:%H:%M} bis {work_end:%H:%M}",
        f"STANDARD-FOKUSBLOCK: {pref.default_focus_minutes} Minuten",
        "",
        "FESTE KALENDERTERMINE:",
        *(event_lines or ["- keine"]),
        "",
        "OFFENE AUFGABEN:",
        *(task_lines or ["- keine"]),
        "",
        "ERINNERUNGEN:",
        *(reminder_lines or ["- keine"]),
        "",
        "ZUSAETZLICHER WUNSCH:",
        payload.instruction.strip() if payload.instruction else "- keiner",
    ])

    try:
        generated = generate_day_plan(context)
        items = _sanitize_ai_items(
            generated.items,
            pref=pref,
            events=events,
            tasks=tasks,
            projects=projects,
            date_key=payload.date_key,
        )
        summary = generated.summary.strip()
        if not items and tasks:
            summary, items = _fallback_plan(
                pref=pref,
                events=events,
                tasks=tasks,
                date_key=payload.date_key,
            )
    except AIServiceError:
        summary, items = _fallback_plan(
            pref=pref,
            events=events,
            tasks=tasks,
            date_key=payload.date_key,
        )

    plan = db.scalar(select(DayPlan).where(DayPlan.date_key == payload.date_key))
    if plan is None:
        plan = DayPlan(date_key=payload.date_key, summary=summary, items=items)
        db.add(plan)
    else:
        plan.summary = summary
        plan.items = items
        plan.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(plan)
    return _plan_read(plan)


@router.post("/plans/{plan_id}/apply", response_model=list[CalendarEventRead])
def apply_day_plan(plan_id: int, db: DbSession):
    plan = db.get(DayPlan, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Day plan not found")
    pref = _get_pref(db)
    target = _parse_date_key(plan.date_key)
    tz = _tz(pref)
    created: list[CalendarEvent] = []

    for index, item in enumerate(plan.items or []):
        if item.get("kind") not in {"task", "focus"}:
            continue
        external_id = f"dayplan:{plan.id}:{index}"
        existing = db.scalar(select(CalendarEvent).where(CalendarEvent.external_id == external_id))
        if existing is not None:
            created.append(existing)
            continue
        sh, sm = _parse_hhmm(str(item["start"]))
        eh, em = _parse_hhmm(str(item["end"]))
        start_local = datetime(target.year, target.month, target.day, sh, sm, tzinfo=tz)
        end_local = datetime(target.year, target.month, target.day, eh, em, tzinfo=tz)
        if end_local <= start_local:
            continue
        task_id = item.get("task_id") if isinstance(item.get("task_id"), int) else None
        project_id = item.get("project_id") if isinstance(item.get("project_id"), int) else None
        _, task = _validate_links(db, project_id=project_id, task_id=task_id)
        if task is not None:
            project_id = task.project_id
        event = CalendarEvent(
            title=f"Fokus: {str(item.get('title') or 'Aufgabe')}",
            description=str(item.get("reason") or "") or None,
            start_at=start_local.astimezone(timezone.utc),
            end_at=end_local.astimezone(timezone.utc),
            all_day=False,
            source="planner",
            external_id=external_id,
            project_id=project_id,
            task_id=task_id,
        )
        db.add(event)
        created.append(event)

    db.commit()
    for event in created:
        db.refresh(event)

    # Optional: push planner focus blocks to the configured external target calendar.
    # A failed external write never destroys the internal focus block.
    target = (
        db.get(ExternalCalendar, pref.default_external_calendar_id)
        if pref.default_external_calendar_id
        else None
    )
    if target is not None and target.enabled and target.writable:
        for event in created:
            if event.external_calendar_id is not None:
                continue
            try:
                push_new_event(db, event, target)
            except CalendarSyncError:
                db.rollback()
                # Reload to keep the internal event usable after a remote failure.
                db.refresh(event)

    return [_event_read(db, event) for event in created]
