from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    CalendarEvent,
    CalendarPreference,
    DayPlan,
    ProjectTask,
    Reminder,
)
from app.schemas import MemorySearchResult


WEEKDAYS = {
    "montag": 0,
    "dienstag": 1,
    "mittwoch": 2,
    "donnerstag": 3,
    "freitag": 4,
    "samstag": 5,
    "sonntag": 6,
}

DAYPARTS = {
    "morgenfrueh": (6 * 60, 9 * 60),
    "frueh": (6 * 60, 9 * 60),
    "vormittag": (8 * 60, 12 * 60),
    "mittag": (12 * 60, 14 * 60),
    "nachmittag": (14 * 60, 18 * 60),
    "abend": (18 * 60, 22 * 60),
}


@dataclass(slots=True)
class TemporalQuery:
    is_temporal: bool = False
    date_start: date | None = None
    date_end: date | None = None
    minute_start: int | None = None
    minute_end: int | None = None
    duration_minutes: int | None = None
    wants_availability: bool = False
    wants_next_event: bool = False
    wants_tasks: bool = False
    wants_reminders: bool = False
    wants_calendar: bool = False
    wants_plan: bool = False
    wants_overdue: bool = False


@dataclass(slots=True)
class StructuredMemoryContext:
    parsed: TemporalQuery
    sources: list[MemorySearchResult] = field(default_factory=list)
    answer: str | None = None
    facts: list[str] = field(default_factory=list)


def get_calendar_preference(db: Session) -> CalendarPreference:
    pref = db.scalar(
        select(CalendarPreference)
        .order_by(CalendarPreference.id)
        .limit(1)
    )
    if pref is None:
        pref = CalendarPreference(
            timezone="Europe/Berlin",
            day_start="08:00",
            day_end="22:00",
            default_focus_minutes=60,
        )
        db.add(pref)
        db.flush()
    return pref


def get_timezone(pref: CalendarPreference) -> ZoneInfo:
    try:
        return ZoneInfo(pref.timezone)
    except ZoneInfoNotFoundError:
        return ZoneInfo("Europe/Berlin")


def local_now(db: Session) -> datetime:
    pref = get_calendar_preference(db)
    return datetime.now(timezone.utc).astimezone(get_timezone(pref))


def _normalize(value: str) -> str:
    return (
        value.lower()
        .replace("ae", "a")
        .replace("oe", "o")
        .replace("ue", "u")
        .replace("\u00e4", "a")
        .replace("\u00f6", "o")
        .replace("\u00fc", "u")
        .replace("\u00df", "ss")
    )


def _parse_clock(value: str) -> int | None:
    match = re.fullmatch(r"\s*(\d{1,2})(?::(\d{2}))?\s*", value)
    if not match:
        return None
    hour = int(match.group(1))
    minute = int(match.group(2) or 0)
    if hour > 23 or minute > 59:
        return None
    return hour * 60 + minute


def _next_weekday(base: date, weekday: int, force_next: bool) -> date:
    delta = (weekday - base.weekday()) % 7
    if force_next and delta == 0:
        delta = 7
    return base + timedelta(days=delta)


def _parse_duration(text: str) -> int | None:
    word_hours = {
        "eine": 1,
        "einer": 1,
        "einem": 1,
        "zwei": 2,
        "drei": 3,
        "vier": 4,
    }
    match = re.search(
        r"\b(\d+(?:[\.,]\d+)?|eine|einer|einem|zwei|drei|vier)\s*stunden?\b",
        text,
    )
    if match:
        raw = match.group(1)
        if raw in word_hours:
            return word_hours[raw] * 60
        return max(15, int(float(raw.replace(",", ".")) * 60))

    match = re.search(r"\b(\d{1,3})\s*min(?:ute|uten)?\b", text)
    if match:
        return max(15, int(match.group(1)))

    if "halbe stunde" in text or "eine halbe stunde" in text:
        return 30
    return None


