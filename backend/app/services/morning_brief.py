"""Deterministic daily overview; never invents appointments or uses an LLM.

The old generative /news/brief endpoint is intentionally NOT used.
Only the existing daily tables and the ProxMenux read-only summary are read.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import (
    CalendarEvent, CalendarIntegration, ExternalCalendar,
    Project, ProjectTask, Reminder,
)
from app.services.daily import INBOX_PROJECT_TITLE


WEEKDAYS = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
MONTHS = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
          "August", "September", "Oktober", "November", "Dezember")


def _safe(value: object, limit: int = 115) -> str:
    return " ".join(str(value).split())[:limit]


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _rank(task: ProjectTask, now: datetime, tz: ZoneInfo) -> tuple:
    due = _utc(task.due_date) if task.due_date else None
    overdue = due is not None and due < now
    today = due is not None and due.astimezone(tz).date() == now.astimezone(tz).date()
    priority = {"high": 0, "normal": 1, "low": 2}.get(task.priority, 1)
    return (0 if overdue else 1, 0 if today else 1,
            0 if task.status == "doing" else 1, priority,
            due or datetime.max.replace(tzinfo=timezone.utc), task.id)


def render_morning_brief(db: Session, *, now: datetime, tz: ZoneInfo) -> str:
    """Compact actionable German message using ONLY stored, observed information."""
    local = _utc(now).astimezone(tz)
    start_local = datetime.combine(local.date(), time.min, tzinfo=tz)
    end_local = datetime.combine(local.date() + timedelta(days=1), time.min, tzinfo=tz)
    day_start = start_local.astimezone(timezone.utc)
    day_end = end_local.astimezone(timezone.utc)

    events = db.scalars(
        select(CalendarEvent)
        .outerjoin(ExternalCalendar, ExternalCalendar.id == CalendarEvent.external_calendar_id)
        .outerjoin(CalendarIntegration, CalendarIntegration.id == CalendarEvent.integration_id)
        .where(
            CalendarEvent.start_at < day_end,
            CalendarEvent.end_at > day_start,
            or_(CalendarEvent.external_calendar_id.is_(None), ExternalCalendar.enabled.is_(True)),
            or_(CalendarEvent.integration_id.is_(None), CalendarIntegration.enabled.is_(True)),
        )
        .order_by(CalendarEvent.start_at.asc(), CalendarEvent.id.asc())
        .limit(60)
    ).all()

    tasks = db.scalars(
        select(ProjectTask)
        .join(Project, Project.id == ProjectTask.project_id)
        .where(Project.title == INBOX_PROJECT_TITLE,
               ProjectTask.status.in_(["todo", "doing"]))
        .limit(100)
    ).all()
    tasks.sort(key=lambda task: _rank(task, now, tz))
    overdue = [task for task in tasks if task.due_date and _utc(task.due_date) < now]
    today_tasks = [task for task in tasks if task.due_date and
                   _utc(task.due_date).astimezone(tz).date() == local.date()]

    reminders = db.scalars(
        select(Reminder)
        .where(Reminder.status == "pending", Reminder.due_at < day_end)
        .order_by(Reminder.due_at.asc())
        .limit(60)
    ).all()
    due_reminders = [r for r in reminders if _utc(r.due_at) <= now]

    lines = [f"☀️ Guten Morgen! Dein {WEEKDAYS[local.weekday()]}, {local.day}. {MONTHS[local.month - 1]}",
             "", f"📅 {len(events)} Termine · ✅ {len(tasks)} offene Aufgaben · ⏰ {len(reminders)} Erinnerungen"]

    upcoming = sorted(
        [item for item in events if item.all_day or _utc(item.end_at) > now],
        key=lambda item: (not item.all_day, _utc(item.start_at)),
    )

    if upcoming:
        lines += ["", "📅 Heute im Kalender"]
        for item in upcoming[:5]:
            when = "Ganztägig" if item.all_day else _utc(item.start_at).astimezone(tz).strftime("%H:%M")
            lines.append(f"• {when} · {_safe(item.title)}")
        if len(upcoming) > 5:
            lines.append(f"• +{len(upcoming) - 5} weitere")
    else:
        lines += ["", "📅 Heute: keine weiteren Termine"]

    if tasks:
        lines += ["", "🎯 Deine nächsten Aufgaben"]
        for task in tasks[:4]:
            due_at = _utc(task.due_date) if task.due_date else None
            hint = " 🔴 überfällig" if due_at and due_at < now else (
                " · heute fällig" if due_at and due_at.astimezone(tz).date() == local.date() else
                " · begonnen" if task.status == "doing" else "")
            lines.append(f"• {_safe(task.title)}{hint}")
    else:
        lines += ["", "✅ Keine offenen persönlichen Aufgaben"]

    if reminders:
        lines += ["", "⏰ Nicht vergessen"]
        for reminder in reminders[:3]:
            when = _utc(reminder.due_at).astimezone(tz).strftime("%H:%M")
            late = " (fällig)" if _utc(reminder.due_at) <= now else ""
            lines.append(f"• {when} · {_safe(reminder.title)}{late}")

    next_appointment = next(
        (item for item in upcoming if not item.all_day and
         _utc(item.start_at) >= now and
         _utc(item.start_at) - now <= timedelta(minutes=45)), None
    )
    if next_appointment:
        focus = f"Dein Termin „{_safe(next_appointment.title, 80)}“ steht bald an."
    elif due_reminders:
        focus = f"Erst die fällige Erinnerung „{_safe(due_reminders[0].title, 80)}“ klären."
    elif overdue:
        focus = f"Als Erstes die überfällige Aufgabe „{_safe(overdue[0].title, 80)}“ angehen."
    elif today_tasks:
        focus = f"Beginne mit „{_safe(today_tasks[0].title, 80)}“."
    elif tasks:
        focus = f"Ein guter nächster Schritt: „{_safe(tasks[0].title, 80)}“."
    else:
        focus = "Du hast keinen dringenden Aufgabenblock. Plane bewusst deine freie Zeit."
    lines += ["", "🚀 Mein Vorschlag", focus]

    active_links = db.scalars(
        select(CalendarIntegration)
        .where(CalendarIntegration.enabled.is_(True))
    ).all()
    if active_links and any(
        link.last_success_at is None or
        (_utc(now) - _utc(link.last_success_at)) > timedelta(minutes=45)
        for link in active_links
    ):
        lines += ["", "⚠️ iCloud-Synchronisierung ist nicht aktuell. Termine bitte in der App prüfen."]

    # Only ProxMenux, never direct access to Proxmox.
    try:
        from app.routes.proxmenux import get_summary
        status = get_summary()
        if status.get("configured"):
            if not status.get("online"):
                lines += ["", "🖥️ Homelab: ProxMenux nicht erreichbar."]
            elif status.get("errors"):
                lines += ["", f"🖥️ Homelab: {len(status['errors'])} aktive ProxMenux-Hinweise."]
    except Exception:
        # Monitoring is secondary; never block the useful calendar/task brief.
        pass

    lines += ["", "Öffne Alltagshelfer, um direkt loszulegen."]
    return "\n".join(lines)[:3500]
