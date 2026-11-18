from __future__ import annotations

from datetime import date, datetime, time, timedelta
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.schemas import ProjectActionPlan, ProjectActionSpec


MONTHS = {
    "januar": 1,
    "februar": 2,
    "maerz": 3,
    "märz": 3,
    "april": 4,
    "mai": 5,
    "juni": 6,
    "juli": 7,
    "august": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "dezember": 12,
}

WEEKDAYS = {
    "montag": 0,
    "dienstag": 1,
    "mittwoch": 2,
    "donnerstag": 3,
    "freitag": 4,
    "samstag": 5,
    "sonntag": 6,
}

FOLLOW_UPS = {
    "trag es ein",
    "trage es ein",
    "trag das ein",
    "trage das ein",
    "mach das",
    "mach es",
    "erstell das",
    "erstelle das",
    "leg es an",
    "lege es an",
    "uebernimm das",
    "übernimm das",
    "uebernehmen",
    "übernehmen",
}


def _tz(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        return ZoneInfo("Europe/Berlin")


def _now(value: str, timezone_name: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return datetime.now(_tz(timezone_name))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=_tz(timezone_name))
    return parsed.astimezone(_tz(timezone_name))


def _clean(text: str) -> str:
    return " ".join(text.strip().split())


def _normalized(text: str) -> str:
    return (
        _clean(text)
        .lower()
        .replace("**", "")
        .replace("„", '"')
        .replace("“", '"')
        .replace("”", '"')
    )


def _field(text: str, name: str) -> str | None:
    pattern = rf"(?:\*\*)?{re.escape(name)}(?:\*\*)?\s*:\s*(.+)"
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        return None
    value = match.group(1).strip()
    value = re.split(r"\n|\s+-\s+\*\*", value, maxsplit=1)[0].strip()
    return value.strip(" *-\t") or None


def _extract_date(text: str, now: datetime) -> date | None:
    lower = _normalized(text)

    # ISO date.
    match = re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", lower)
    if match:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))

    # 21.08.2026 / 21.8. / 21.08.
    match = re.search(r"\b(\d{1,2})\.(\d{1,2})\.(20\d{2})?\b", lower)
    if match:
        year = int(match.group(3)) if match.group(3) else now.year
        result = date(year, int(match.group(2)), int(match.group(1)))
        if not match.group(3) and result < now.date():
            result = date(year + 1, result.month, result.day)
        return result

    # 21. August 2026
    month_names = "|".join(sorted((re.escape(item) for item in MONTHS), key=len, reverse=True))
    match = re.search(
        rf"\b(\d{{1,2}})\.\s*({month_names})(?:\s+(20\d{{2}}))?\b",
        lower,
    )
    if match:
        month = MONTHS[match.group(2)]
        year = int(match.group(3)) if match.group(3) else now.year
        result = date(year, month, int(match.group(1)))
        if not match.group(3) and result < now.date():
            result = date(year + 1, month, result.day)
        return result

    if "übermorgen" in lower or "uebermorgen" in lower:
        return now.date() + timedelta(days=2)
    if re.search(r"\bmorgen\b", lower):
        return now.date() + timedelta(days=1)
    if re.search(r"\bheute\b", lower):
        return now.date()

    for weekday_name, weekday in WEEKDAYS.items():
        match = re.search(
            rf"\b(?:(nächsten|naechsten|kommenden|diesen)\s+)?{weekday_name}\b",
            lower,
        )
        if not match:
            continue
        qualifier = match.group(1)
        delta = (weekday - now.weekday()) % 7
        if qualifier in {"nächsten", "naechsten", "kommenden"} and delta == 0:
            delta = 7
        return now.date() + timedelta(days=delta)

    return None