def parse_temporal_query(query: str, now_local: datetime) -> TemporalQuery:
    text = _normalize(query)
    result = TemporalQuery()
    today = now_local.date()

    temporal_words = (
        "heute", "morgen", "ubermorgen", "gestern", "woche", "uhr",
        "vormittag", "mittag", "nachmittag", "abend", "fruh",
        "termin", "kalender", "erinner", "fallig", "uberfallig",
        "zeit", "frei", "plan", "stunde", "minute",
        *WEEKDAYS.keys(),
    )
    result.is_temporal = any(word in text for word in temporal_words)

    iso_match = re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", text)
    dot_match = re.search(r"\b(\d{1,2})\.(\d{1,2})(?:\.(20\d{2}))?\.?\b", text)

    if iso_match:
        try:
            target = date(
                int(iso_match.group(1)),
                int(iso_match.group(2)),
                int(iso_match.group(3)),
            )
            result.date_start = target
            result.date_end = target
        except ValueError:
            pass
    elif dot_match:
        year = int(dot_match.group(3) or today.year)
        try:
            target = date(year, int(dot_match.group(2)), int(dot_match.group(1)))
            if dot_match.group(3) is None and target < today - timedelta(days=120):
                target = date(year + 1, target.month, target.day)
            result.date_start = target
            result.date_end = target
        except ValueError:
            pass
    elif "ubermorgen" in text:
        result.date_start = result.date_end = today + timedelta(days=2)
    elif "morgen" in text and "morgenfruh" not in text:
        result.date_start = result.date_end = today + timedelta(days=1)
    elif "gestern" in text:
        result.date_start = result.date_end = today - timedelta(days=1)
    elif "heute" in text:
        result.date_start = result.date_end = today
    elif "nachste woche" in text or "nachster woche" in text:
        monday = today - timedelta(days=today.weekday()) + timedelta(days=7)
        result.date_start = monday
        result.date_end = monday + timedelta(days=6)
    elif "diese woche" in text or "dieser woche" in text:
        monday = today - timedelta(days=today.weekday())
        result.date_start = monday
        result.date_end = monday + timedelta(days=6)
    else:
        for name, weekday in WEEKDAYS.items():
            if name in text:
                force_next = bool(re.search(rf"nachst\w*\s+{name}", text))
                target = _next_weekday(today, weekday, force_next)
                result.date_start = result.date_end = target
                break

    clock = r"(\d{1,2}(?::\d{2})?)"
    range_patterns = [
        rf"zwischen\s+{clock}\s*(?:uhr)?\s+und\s+{clock}\s*(?:uhr)?",
        rf"(?:von|ab)\s+{clock}\s*(?:uhr)?\s+(?:bis|-)\s+{clock}\s*(?:uhr)?",
        rf"\b{clock}\s*(?:uhr)?\s*(?:bis|-)\s*{clock}\s*uhr\b",
    ]
    for pattern in range_patterns:
        match = re.search(pattern, text)
        if not match:
            continue
        start = _parse_clock(match.group(1))
        end = _parse_clock(match.group(2))
        if start is not None and end is not None:
            result.minute_start = start
            result.minute_end = end
            if result.minute_end <= result.minute_start:
                result.minute_end += 24 * 60
            break

    if result.minute_start is None:
        single = re.search(rf"(?:um|gegen)\s+{clock}\s*uhr\b", text)
        if single:
            minute = _parse_clock(single.group(1))
            if minute is not None:
                result.minute_start = minute
                result.minute_end = minute + 60

    if result.minute_start is None:
        for label, bounds in DAYPARTS.items():
            if label in text:
                result.minute_start, result.minute_end = bounds
                break

    result.duration_minutes = _parse_duration(text)
    result.wants_availability = (
        ("frei" in text or "zeit" in text)
        and ("wann" in text or "habe ich" in text or "hab ich" in text or result.duration_minutes is not None)
    )
    result.wants_next_event = bool(
        re.search(r"nachst\w*\s+(?:termin|kalendereintrag)", text)
        or ("wann" in text and "termin" in text and "nachst" in text)
    )
    result.wants_tasks = any(word in text for word in ("aufgabe", "todo", "erledigen", "muss ich"))
    result.wants_reminders = "erinner" in text
    result.wants_calendar = any(word in text for word in ("termin", "kalender", "mach ich", "mache ich", "habe ich vor", "steht an"))
    result.wants_plan = "plan" in text
    result.wants_overdue = "uberfallig" in text

    if result.is_temporal and result.date_start is None and not result.wants_next_event:
        result.date_start = result.date_end = today

    if result.is_temporal and not any((
        result.wants_tasks,
        result.wants_reminders,
        result.wants_calendar,
        result.wants_plan,
        result.wants_availability,
        result.wants_next_event,
    )):
        result.wants_calendar = True
        result.wants_tasks = True
        result.wants_reminders = True

    return result


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _local_day_bounds(target: date, tz: ZoneInfo) -> tuple[datetime, datetime]:
    start = datetime.combine(target, time.min, tzinfo=tz)
    end = start + timedelta(days=1)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def _interval_bounds(target: date, start_minute: int, end_minute: int, tz: ZoneInfo) -> tuple[datetime, datetime]:
    start = datetime.combine(target, time.min, tzinfo=tz) + timedelta(minutes=start_minute)
    end = datetime.combine(target, time.min, tzinfo=tz) + timedelta(minutes=end_minute)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def _fmt_date(value: date) -> str:
    names = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
    return f"{names[value.weekday()]}, {value.strftime('%d.%m.%Y')}"