def _extract_time_range(text: str) -> tuple[time | None, time | None]:
    lower = _normalized(text)

    def make_time(hour_text: str, minute_text: str | None = None) -> time:
        hour = int(hour_text)
        minute = int(minute_text or 0)
        return time(hour=hour, minute=minute)

    match = re.search(
        r"\bvon\s+(\d{1,2})(?::(\d{2}))?\s*(?:uhr)?\s+bis\s+(\d{1,2})(?::(\d{2}))?\s*(?:uhr)?\b",
        lower,
    )
    if match:
        return (
            make_time(match.group(1), match.group(2)),
            make_time(match.group(3), match.group(4)),
        )

    match = re.search(
        r"\b(?:um|gegen)\s+(\d{1,2})(?::(\d{2}))?\s*(?:uhr)?\b",
        lower,
    )
    if match:
        return make_time(match.group(1), match.group(2)), None

    match = re.search(r"\b(\d{1,2}):(\d{2})\b", lower)
    if match:
        return make_time(match.group(1), match.group(2)), None

    return None, None


def _iso_local(day: date, at: time, tz: ZoneInfo) -> str:
    return datetime.combine(day, at, tzinfo=tz).isoformat(timespec="minutes")


def _detect_action_type(text: str) -> str | None:
    lower = _normalized(text)
    verb = r"(?:erstell(?:e|en)?|leg(?:e|en)?|anleg(?:e|en)?|trag(?:e|en)?|speicher(?:e|n)?|dokumentier(?:e|en)?|erinner(?:e|n)?|füg(?:e|en)?|fueg(?:e|en)?)"

    if re.search(r"\berinner(?:e|n)?\b|\berinnerung\b", lower):
        return "create_reminder"
    if re.search(r"\b[\wäöüß-]*termin\b|\bkalendereintrag\b", lower) and re.search(verb, lower):
        return "create_calendar_event"
    if re.search(r"\baufgabe\b|\btask\b|\bto-?do\b", lower) and re.search(verb, lower):
        return "create_task"
    if re.search(r"\bmeilenstein\b", lower) and re.search(verb, lower):
        return "create_milestone"
    if re.search(r"\bentscheidung\b", lower) and re.search(verb, lower):
        return "create_decision"
    if re.search(r"\bnotiz\b", lower) and re.search(verb, lower):
        return "create_note"
    if re.search(r"\bidee\b", lower) and re.search(verb, lower):
        return "create_idea"
    if re.search(r"\bprojekt\b", lower) and re.search(verb, lower):
        return "create_project"
    return None


def _prior_action_source(history: list[dict[str, str]]) -> tuple[str | None, str]:
    assistant_context: list[str] = []
    for item in history[-8:]:
        if item.get("role") == "assistant":
            assistant_context.append(item.get("content", ""))

    for item in reversed(history[-12:]):
        if item.get("role") != "user":
            continue
        content = item.get("content", "")
        if _detect_action_type(content):
            return content, "\n".join(assistant_context[-4:])

    # If the previous assistant explicitly proposed an entity to create, use that
    # proposal for short follow-ups such as "trag es ein".
    for content in reversed(assistant_context):
        if _detect_action_type(content):
            return content, "\n".join(assistant_context[-4:])

    return None, "\n".join(assistant_context[-4:])


def _quoted(text: str) -> str | None:
    match = re.search(r"[\"„](.+?)[\"“]", text)
    return match.group(1).strip() if match else None


def _task_title(text: str) -> str:
    field = _field(text, "Titel")
    if field:
        return field[:300]
    quoted = _quoted(text)
    if quoted:
        return quoted[:300]

    first_sentence = re.split(r"(?<=[.!?])\s+", _clean(text), maxsplit=1)[0]
    # "Die Backup-Prüfung ... soll ..." -> subject before "soll".
    if re.search(r"\bsoll\b", first_sentence, flags=re.IGNORECASE):
        candidate = re.split(r"\bsoll\b", first_sentence, maxsplit=1, flags=re.IGNORECASE)[0]
        candidate = re.sub(r"^(?:die|der|das)\s+", "", candidate.strip(), flags=re.IGNORECASE)
        if candidate:
            return candidate[:300]

    match = re.search(
        r"(?:aufgabe|task)(?:\s+(?:namens|mit dem titel))?\s*[:\-]?\s*[\"„]?(.+?)(?:[\"“]?\s*(?:mit|für|fuer|bis|am|zum|$))",
        text,
        flags=re.IGNORECASE,
    )
    if match and match.group(1).strip():
        return match.group(1).strip(" .,:;-\"„“")[:300]

    # Last fallback: strip the imperative wrapper.
    candidate = re.sub(
        r"\b(?:erstelle|erstell|lege|leg|trage|trag)\b.*?\b(?:eine|die)?\s*aufgabe\b",
        "",
        first_sentence,
        flags=re.IGNORECASE,
    ).strip(" .,:;-")
    return (candidate or "Neue Aufgabe")[:300]


def _reminder_title(text: str) -> str:
    field = _field(text, "Titel") or _field(text, "Erinnerung")
    if field:
        return field[:200]
    match = re.search(r"\bdaran\s*,?\s*(.+)$", text, flags=re.IGNORECASE)
    if match:
        title = match.group(1).strip(" .,:;-\"„“")
        return (title[:1].upper() + title[1:])[:200] if title else "Erinnerung"
    quoted = _quoted(text)
    if quoted:
        return quoted[:200]
    return "Erinnerung"


def _calendar_title(text: str) -> str:
    field = _field(text, "Titel")
    if field:
        return field[:300]
    quoted = _quoted(text)
    if quoted:
        return quoted[:300]
    match = re.search(r"\beinen\s+([\wÄÖÜäöüß\- ]*?termin)\s+(?:an|ein)", text, flags=re.IGNORECASE)
    if match:
        return match.group(1).strip()[:300]
    match = re.search(r"\btermin\s+(?:für|fuer)\s+(.+?)(?:\s+(?:an|ein)|[.,]|$)", text, flags=re.IGNORECASE)
    if match:
        return match.group(1).strip()[:300]
    return "Termin"