def _fmt_dt(value: datetime, tz: ZoneInfo) -> str:
    local = _aware(value).astimezone(tz)
    return f"{_fmt_date(local.date())} {local.strftime('%H:%M')}"


def _event_source(db: Session, event: CalendarEvent, tz: ZoneInfo, score: int = 100) -> MemorySearchResult:
    local_start = _aware(event.start_at).astimezone(tz)
    local_end = _aware(event.end_at).astimezone(tz)
    details = [
        f"Zeit: {local_start.strftime('%d.%m.%Y %H:%M')} - {local_end.strftime('%H:%M')}",
    ]
    if event.location:
        details.append(f"Ort: {event.location}")
    if event.description:
        details.append(event.description)
    if event.project_id:
        details.append(f"Projekt-ID: {event.project_id}")
    if event.task_id:
        details.append(f"Aufgaben-ID: {event.task_id}")
    return MemorySearchResult(
        kind="event",
        id=event.id,
        title=event.title,
        snippet=". ".join(details),
        path="/calendar",
        score=score,
    )


def _task_source(task: ProjectTask, tz: ZoneInfo, score: int = 100) -> MemorySearchResult:
    details = [f"Projekt: {task.project.title}", f"Status: {task.status}", f"Prioritaet: {task.priority}"]
    if task.due_date:
        details.append(f"Faellig: {_fmt_dt(task.due_date, tz)}")
    if task.description:
        details.append(task.description)
    return MemorySearchResult(
        kind="task",
        id=task.id,
        title=task.title,
        snippet=". ".join(details),
        path=f"/tasks?task={task.id}",
        score=score,
    )


def _reminder_source(reminder: Reminder, tz: ZoneInfo, score: int = 100) -> MemorySearchResult:
    details = [f"Faellig: {_fmt_dt(reminder.due_at, tz)}", f"Status: {reminder.status}"]
    if reminder.message:
        details.append(reminder.message)
    return MemorySearchResult(
        kind="reminder",
        id=reminder.id,
        title=reminder.title,
        snippet=". ".join(details),
        path="/reminders",
        score=score,
    )


def _plan_source(plan: DayPlan, score: int = 96) -> MemorySearchResult:
    lines = [plan.summary]
    for item in plan.items or []:
        lines.append(f"{item.get('start', '')}-{item.get('end', '')}: {item.get('title', '')}")
    return MemorySearchResult(
        kind="plan",
        id=plan.id,
        title=f"Tagesplan {plan.date_key}",
        snippet=". ".join(lines),
        path="/calendar",
        score=score,
    )


def _events_for_interval(db: Session, start_utc: datetime, end_utc: datetime) -> list[CalendarEvent]:
    return db.scalars(
        select(CalendarEvent)
        .where(CalendarEvent.start_at < end_utc, CalendarEvent.end_at > start_utc)
        .order_by(CalendarEvent.start_at.asc())
    ).all()


def _tasks_for_interval(db: Session, start_utc: datetime, end_utc: datetime, overdue: bool) -> list[ProjectTask]:
    query = select(ProjectTask).where(
            ProjectTask.status != "done",
            ProjectTask.status != "archived",
        )
    if overdue:
        query = query.where(ProjectTask.due_date.is_not(None), ProjectTask.due_date < start_utc)
    else:
        query = query.where(ProjectTask.due_date.is_not(None), ProjectTask.due_date >= start_utc, ProjectTask.due_date < end_utc)
    return db.scalars(query.order_by(ProjectTask.due_date.asc())).all()


def _reminders_for_interval(db: Session, start_utc: datetime, end_utc: datetime) -> list[Reminder]:
    return db.scalars(
        select(Reminder)
        .where(Reminder.status == "pending", Reminder.due_at >= start_utc, Reminder.due_at < end_utc)
        .order_by(Reminder.due_at.asc())
    ).all()