def _simple_title_after_keyword(text: str, keyword: str, fallback: str, max_length: int) -> str:
    field = _field(text, "Titel")
    if field:
        return field[:max_length]
    quoted = _quoted(text)
    if quoted:
        return quoted[:max_length]
    match = re.search(
        rf"\b{keyword}\b(?:\s+(?:namens|mit dem titel))?\s*[:\-]?\s*(.+)$",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        value = re.sub(r"\b(?:an|ein|erstellen|erstelle|anlegen|lege)\s*$", "", match.group(1), flags=re.IGNORECASE)
        value = value.strip(" .,:;-\"„“")
        if value:
            return value[:max_length]
    return fallback


def plan_explicit_actions(
    history: list[dict[str, str]],
    user_message: str,
    *,
    now_local: str,
    timezone_name: str,
) -> ProjectActionPlan:
    now = _now(now_local, timezone_name)
    tz = _tz(timezone_name)
    current = _clean(user_message)
    current_normalized = _normalized(current).strip(" .!?")

    source = current
    extra_context = ""
    action_type = _detect_action_type(current)

    if current_normalized in FOLLOW_UPS or action_type is None and re.search(r"\btrag(?:e)?\s+(?:es|das)\s+ein\b", current_normalized):
        prior, assistant_context = _prior_action_source(history)
        if prior:
            source = prior
            extra_context = assistant_context
            action_type = _detect_action_type(prior)

    if action_type is None:
        return ProjectActionPlan(actions=[])

    combined = "\n".join(item for item in (source, extra_context) if item)
    day = _extract_date(combined, now)
    start_time, end_time = _extract_time_range(combined)

    if action_type == "create_task":
        due_at = None
        if day is not None:
            due_at = _iso_local(day, start_time or time(18, 0), tz)
        priority = "high" if re.search(r"\bhoch(?:e|er|es)?\b|\bhigh\b", _normalized(combined)) else "normal"
        return ProjectActionPlan(actions=[ProjectActionSpec(
            action="create_task",
            title=_task_title(source),
            description=_field(combined, "Beschreibung"),
            priority=priority,
            due_at=due_at,
        )])

    if action_type == "create_reminder":
        if day is None and start_time is not None:
            day = now.date()
            candidate = datetime.combine(day, start_time, tzinfo=tz)
            if candidate <= now:
                day += timedelta(days=1)
        if day is None:
            return ProjectActionPlan(actions=[])
        due = _iso_local(day, start_time or time(9, 0), tz)
        return ProjectActionPlan(actions=[ProjectActionSpec(
            action="create_reminder",
            title=_reminder_title(source),
            message=_field(combined, "Beschreibung"),
            due_at=due,
        )])

    if action_type == "create_calendar_event":
        if day is None:
            return ProjectActionPlan(actions=[])
        all_day = start_time is None
        start = _iso_local(day, start_time or time(0, 0), tz)
        end = None
        if not all_day:
            if end_time is None:
                end_dt = datetime.combine(day, start_time or time(0, 0), tzinfo=tz) + timedelta(hours=1)
                end = end_dt.isoformat(timespec="minutes")
            else:
                end = _iso_local(day, end_time, tz)
        return ProjectActionPlan(actions=[ProjectActionSpec(
            action="create_calendar_event",
            title=_calendar_title(source),
            description=_field(combined, "Beschreibung"),
            start_at=start,
            end_at=end,
            all_day=all_day,
            location=_field(combined, "Ort"),
        )])

    if action_type == "create_idea":
        original = source
        match = re.search(r"\bidee\b(?:\s+(?:namens|mit dem titel))?\s*[:\-]?\s*(.+)$", source, flags=re.IGNORECASE)
        if match:
            original = match.group(1).strip(" .,:;-\"„“")
        title = _simple_title_after_keyword(source, "idee", "Neue Idee", 200)
        return ProjectActionPlan(actions=[ProjectActionSpec(
            action="create_idea",
            title=title,
            original_text=original,
        )])

    if action_type == "create_project":
        title = _simple_title_after_keyword(source, "projekt", "Neues Projekt", 200)
        return ProjectActionPlan(actions=[ProjectActionSpec(
            action="create_project",
            title=title,
            description=_field(combined, "Beschreibung"),
            goal=_field(combined, "Ziel"),
        )])

    if action_type == "create_milestone":
        title = _simple_title_after_keyword(source, "meilenstein", "Neuer Meilenstein", 200)
        target_at = _iso_local(day, time(18, 0), tz) if day is not None else None
        return ProjectActionPlan(actions=[ProjectActionSpec(
            action="create_milestone",
            title=title,
            description=_field(combined, "Beschreibung"),
            target_at=target_at,
        )])

    if action_type == "create_note":
        content = _field(combined, "Inhalt") or _field(combined, "Beschreibung") or source
        title = _simple_title_after_keyword(source, "notiz", "Projektnotiz", 200)
        return ProjectActionPlan(actions=[ProjectActionSpec(
            action="create_note",
            title=title,
            content=content,
        )])

    if action_type == "create_decision":
        decision = _field(combined, "Entscheidung")
        reason = _field(combined, "Grund") or _field(combined, "Begründung")
        if not decision:
            match = re.search(r"\bentscheidung\b\s*,?\s*(?:dass\s+)?(.+)$", source, flags=re.IGNORECASE)
            decision = match.group(1).strip() if match else source
        title = _simple_title_after_keyword(source, "entscheidung", "Projektentscheidung", 200)
        return ProjectActionPlan(actions=[ProjectActionSpec(
            action="create_decision",
            title=title,
            decision=decision,
            reason=reason,
        )])

    return ProjectActionPlan(actions=[])