def _free_slots(
    db: Session,
    parsed: TemporalQuery,
    pref: CalendarPreference,
    tz: ZoneInfo,
    now_local: datetime,
) -> list[tuple[datetime, datetime]]:
    if parsed.date_start is None or parsed.date_end is None:
        return []

    duration = parsed.duration_minutes or 60
    day_start_h, day_start_m = [int(part) for part in pref.day_start.split(":", 1)]
    day_end_h, day_end_m = [int(part) for part in pref.day_end.split(":", 1)]
    results: list[tuple[datetime, datetime]] = []

    current_date = parsed.date_start
    while current_date <= parsed.date_end and len(results) < 8:
        start_minute = parsed.minute_start if parsed.minute_start is not None else day_start_h * 60 + day_start_m
        end_minute = parsed.minute_end if parsed.minute_end is not None else day_end_h * 60 + day_end_m
        if end_minute > 24 * 60:
            end_minute = 24 * 60

        local_start = datetime.combine(current_date, time.min, tzinfo=tz) + timedelta(minutes=start_minute)
        local_end = datetime.combine(current_date, time.min, tzinfo=tz) + timedelta(minutes=end_minute)
        if current_date == now_local.date() and local_start < now_local:
            rounded = now_local.replace(second=0, microsecond=0)
            minute = ((rounded.minute + 14) // 15) * 15
            rounded = rounded.replace(minute=0) + timedelta(minutes=minute)
            local_start = max(local_start, rounded)

        if local_end > local_start:
            events = _events_for_interval(
                db,
                local_start.astimezone(timezone.utc),
                local_end.astimezone(timezone.utc),
            )
            busy: list[tuple[datetime, datetime]] = []
            for event in events:
                if event.all_day:
                    busy.append((local_start, local_end))
                    continue
                busy.append((
                    max(local_start, _aware(event.start_at).astimezone(tz)),
                    min(local_end, _aware(event.end_at).astimezone(tz)),
                ))
            busy.sort()

            cursor = local_start
            for busy_start, busy_end in busy:
                if busy_start - cursor >= timedelta(minutes=duration):
                    results.append((cursor, busy_start))
                    if len(results) >= 8:
                        break
                cursor = max(cursor, busy_end)
            if len(results) < 8 and local_end - cursor >= timedelta(minutes=duration):
                results.append((cursor, local_end))

        current_date += timedelta(days=1)

    return results


def structured_memory_context(db: Session, query: str) -> StructuredMemoryContext:
    pref = get_calendar_preference(db)
    tz = get_timezone(pref)
    now = datetime.now(timezone.utc).astimezone(tz)
    parsed = parse_temporal_query(query, now)
    context = StructuredMemoryContext(parsed=parsed)
    if not parsed.is_temporal:
        return context

    if parsed.wants_next_event:
        event = db.scalar(
            select(CalendarEvent)
            .where(CalendarEvent.end_at > now.astimezone(timezone.utc))
            .order_by(CalendarEvent.start_at.asc())
            .limit(1)
        )
        if event is None:
            context.answer = "Ich finde keinen kommenden Kalendereintrag."
            return context
        source = _event_source(db, event, tz)
        context.sources.append(source)
        local_start = _aware(event.start_at).astimezone(tz)
        answer = f"Dein naechster Termin ist {event.title} am {_fmt_date(local_start.date())} um {local_start.strftime('%H:%M')} Uhr [1]."
        if event.location:
            answer += f" Ort: {event.location}."
        context.answer = answer
        return context

    if parsed.wants_availability:
        slots = _free_slots(db, parsed, pref, tz, now)
        if parsed.duration_minutes:
            if not slots:
                context.answer = "Ich finde im angefragten Zeitraum kein freies Zeitfenster mit der gewuenschten Dauer."
                return context
            duration = parsed.duration_minutes
            lines = []
            for start, end in slots[:5]:
                usable_end = min(end, start + timedelta(minutes=duration))
                lines.append(f"- {_fmt_date(start.date())}: {start.strftime('%H:%M')} - {usable_end.strftime('%H:%M')} Uhr")
            context.answer = "Moegliche freie Zeitfenster:\n" + "\n".join(lines)
            return context

    if parsed.date_start is None:
        return context

    date_end = parsed.date_end or parsed.date_start
    day = parsed.date_start
    event_sources: list[MemorySearchResult] = []
    task_sources: list[MemorySearchResult] = []
    reminder_sources: list[MemorySearchResult] = []
    plan_sources: list[MemorySearchResult] = []

    while day <= date_end:
        if parsed.minute_start is not None and parsed.minute_end is not None and parsed.date_start == date_end:
            start_utc, end_utc = _interval_bounds(day, parsed.minute_start, parsed.minute_end, tz)
        else:
            start_utc, end_utc = _local_day_bounds(day, tz)

        if parsed.wants_calendar or parsed.wants_availability or not any((parsed.wants_tasks, parsed.wants_reminders, parsed.wants_plan)):
            for event in _events_for_interval(db, start_utc, end_utc):
                event_sources.append(_event_source(db, event, tz))

        if parsed.wants_tasks or not any((parsed.wants_calendar, parsed.wants_reminders, parsed.wants_plan)):
            for task in _tasks_for_interval(db, start_utc, end_utc, parsed.wants_overdue):
                task_sources.append(_task_source(task, tz))

        if parsed.wants_reminders or not any((parsed.wants_calendar, parsed.wants_tasks, parsed.wants_plan)):
            for reminder in _reminders_for_interval(db, start_utc, end_utc):
                reminder_sources.append(_reminder_source(reminder, tz))

        if parsed.wants_plan or (
            "was" in _normalize(query)
            and "mach" in _normalize(query)
            and parsed.minute_start is None
        ):
            plan = db.scalar(select(DayPlan).where(DayPlan.date_key == day.isoformat()))
            if plan is not None:
                plan_sources.append(_plan_source(plan))

        day += timedelta(days=1)

    context.sources = (event_sources + task_sources + reminder_sources + plan_sources)[:20]

    if parsed.wants_availability and parsed.minute_start is not None and parsed.minute_end is not None:
        if event_sources:
            lines = [f"In diesem Zeitraum liegt {item.title} [1]." for item in event_sources[:1]]
            if len(event_sources) > 1:
                lines.append("Weitere Termine: " + ", ".join(item.title for item in event_sources[1:]))
            context.answer = " ".join(lines)
        else:
            start_text = f"{parsed.minute_start // 60:02d}:{parsed.minute_start % 60:02d}"
            end_minute = parsed.minute_end % (24 * 60)
            end_text = f"{end_minute // 60:02d}:{end_minute % 60:02d}"
            context.answer = f"Zwischen {start_text} und {end_text} Uhr finde ich keinen festen Kalendereintrag."
        return context

    sections: list[str] = []
    ref = 1
    if event_sources:
        entries = []
        for item in event_sources:
            entries.append(f"- {item.title}: {item.snippet} [{ref}]")
            ref += 1
        sections.append("Kalender:\n" + "\n".join(entries))

    if task_sources:
        entries = []
        for item in task_sources:
            entries.append(f"- {item.title}: {item.snippet} [{ref}]")
            ref += 1
        sections.append("Aufgaben:\n" + "\n".join(entries))

    if reminder_sources:
        entries = []
        for item in reminder_sources:
            entries.append(f"- {item.title}: {item.snippet} [{ref}]")
            ref += 1
        sections.append("Erinnerungen:\n" + "\n".join(entries))

    if plan_sources:
        entries = []
        for item in plan_sources:
            entries.append(f"- {item.snippet} [{ref}]")
            ref += 1
        sections.append("Tagesplan:\n" + "\n".join(entries))

    if sections:
        target_label = _fmt_date(parsed.date_start)
        if parsed.date_start != date_end:
            target_label += f" bis {_fmt_date(date_end)}"
        context.answer = f"Fuer {target_label} habe ich Folgendes gefunden:\n\n" + "\n\n".join(sections)
    else:
        target_label = _fmt_date(parsed.date_start)
        if parsed.minute_start is not None and parsed.minute_end is not None:
            start_text = f"{parsed.minute_start // 60:02d}:{parsed.minute_start % 60:02d}"
            end_minute = parsed.minute_end % (24 * 60)
            end_text = f"{end_minute // 60:02d}:{end_minute % 60:02d}"
            context.answer = f"Fuer {target_label} zwischen {start_text} und {end_text} Uhr finde ich keinen passenden Termin, keine faellige Aufgabe und keine Erinnerung."
        else:
            context.answer = f"Fuer {target_label} finde ich in Kalender, Aufgaben und Erinnerungen aktuell nichts Passendes."

    return context
