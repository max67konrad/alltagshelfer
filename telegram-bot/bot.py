import logging
import os
from datetime import datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from telegram import (
    BotCommand,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.constants import ChatAction, ChatType
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)


logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]

API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "http://api:8000",
).rstrip("/")

INTERNAL_API_KEY = os.environ[
    "INTERNAL_API_KEY"
]

DAILY_RECAP_ENABLED = os.getenv(
    "DAILY_RECAP_ENABLED",
    "false",
).lower() in {
    "1",
    "true",
    "yes",
    "on",
}

DAILY_RECAP_TIME = os.getenv(
    "DAILY_RECAP_TIME",
    "20:30",
)

DAILY_RECAP_TZ = os.getenv(
    "DAILY_RECAP_TZ",
    "Europe/Berlin",
)


STATUS_LABELS = {
    "inbox": "Inbox",
    "developing": "In Entwicklung",
    "implementing": "In Umsetzung",
    "done": "Erledigt",
    "archived": "Archiviert",
}

NEWS_TOPIC_LABELS = {
    "germany": "🇩🇪 Deutschland",
    "world": "🌍 Welt",
    "tech": "💻 Technik & IT",
    "ai": "🤖 KI",
    "business": "💼 Business",
}

AI_MODE_LABELS = {
    "develop": "Weiterdenken",
    "critique": "Schwachstellen",
    "mvp": "MVP",
    "technical": "Technik",
    "effort": "Aufwand",
    "business": "Business",
    "plan": "Umsetzungsplan",
}


class BackendError(RuntimeError):
    pass


def load_allowed_user_ids() -> set[int]:
    raw = os.getenv(
        "TELEGRAM_ALLOWED_USER_IDS",
        "",
    ).strip()

    if not raw:
        return set()

    result: set[int] = set()

    for value in raw.split(","):
        value = value.strip()
        if value:
            result.add(int(value))

    return result


ALLOWED_USER_IDS = load_allowed_user_ids()


def is_allowed(update: Update) -> bool:
    user = update.effective_user
    chat = update.effective_chat

    if user is None or chat is None:
        return False

    if chat.type != ChatType.PRIVATE:
        return False

    return user.id in ALLOWED_USER_IDS


async def reject_if_unauthorized(
    update: Update,
) -> bool:
    if is_allowed(update):
        return False

    if update.effective_message:
        await update.effective_message.reply_text(
            "Dieser Bot ist nicht für diesen Benutzer freigeschaltet.\n\n"
            "Mit /whoami kannst du deine Telegram-ID anzeigen."
        )

    return True


async def backend_request(
    method: str,
    path: str,
    json: dict[str, Any] | None = None,
) -> Any:
    url = f"{API_BASE_URL}{path}"

    try:
        async with httpx.AsyncClient(
            timeout=120.0,
        ) as client:
            response = await client.request(
                method,
                url,
                json=json,
                headers={
                    "X-Internal-API-Key": INTERNAL_API_KEY,
                },
            )
    except httpx.RequestError as exc:
        raise BackendError(
            "Backend nicht erreichbar"
        ) from exc

    if response.status_code >= 400:
        detail = None

        try:
            body = response.json()
            detail = body.get("detail")
        except Exception:
            pass

        raise BackendError(
            detail
            or f"Backend antwortete mit HTTP {response.status_code}"
        )

    if response.status_code == 204:
        return None

    return response.json()


async def transcribe_voice(
    data: bytes,
) -> str:
    try:
        async with httpx.AsyncClient(
            timeout=120.0,
        ) as client:
            response = await client.post(
                f"{API_BASE_URL}/audio/transcribe",
                headers={
                    "X-Internal-API-Key": INTERNAL_API_KEY,
                },
                files={
                    "file": (
                        "voice.ogg",
                        data,
                        "audio/ogg",
                    )
                },
            )
    except httpx.RequestError as exc:
        raise BackendError(
            "Backend nicht erreichbar"
        ) from exc

    if response.status_code >= 400:
        try:
            detail = response.json().get("detail")
        except Exception:
            detail = None

        raise BackendError(
            detail
            or f"Transkription antwortete mit HTTP {response.status_code}"
        )

    text = str(
        response.json().get("text") or ""
    ).strip()

    if not text:
        raise BackendError(
            "Keine Sprache erkannt"
        )

    return text


def split_text(
    text: str,
    limit: int = 3900,
) -> list[str]:
    if len(text) <= limit:
        return [text]

    parts: list[str] = []
    remaining = text

    while remaining:
        if len(remaining) <= limit:
            parts.append(remaining)
            break

        cut = remaining.rfind(
            "\n",
            0,
            limit,
        )

        if cut < limit // 2:
            cut = remaining.rfind(
                " ",
                0,
                limit,
            )

        if cut < limit // 2:
            cut = limit

        parts.append(
            remaining[:cut].strip()
        )
        remaining = remaining[cut:].strip()

    return parts


async def reply_long(
    update: Update,
    text: str,
) -> None:
    if update.effective_message is None:
        return

    for part in split_text(text):
        await update.effective_message.reply_text(
            part
        )


async def send_long_to_chat(
    bot: Any,
    chat_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    parts = split_text(text)

    for index, part in enumerate(parts):
        await bot.send_message(
            chat_id=chat_id,
            text=part,
            reply_markup=(
                reply_markup
                if index == len(parts) - 1
                else None
            ),
        )


def format_idea(
    idea: dict[str, Any],
) -> str:
    favorite = (
        "⭐"
        if idea.get("is_favorite")
        else "☆"
    )

    sections = [
        f"💡 Idee #{idea['id']}: {idea['title']}",
        f"{favorite} | Status: {STATUS_LABELS.get(idea.get('status'), idea.get('status'))}",
        "",
        "📝 Originalidee",
        idea["original_text"],
    ]

    optional_sections = [
        ("📌 Zusammenfassung", idea.get("summary")),
        ("❓ Problem", idea.get("problem")),
        ("🛠 Umsetzung", idea.get("solution")),
        ("🎯 MVP", idea.get("mvp")),
        ("⚠️ Schwierigkeiten", idea.get("difficulties")),
        ("➡️ Nächste Schritte", idea.get("next_steps")),
    ]

    for heading, content in optional_sections:
        if content:
            sections.extend([
                "",
                heading,
                content,
            ])

    return "\n".join(sections)


def idea_keyboard(
    idea: dict[str, Any],
) -> InlineKeyboardMarkup:
    idea_id = int(idea["id"])
    favorite_text = (
        "★ Favorit entfernen"
        if idea.get("is_favorite")
        else "☆ Favorit"
    )
    archive_text = (
        "↩ Wiederherstellen"
        if idea.get("status") == "archived"
        else "📦 Archivieren"
    )

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                favorite_text,
                callback_data=f"fav:{idea_id}",
            ),
            InlineKeyboardButton(
                "📥 Status",
                callback_data=f"statusmenu:{idea_id}",
            ),
        ],
        [
            InlineKeyboardButton(
                "✨ KI-Modi",
                callback_data=f"aimenu:{idea_id}",
            ),
            InlineKeyboardButton(
                "🔎 Recherche",
                callback_data=f"researchmenu:{idea_id}",
            ),
        ],
        [
            InlineKeyboardButton(
                archive_text,
                callback_data=f"archive:{idea_id}",
            ),
            InlineKeyboardButton(
                "🔨 Als Projekt umsetzen",
                callback_data=f"project:{idea_id}",
            ),
        ],
    ])


def status_keyboard(
    idea_id: int,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                label,
                callback_data=f"status:{idea_id}:{value}",
            )
        ]
        for value, label in STATUS_LABELS.items()
    ] + [[
        InlineKeyboardButton(
            "← Zurück",
            callback_data=f"main:{idea_id}",
        )
    ]])


def ai_keyboard(
    idea_id: int,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    current: list[InlineKeyboardButton] = []

    for mode, label in AI_MODE_LABELS.items():
        current.append(
            InlineKeyboardButton(
                label,
                callback_data=f"ai:{idea_id}:{mode}",
            )
        )

        if len(current) == 2:
            rows.append(current)
            current = []

    if current:
        rows.append(current)

    rows.append([
        InlineKeyboardButton(
            "← Zurück",
            callback_data=f"main:{idea_id}",
        )
    ])

    return InlineKeyboardMarkup(rows)


def research_keyboard(
    idea_id: int,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🔎 Kurz",
                callback_data=f"research:{idea_id}:quick",
            ),
            InlineKeyboardButton(
                "🔬 Deep Research",
                callback_data=f"research:{idea_id}:deep",
            ),
        ],
        [
            InlineKeyboardButton(
                "← Zurück",
                callback_data=f"main:{idea_id}",
            )
        ],
    ])


async def whoami(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    user = update.effective_user

    if user is None:
        return

    await update.effective_message.reply_text(
        f"Deine Telegram User-ID ist:\n\n{user.id}"
    )


async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    if os.getenv("FEATURE_LEGACY_ENABLED", "false").lower() not in {"true", "yes", "1"}:
        await update.effective_message.reply_text(
            "📱 Alltagshelfer\n\n"
            "Schnellzugriff:\n"
            "/task <Text> – Persönliche Aufgabe anlegen\n"
            "/tasks – Offene Aufgaben\n"
            "/remind 18:30 <Text> – Erinnerung setzen\n"
            "/reminders – Anstehende Erinnerungen\n"
            "/do <Anweisung> – Aufgabe, Erinnerung oder Termin erstellen\n"
            "/calendar – Kalender ansehen\n"
            "/today – Dein heutiger Überblick\n"
            "/whoami – Telegram-ID anzeigen\n"
            "/link CODE – Mit deinem Alltagshelfer-Konto verbinden\n"
            "/morgen – Persönliches Morgenbriefing abrufen\n\n"
            "Ideen, Projekte und Business-Funktionen sind vorübergehend deaktiviert."
        )
        return

    await update.effective_message.reply_text(
        "🤖 Personal Assistant\n\n"
        "Schnellzugriff:\n"
        "/idea <Text> – neue Idee speichern\n"
        "/ideas – letzte Ideen\n"
        "/projects – Projekte anzeigen\n"
        "/project <ID> – Projekt öffnen und Projektchat aktivieren\n"
        "/task <Projekt-ID> <Text> – Aufgabe anlegen\n"
        "/do <Anweisung> – natürliche Aktion ausführen\n"
        "/today – heutige Termine, Aufgaben und Reminder\n"
        "/calendar – Termine der nächsten 7 Tage\n"
        "/plan <optional Fokus> – heutigen Tag planen\n"
        "/recap – Tagesrückblick\n"
        "/business – Businesschancen anzeigen\n"
        "/businessidea <Fokus> – neue Businessideen\n"
        "/radar <Fokus> – aktuelle Chancen suchen\n"
        "/news – aktuelle Nachrichten\n"
        "/brief – persönlichen Daily Brief erstellen\n"
        "/analyze – aktive Idee grundlegend ausarbeiten\n"
        "/open <ID> – Idee öffnen\n"
        "/show – aktive Idee anzeigen\n"
        "/close – aktive Idee schließen\n\n"
        "Du kannst auch einfach eine Sprachnachricht schicken. "
        "Sie wird transkribiert und als neue Idee gespeichert.\n\n"
        "Wenn eine Idee aktiv ist, gehen normale Textnachrichten an den Ideenchat. "
        "Wenn ein Projekt über /project geöffnet wurde, gehen sie an den Projektchat."
    )


async def create_idea(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    text: str,
) -> None:
    text = text.strip()

    if len(text) < 3:
        await update.effective_message.reply_text(
            "Die Idee ist zu kurz."
        )
        return

    try:
        idea = await backend_request(
            "POST",
            "/ideas",
            json={
                "original_text": text,
                "source": "telegram",
            },
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Idee konnte nicht gespeichert werden:\n{exc}"
        )
        return

    idea_id = int(idea["id"])
    context.user_data["active_idea_id"] = idea_id

    await update.effective_message.reply_text(
        f"✅ Idee #{idea_id} gespeichert und in die Inbox gelegt.\n\n"
        f"{idea['title']}",
        reply_markup=idea_keyboard(idea),
    )


async def idea_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    text = " ".join(context.args).strip()

    if not text:
        await update.effective_message.reply_text(
            "Verwendung:\n/idea Deine Idee ..."
        )
        return

    await create_idea(
        update,
        context,
        text,
    )


async def analyze_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    idea_id = context.user_data.get(
        "active_idea_id"
    )

    if idea_id is None:
        await update.effective_message.reply_text(
            "Aktuell ist keine Idee geöffnet.\n"
            "Öffne zuerst eine Idee mit /open ID."
        )
        return

    await update.effective_chat.send_action(
        ChatAction.TYPING
    )

    try:
        analyzed = await backend_request(
            "POST",
            f"/ideas/{idea_id}/analyze",
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ KI-Analyse fehlgeschlagen:\n{exc}"
        )
        return

    await reply_long(
        update,
        format_idea(analyzed),
    )


async def ideas_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    try:
        ideas = await backend_request(
            "GET",
            "/ideas",
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Ideen konnten nicht geladen werden:\n{exc}"
        )
        return

    if not ideas:
        await update.effective_message.reply_text(
            "Noch keine Ideen gespeichert."
        )
        return

    active_ideas = [
        idea
        for idea in ideas
        if idea.get("status") != "archived"
    ]

    if not active_ideas:
        await update.effective_message.reply_text(
            "Keine aktiven Ideen. Archivierte Ideen findest du mit /archive."
        )
        return

    buttons = [
        [
            InlineKeyboardButton(
                f"#{idea['id']} {idea['title'][:38]}",
                callback_data=f"open:{idea['id']}",
            )
        ]
        for idea in active_ideas[:10]
    ]

    await update.effective_message.reply_text(
        "💡 Deine aktiven Ideen",
        reply_markup=InlineKeyboardMarkup(buttons),
    )


async def archive_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    try:
        ideas = await backend_request(
            "GET",
            "/ideas",
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Archiv konnte nicht geladen werden:\n{exc}"
        )
        return

    archived = [
        idea
        for idea in ideas
        if idea.get("status") == "archived"
    ]

    if not archived:
        await update.effective_message.reply_text(
            "📦 Das Archiv ist leer."
        )
        return

    buttons = [
        [
            InlineKeyboardButton(
                f"#{idea['id']} {idea['title'][:38]}",
                callback_data=f"open:{idea['id']}",
            )
        ]
        for idea in archived[:15]
    ]

    await update.effective_message.reply_text(
        "📦 Archivierte Ideen",
        reply_markup=InlineKeyboardMarkup(buttons),
    )


async def projects_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    try:
        projects = await backend_request(
            "GET",
            "/projects",
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Projekte konnten nicht geladen werden:\n{exc}"
        )
        return

    if not projects:
        await update.effective_message.reply_text(
            "Noch keine Projekte. Wandle eine Idee über den Button 🔨 in ein Projekt um."
        )
        return

    lines = ["🔨 Projekte", ""]

    for project in projects[:15]:
        lines.append(
            f"#{project['id']} – {project['title']} "
            f"[{project['status']}] "
            f"{project.get('progress_percent', 0)}% "
            f"({project.get('task_done', 0)}/{project.get('task_total', 0)} Aufgaben)"
        )

    await reply_long(
        update,
        "\n".join(lines),
    )


async def project_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    if not context.args:
        await update.effective_message.reply_text(
            "Verwendung:\n/project PROJEKT_ID"
        )
        return

    try:
        project_id = int(context.args[0])
    except ValueError:
        await update.effective_message.reply_text(
            "Die Projekt-ID muss eine Zahl sein."
        )
        return

    try:
        project = await backend_request(
            "GET",
            f"/projects/{project_id}",
        )
        tasks = await backend_request(
            "GET",
            f"/projects/{project_id}/tasks",
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Projekt konnte nicht geladen werden:\n{exc}"
        )
        return

    context.user_data["active_project_id"] = project_id
    context.user_data.pop("active_idea_id", None)

    open_tasks = [
        task
        for task in tasks
        if task.get("status") != "done"
    ]

    lines = [
        f"🔨 Projekt #{project['id']} – {project['title']}",
        f"Status: {project['status']}",
        f"Fortschritt: {project.get('progress_percent', 0)}% "
        f"({project.get('task_done', 0)}/{project.get('task_total', 0)} Aufgaben)",
        "",
        "Offene Aufgaben:",
    ]

    if not open_tasks:
        lines.append("- Keine offenen Aufgaben")
    else:
        for task in open_tasks[:10]:
            status_icon = (
                "▶"
                if task.get("status") == "doing"
                else "○"
            )
            lines.append(
                f"{status_icon} #{task['id']} {task['title']} "
                f"[{task.get('priority', 'normal')}]"
            )

    await reply_long(
        update,
        "\n".join(lines),
    )


async def task_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    if os.getenv("FEATURE_LEGACY_ENABLED", "false").lower() not in {"true", "yes", "1"}:
        title = " ".join(context.args).strip()
        if not title:
            await update.effective_message.reply_text("Verwendung: /task Neue Aufgabe ...")
            return
        try:
            task = await backend_request("POST", "/tasks", json={"title": title, "priority": "normal"})
        except BackendError as exc:
            await update.effective_message.reply_text(f"❌ Aufgabe konnte nicht angelegt werden: {exc}")
            return
        await update.effective_message.reply_text(f"✅ Aufgabe #{task['id']} angelegt: {task['title']}")
        return

    if len(context.args) < 2:
        await update.effective_message.reply_text(
            "Verwendung:\n/task PROJEKT_ID Aufgabe ..."
        )
        return

    try:
        project_id = int(context.args[0])
    except ValueError:
        await update.effective_message.reply_text(
            "Die Projekt-ID muss eine Zahl sein."
        )
        return

    title = " ".join(context.args[1:]).strip()

    try:
        task = await backend_request(
            "POST",
            f"/projects/{project_id}/tasks",
            json={
                "title": title,
                "priority": "normal",
            },
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Aufgabe konnte nicht erstellt werden:\n{exc}"
        )
        return

    await update.effective_message.reply_text(
        f"✅ Aufgabe #{task['id']} im Projekt #{project_id} angelegt:\n"
        f"{task['title']}"
    )


async def tasks_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    try:
        tasks = await backend_request(
            "GET",
            "/tasks?scope=" + ("open" if os.getenv("FEATURE_LEGACY_ENABLED", "false").lower() in {"true", "yes", "1"} else "personal"),
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Aufgaben konnten nicht geladen werden:\n{exc}"
        )
        return

    if not tasks:
        await update.effective_message.reply_text(
            "✅ Keine offenen Aufgaben."
        )
        return

    tz = recap_time().tzinfo or ZoneInfo("UTC")
    lines = ["✅ Offene Aufgaben", ""]
    for task in tasks[:20]:
        due = task.get("due_date")
        due_text = ""
        if due:
            try:
                due_dt = datetime.fromisoformat(
                    due.replace("Z", "+00:00")
                ).astimezone(tz)
                due_text = f" · {due_dt.strftime('%d.%m.')}"
            except ValueError:
                pass
        icon = "▶" if task.get("status") == "doing" else "○"
        lines.append(
            f"{icon} #{task['id']} {task['title']}\n"
            f"   {task.get('project_title', 'Projekt')} · "
            f"{task.get('priority', 'normal')}{due_text}"
        )

    await reply_long(update, "\n".join(lines))


async def reminders_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    try:
        reminders = await backend_request(
            "GET",
            "/reminders",
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Erinnerungen konnten nicht geladen werden:\n{exc}"
        )
        return

    if not reminders:
        await update.effective_message.reply_text(
            "⏰ Keine aktiven Erinnerungen."
        )
        return

    tz = recap_time().tzinfo or ZoneInfo("UTC")
    lines = ["⏰ Erinnerungen", ""]
    for reminder in reminders[:20]:
        try:
            due_dt = datetime.fromisoformat(
                reminder["due_at"].replace("Z", "+00:00")
            ).astimezone(tz)
            due_text = due_dt.strftime("%d.%m.%Y %H:%M")
        except (ValueError, KeyError):
            due_text = reminder.get("due_at", "")
        repeat = reminder.get("repeat_rule")
        repeat_text = f" · {repeat}" if repeat else ""
        lines.append(
            f"- #{reminder['id']} {reminder['title']}\n"
            f"  {due_text}{repeat_text}"
        )

    await reply_long(update, "\n".join(lines))


async def remind_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    if len(context.args) < 2:
        await update.effective_message.reply_text(
            "Verwendung:\n"
            "/remind 18:30 Erinnerungstext\n"
            "oder\n"
            "/remind 2026-08-14 18:30 Erinnerungstext"
        )
        return

    tz = recap_time().tzinfo or ZoneInfo("UTC")
    now_local = datetime.now(tz)

    try:
        if len(context.args) >= 3 and len(context.args[0]) == 10:
            date_text = context.args[0]
            time_text = context.args[1]
            title = " ".join(context.args[2:]).strip()
            local_due = datetime.strptime(
                f"{date_text} {time_text}",
                "%Y-%m-%d %H:%M",
            ).replace(tzinfo=tz)
        else:
            time_text = context.args[0]
            title = " ".join(context.args[1:]).strip()
            parsed_time = datetime.strptime(time_text, "%H:%M").time()
            local_due = datetime.combine(
                now_local.date(),
                parsed_time,
                tzinfo=tz,
            )
            if local_due <= now_local:
                local_due += timedelta(days=1)
    except ValueError:
        instruction = " ".join(context.args).strip()
        try:
            result = await backend_request(
                "POST",
                "/assistant/actions",
                json={
                    "content": instruction,
                    "project_id": context.user_data.get("active_project_id"),
                },
            )
        except BackendError as exc:
            await update.effective_message.reply_text(
                "Zeitformat nicht erkannt und die natürliche Anweisung "
                f"konnte nicht ausgeführt werden:\n{exc}"
            )
            return

        await update.effective_message.reply_text(
            result.get("message") or "✅ Aktion ausgeführt."
        )
        return

    if not title:
        await update.effective_message.reply_text(
            "Bitte gib einen Erinnerungstext an."
        )
        return

    try:
        reminder = await backend_request(
            "POST",
            "/reminders",
            json={
                "title": title,
                "due_at": local_due.astimezone(timezone.utc).isoformat(),
            },
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Erinnerung konnte nicht angelegt werden:\n{exc}"
        )
        return

    await update.effective_message.reply_text(
        f"⏰ Erinnerung #{reminder['id']} gespeichert:\n"
        f"{local_due.strftime('%d.%m.%Y %H:%M')} – {title}"
    )


async def do_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    instruction = " ".join(context.args).strip()
    if not instruction:
        await update.effective_message.reply_text(
            "Verwendung:\n"
            "/do Erinnere mich morgen um 18 Uhr daran, das Backup zu prüfen\n"
            "/do Leg nächsten Samstag von 14 bis 16 Uhr einen Testtermin an"
        )
        return

    try:
        result = await backend_request(
            "POST",
            "/assistant/actions",
            json={
                "content": instruction,
                "project_id": context.user_data.get("active_project_id"),
            },
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Aktion konnte nicht ausgeführt werden:\n{exc}"
        )
        return

    await update.effective_message.reply_text(
        result.get("message") or "✅ Aktion ausgeführt."
    )


async def recap_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    await update.effective_chat.send_action(
        ChatAction.TYPING
    )

    try:
        recap = await backend_request(
            "GET",
            "/assistant/recap",
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Rückblick konnte nicht erstellt werden:\n{exc}"
        )
        return

    await reply_long(
        update,
        recap["content"],
    )



async def today_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    try:
        tz = ZoneInfo(DAILY_RECAP_TZ)
    except ZoneInfoNotFoundError:
        tz = ZoneInfo("Europe/Berlin")
    now_local = datetime.now(timezone.utc).astimezone(tz)
    date_key = now_local.date().isoformat()

    try:
        day = await backend_request(
            "GET",
            f"/calendar/day/{date_key}",
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Tagesübersicht konnte nicht geladen werden:\n{exc}"
        )
        return

    lines = [
        f"📅 Heute – {now_local.strftime('%d.%m.%Y')}",
        "",
        "Termine:",
    ]
    events = day.get("events") or []
    if events:
        for event in events[:10]:
            try:
                start = datetime.fromisoformat(
                    str(event.get("start_at", "")).replace("Z", "+00:00")
                ).astimezone(tz)
                end = datetime.fromisoformat(
                    str(event.get("end_at", "")).replace("Z", "+00:00")
                ).astimezone(tz)
                time_text = "ganztägig" if event.get("all_day") else f"{start:%H:%M}-{end:%H:%M}"
            except ValueError:
                time_text = "Termin"
            lines.append(f"- {time_text} · {event.get('title', 'Termin')}")
    else:
        lines.append("- keine festen Termine")

    lines.extend(["", "Wichtige Aufgaben:"])
    tasks = day.get("tasks") or []
    if tasks:
        for task in tasks[:8]:
            icon = "▶" if task.get("status") == "doing" else "○"
            lines.append(
                f"{icon} #{task.get('id')} {task.get('title')} "
                f"[{task.get('priority', 'normal')}]"
            )
    else:
        lines.append("- keine offenen Aufgaben")

    reminders = day.get("reminders") or []
    if reminders:
        lines.extend(["", "Erinnerungen:"])
        for reminder in reminders[:8]:
            try:
                due = datetime.fromisoformat(
                    str(reminder.get("due_at", "")).replace("Z", "+00:00")
                ).astimezone(tz)
                lines.append(f"- {due:%H:%M} · {reminder.get('title')}")
            except ValueError:
                lines.append(f"- {reminder.get('title')}")

    plan = day.get("plan")
    if plan:
        lines.extend(["", "✨ Tagesplan:", str(plan.get("summary") or "").strip()])
        for item in (plan.get("items") or [])[:8]:
            lines.append(
                f"- {item.get('start')}-{item.get('end')} · {item.get('title')}"
            )
    else:
        lines.extend(["", "Mit /plan kannst du freie Zeit automatisch planen lassen."])

    await reply_long(update, "\n".join(lines))


async def calendar_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    try:
        tz = ZoneInfo(DAILY_RECAP_TZ)
    except ZoneInfoNotFoundError:
        tz = ZoneInfo("Europe/Berlin")
    start_local = datetime.now(timezone.utc).astimezone(tz).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    end_local = start_local + timedelta(days=7)
    start_text = start_local.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    end_text = end_local.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

    try:
        events = await backend_request(
            "GET",
            f"/calendar/events?start={start_text}&end={end_text}",
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Kalender konnte nicht geladen werden:\n{exc}"
        )
        return

    if not events:
        await update.effective_message.reply_text(
            "📅 In den nächsten 7 Tagen stehen noch keine Termine im Assistant-Kalender."
        )
        return

    lines = ["📅 Nächste 7 Tage", ""]
    last_day = None
    for event in events[:25]:
        try:
            start = datetime.fromisoformat(
                str(event.get("start_at", "")).replace("Z", "+00:00")
            ).astimezone(tz)
            end = datetime.fromisoformat(
                str(event.get("end_at", "")).replace("Z", "+00:00")
            ).astimezone(tz)
        except ValueError:
            continue
        day_text = start.strftime("%a %d.%m.")
        if day_text != last_day:
            if last_day is not None:
                lines.append("")
            lines.append(day_text)
            last_day = day_text
        time_text = "ganztägig" if event.get("all_day") else f"{start:%H:%M}-{end:%H:%M}"
        lines.append(f"- {time_text} · {event.get('title', 'Termin')}")

    await reply_long(update, "\n".join(lines))


async def plan_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    try:
        tz = ZoneInfo(DAILY_RECAP_TZ)
    except ZoneInfoNotFoundError:
        tz = ZoneInfo("Europe/Berlin")
    date_key = datetime.now(timezone.utc).astimezone(tz).date().isoformat()
    instruction = " ".join(context.args).strip() or None

    await update.effective_chat.send_action(ChatAction.TYPING)
    try:
        plan = await backend_request(
            "POST",
            "/calendar/plan",
            json={
                "date_key": date_key,
                "instruction": instruction,
            },
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Tagesplan konnte nicht erstellt werden:\n{exc}"
        )
        return

    lines = [
        "✨ Tagesplan",
        "",
        str(plan.get("summary") or "").strip(),
        "",
    ]
    for item in plan.get("items") or []:
        icon = {
            "task": "✅",
            "focus": "🎯",
            "break": "☕",
            "note": "💡",
        }.get(str(item.get("kind")), "•")
        lines.append(
            f"{icon} {item.get('start')}-{item.get('end')} · {item.get('title')}"
        )
    lines.extend([
        "",
        "Im Web unter Kalender kannst du den Plan prüfen und die Fokusblöcke übernehmen.",
    ])
    await reply_long(update, "\n".join(lines))


async def news_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    try:
        news = await backend_request("GET", "/news/latest")
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Aktuelles konnte nicht geladen werden:\n{exc}"
        )
        return

    if not news:
        await update.effective_message.reply_text(
            "📰 Noch kein News-Lauf vorhanden. Starte im Web unter Aktuelles eine Aktualisierung."
        )
        return

    items = sorted(
        news.get("items") or [],
        key=lambda item: (
            int(item.get("personal_relevance_score") or 0),
            int(item.get("importance_score") or 0),
        ),
        reverse=True,
    )[:8]
    lines = ["📰 Aktuelles", str(news.get("overview") or "").strip(), ""]
    for item in items:
        category = NEWS_TOPIC_LABELS.get(str(item.get("category") or ""), "News")
        lines.extend([
            f"{category} · {item.get('headline', 'Meldung')}",
            str(item.get("summary") or "").strip(),
            f"Für dich: {item.get('personal_relevance_score', 0)}/10 · Wichtig: {item.get('importance_score', 0)}/10",
            str(item.get("source_url") or ""),
            "",
        ])
    await reply_long(update, "\n".join(lines).strip())


async def brief_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return
    await update.effective_chat.send_action(ChatAction.TYPING)
    try:
        brief = await backend_request(
            "POST",
            "/news/brief",
            json={"refresh_news": False},
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Daily Brief konnte nicht erstellt werden:\n{exc}"
        )
        return
    await reply_long(update, "☀️ Daily Brief\n\n" + str(brief.get("content") or ""))


async def open_idea_by_id(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    idea_id: int,
) -> None:
    try:
        idea = await backend_request(
            "GET",
            f"/ideas/{idea_id}",
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Idee konnte nicht geöffnet werden:\n{exc}"
        )
        return

    context.user_data["active_idea_id"] = idea_id

    await reply_long(
        update,
        format_idea(idea),
    )

    await update.effective_message.reply_text(
        f"💬 Idee #{idea_id} ist jetzt aktiv.",
        reply_markup=idea_keyboard(idea),
    )


async def open_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    if not context.args:
        await update.effective_message.reply_text(
            "Verwendung:\n/open ID"
        )
        return

    try:
        idea_id = int(context.args[0])
    except ValueError:
        await update.effective_message.reply_text(
            "Die ID muss eine Zahl sein."
        )
        return

    await open_idea_by_id(
        update,
        context,
        idea_id,
    )


async def show_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    idea_id = context.user_data.get(
        "active_idea_id"
    )

    if idea_id is None:
        await update.effective_message.reply_text(
            "Aktuell ist keine Idee geöffnet."
        )
        return

    await open_idea_by_id(
        update,
        context,
        int(idea_id),
    )


async def close_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    idea_id = context.user_data.pop(
        "active_idea_id",
        None,
    )
    project_id = context.user_data.pop(
        "active_project_id",
        None,
    )

    if idea_id is None and project_id is None:
        await update.effective_message.reply_text(
            "Es war keine Idee oder kein Projekt geöffnet."
        )
        return

    if idea_id is not None:
        await update.effective_message.reply_text(
            f"✅ Idee #{idea_id} geschlossen."
        )
    else:
        await update.effective_message.reply_text(
            f"✅ Projekt #{project_id} geschlossen."
        )


async def handle_voice(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    message = update.effective_message

    if message is None or message.voice is None:
        return

    await update.effective_chat.send_action(
        ChatAction.TYPING
    )

    try:
        telegram_file = await context.bot.get_file(
            message.voice.file_id
        )
        data = bytes(
            await telegram_file.download_as_bytearray()
        )
        text = await transcribe_voice(data)
    except Exception as exc:
        logger.exception(
            "Voice transcription failed"
        )
        await message.reply_text(
            f"❌ Sprachnachricht konnte nicht verarbeitet werden:\n{exc}"
        )
        return

    await message.reply_text(
        f"🎙 Erkannt:\n{text}"
    )

    if os.getenv("FEATURE_LEGACY_ENABLED", "false").lower() not in {"true", "yes", "1"}:
        try:
            answer = await backend_request("POST", "/telegram/chat", json={"content": text})
            await reply_long(update, answer.get("message") or "Keine Antwort.")
        except BackendError as exc:
            await message.reply_text(f"❌ Alltagshelfer konnte nicht antworten: {exc}")
        return

    await create_idea(
        update,
        context,
        text,
    )


async def handle_text(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    message = update.effective_message

    if message is None or message.text is None:
        return

    text = message.text.strip()

    if os.getenv("FEATURE_LEGACY_ENABLED", "false").lower() not in {"true", "yes", "1"}:
        if not text:
            return
        await update.effective_chat.send_action(ChatAction.TYPING)
        try:
            answer = await backend_request("POST", "/telegram/chat", json={"content": text})
            await reply_long(update, answer.get("message") or "Keine Antwort.")
        except BackendError as exc:
            await message.reply_text(f"❌ Alltagshelfer konnte nicht antworten: {exc}")
        return

    if text.lower().startswith("idee:"):
        await create_idea(
            update,
            context,
            text[5:].strip(),
        )
        return

    idea_id = context.user_data.get(
        "active_idea_id"
    )
    project_id = context.user_data.get(
        "active_project_id"
    )

    await update.effective_chat.send_action(
        ChatAction.TYPING
    )

    if idea_id is not None:
        try:
            result = await backend_request(
                "POST",
                f"/ideas/{idea_id}/chat",
                json={
                    "content": text,
                },
            )
        except BackendError as exc:
            await message.reply_text(
                f"❌ KI-Anfrage fehlgeschlagen:\n{exc}"
            )
            return

        await reply_long(
            update,
            result["assistant_message"]["content"],
        )
        return

    if project_id is not None:
        try:
            result = await backend_request(
                "POST",
                f"/projects/{project_id}/chat",
                json={
                    "content": text,
                },
            )
        except BackendError as exc:
            await message.reply_text(
                f"❌ Projekt-KI fehlgeschlagen:\n{exc}"
            )
            return

        await reply_long(
            update,
            result["assistant_message"]["content"],
        )
        return

    await message.reply_text(
        "Aktuell ist keine Idee oder kein Projekt geöffnet.\n\n"
        "Projekt öffnen: /project ID\n"
        "Idee öffnen: /ideas\n"
        "Direkte Aktion: /do ...\n"
        "Neue Idee: Idee: ..."
    )


async def handle_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    query = update.callback_query

    if query is None or not query.data:
        return

    await query.answer()

    parts = query.data.split(":")
    action = parts[0]

    try:
        if action == "open":
            idea_id = int(parts[1])
            idea = await backend_request(
                "GET",
                f"/ideas/{idea_id}",
            )
            context.user_data["active_idea_id"] = idea_id
            await query.message.reply_text(
                format_idea(idea),
                reply_markup=idea_keyboard(idea),
            )
            return

        if action == "main":
            idea_id = int(parts[1])
            idea = await backend_request(
                "GET",
                f"/ideas/{idea_id}",
            )
            await query.edit_message_reply_markup(
                reply_markup=idea_keyboard(idea),
            )
            return

        if action == "fav":
            idea_id = int(parts[1])
            idea = await backend_request(
                "GET",
                f"/ideas/{idea_id}",
            )
            updated = await backend_request(
                "PATCH",
                f"/ideas/{idea_id}",
                json={
                    "is_favorite": not bool(
                        idea.get("is_favorite")
                    )
                },
            )
            await query.edit_message_reply_markup(
                reply_markup=idea_keyboard(updated),
            )
            return

        if action == "archive":
            idea_id = int(parts[1])
            idea = await backend_request(
                "GET",
                f"/ideas/{idea_id}",
            )
            restore = idea.get("status") == "archived"
            updated = await backend_request(
                "PATCH",
                f"/ideas/{idea_id}",
                json={
                    "status": "inbox" if restore else "archived",
                },
            )
            await query.edit_message_reply_markup(
                reply_markup=idea_keyboard(updated),
            )
            await query.message.reply_text(
                "✅ Idee wieder in der Inbox."
                if restore
                else "📦 Idee archiviert."
            )
            return

        if action == "statusmenu":
            idea_id = int(parts[1])
            await query.edit_message_reply_markup(
                reply_markup=status_keyboard(idea_id),
            )
            return

        if action == "status":
            idea_id = int(parts[1])
            status_value = parts[2]
            updated = await backend_request(
                "PATCH",
                f"/ideas/{idea_id}",
                json={
                    "status": status_value,
                },
            )
            await query.edit_message_reply_markup(
                reply_markup=idea_keyboard(updated),
            )
            await query.message.reply_text(
                f"✅ Status: {STATUS_LABELS.get(status_value, status_value)}"
            )
            return

        if action == "aimenu":
            idea_id = int(parts[1])
            await query.edit_message_reply_markup(
                reply_markup=ai_keyboard(idea_id),
            )
            return

        if action == "ai":
            idea_id = int(parts[1])
            mode = parts[2]
            await query.message.chat.send_action(
                ChatAction.TYPING
            )
            output = await backend_request(
                "POST",
                f"/ideas/{idea_id}/ai/{mode}",
                json={
                    "instruction": None,
                },
            )
            await send_long_to_chat(
                context.bot,
                query.message.chat_id,
                f"✨ {AI_MODE_LABELS.get(mode, mode)}\n\n{output['content']}",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton(
                        "← Aktionen",
                        callback_data=f"main:{idea_id}",
                    )
                ]]),
            )
            return

        if action == "researchmenu":
            idea_id = int(parts[1])
            await query.edit_message_reply_markup(
                reply_markup=research_keyboard(idea_id),
            )
            return

        if action == "research":
            idea_id = int(parts[1])
            mode = parts[2]
            await query.message.chat.send_action(
                ChatAction.TYPING
            )
            run = await backend_request(
                "POST",
                f"/ideas/{idea_id}/research",
                json={
                    "mode": mode,
                    "query": None,
                },
            )
            lines = [
                "🔬 Deep Research" if mode == "deep" else "🔎 Kurze Recherche",
                "",
                run["summary"],
                "",
                f"Quellen: {len(run['sources'])}",
            ]
            for index, source in enumerate(
                run["sources"][:8],
                start=1,
            ):
                lines.append(
                    f"[{index}] {source['title']}\n{source['url']}"
                )
            await send_long_to_chat(
                context.bot,
                query.message.chat_id,
                "\n".join(lines),
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton(
                        "← Aktionen",
                        callback_data=f"main:{idea_id}",
                    )
                ]]),
            )
            return

        if action == "project":
            idea_id = int(parts[1])
            project = await backend_request(
                "POST",
                f"/projects/from-idea/{idea_id}",
            )
            await query.message.reply_text(
                f"🔨 Projekt #{project['id']} erstellt/geöffnet:\n{project['title']}"
            )
            return

    except (BackendError, ValueError, IndexError) as exc:
        await query.message.reply_text(
            f"❌ Aktion fehlgeschlagen:\n{exc}"
        )


async def scheduled_reminders(
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    try:
        reminders = await backend_request(
            "GET",
            "/reminders/due",
        )
    except BackendError as exc:
        logger.warning("Reminder check failed: %s", exc)
        return

    for reminder in reminders:
        text = "⏰ Erinnerung\n\n" + reminder["title"]
        if reminder.get("message"):
            text += "\n\n" + reminder["message"]

        delivered = False
        for user_id in ALLOWED_USER_IDS:
            try:
                await send_long_to_chat(
                    context.bot,
                    user_id,
                    text,
                )
                delivered = True
            except Exception:
                logger.exception(
                    "Could not send reminder %s to %s",
                    reminder.get("id"),
                    user_id,
                )

        if delivered:
            # Push before advancing a repeating reminder: worker may run slightly later.
            try:
                await backend_request("POST", f"/push/internal/reminder/{reminder['id']}")
            except BackendError as exc:
                logger.warning("Push reminder dispatch failed: %s", exc)
            try:
                await backend_request(
                    "POST",
                    f"/reminders/{reminder['id']}/delivered",
                )
            except BackendError as exc:
                logger.warning(
                    "Could not mark reminder %s delivered: %s",
                    reminder.get("id"),
                    exc,
                )


async def link_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return
    if not context.args or len(context.args) != 1:
        await update.effective_message.reply_text(
            "Öffne Alltagshelfer → Einstellungen → Morgenbriefing, "
            "erstelle dort einen Verbindungscode und sende /link CODE."
        )
        return
    code = context.args[0].strip()
    if not 10 <= len(code) <= 60:
        await update.effective_message.reply_text("Ungültiges Code-Format.")
        return
    try:
        response = await backend_request(
            "POST", "/morning-brief/internal/link",
            json={"code": code, "telegram_chat_id": update.effective_chat.id},
        )
    except BackendError as exc:
        await update.effective_message.reply_text(f"❌ Verknüpfung fehlgeschlagen: {exc}")
        return
    await update.effective_message.reply_text(
        "✅ Mit Alltagshelfer verbunden. "
        "Aktiviere jetzt unter Einstellungen → Morgenbriefing die tägliche Zustellung. "
        "Mit /morgen kannst du jederzeit einen aktuellen Überblick abrufen."
    )


async def morgen_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return
    try:
        overview = await backend_request(
            "POST", "/morning-brief/internal/manual",
            json={"telegram_chat_id": update.effective_chat.id},
        )
    except BackendError as exc:
        await update.effective_message.reply_text(f"❌ {exc}")
        return
    await send_long_to_chat(
        context.bot, update.effective_chat.id,
        str(overview.get("content") or "Heute liegen noch keine Daten vor."),
    )


async def scheduled_morning_brief(
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    try:
        items = await backend_request("POST", "/morning-brief/internal/due")
    except BackendError as exc:
        logger.warning("Morning brief check failed: %s", exc)
        return
    for item in items:
        chat_id = item.get("telegram_chat_id")
        success = False
        # Defense in depth: even a linked account must remain on the bot
        # operator's explicit private chat allowlist.
        if chat_id not in ALLOWED_USER_IDS:
            logger.warning("Morning brief recipient not in allowlist")
        else:
            try:
                await send_long_to_chat(
                    context.bot,
                    chat_id,
                    str(item.get("content") or "Keine Daten vorhanden.")[:3500],
                )
                success = True
            except Exception:
                logger.exception("Morning brief delivery failed")
        try:
            await backend_request(
                "POST", "/morning-brief/internal/result",
                json={
                    "user_id": item["user_id"],
                    "claim_token": item["claim_token"],
                    "success": success,
                },
            )
        except BackendError as exc:
            logger.warning("Could not acknowledge morning briefing: %s", exc)


async def scheduled_daily_brief(
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    try:
        brief = await backend_request("GET", "/news/brief/telegram-due")
    except BackendError as exc:
        logger.warning("Daily brief check failed: %s", exc)
        return

    if not brief:
        return

    delivered = False
    for user_id in ALLOWED_USER_IDS:
        try:
            await send_long_to_chat(
                context.bot,
                user_id,
                "☀️ Daily Brief\n\n" + str(brief.get("content") or ""),
            )
            delivered = True
        except Exception:
            logger.exception("Could not send daily brief to %s", user_id)

    if delivered:
        try:
            await backend_request("POST", "/news/brief/telegram-sent")
        except BackendError as exc:
            logger.warning("Could not mark daily brief delivered: %s", exc)


async def scheduled_recap(
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    try:
        recap = await backend_request(
            "GET",
            "/assistant/recap",
        )
    except BackendError as exc:
        logger.warning(
            "Scheduled recap failed: %s",
            exc,
        )
        return

    for user_id in ALLOWED_USER_IDS:
        try:
            await send_long_to_chat(
                context.bot,
                user_id,
                "🌙 Tagesrückblick\n\n"
                + recap["content"],
            )
        except Exception:
            logger.exception(
                "Could not send recap to %s",
                user_id,
            )



async def business_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    try:
        opportunities = await backend_request(
            "GET",
            "/business/opportunities",
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Businesschancen konnten nicht geladen werden:\n{exc}"
        )
        return

    active = [
        item
        for item in opportunities
        if item.get("status") != "rejected"
    ]

    if not active:
        await update.effective_message.reply_text(
            "💼 Noch keine Businesschancen. Nutze /businessidea oder /radar."
        )
        return

    lines = ["💼 Businesschancen", ""]
    for item in active[:10]:
        source = "📡" if item.get("source") == "radar" else "✨"
        lines.append(
            f"{source} #{item['id']} {item['title']} – "
            f"{item.get('total_score', 0)}/10 "
            f"[{item.get('recommendation', 'watch')}]"
        )

    await reply_long(update, "\n".join(lines))


async def businessidea_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    focus = " ".join(context.args).strip()
    await update.effective_chat.send_action(ChatAction.TYPING)

    try:
        opportunities = await backend_request(
            "POST",
            "/business/generate",
            json={
                "focus": focus or None,
                "count": 3,
            },
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Businessideen konnten nicht erstellt werden:\n{exc}"
        )
        return

    lines = [
        "✨ Neue Businessideen",
        "Marktannahmen sind noch Hypothesen. Für aktuelle Signale nutze /radar.",
        "",
    ]
    for item in opportunities:
        lines.extend([
            f"#{item['id']} {item['title']} – {item['total_score']}/10",
            str(item.get("tagline") or ""),
            f"Empfehlung: {item.get('recommendation', 'watch')}",
            "",
        ])

    await reply_long(update, "\n".join(lines).strip())


async def radar_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if await reject_if_unauthorized(update):
        return

    focus = " ".join(context.args).strip() or "KI Software Automatisierung"
    await update.effective_chat.send_action(ChatAction.TYPING)

    try:
        result = await backend_request(
            "POST",
            "/business/radar",
            json={
                "focus": focus,
                "count": 3,
            },
        )
    except BackendError as exc:
        await update.effective_message.reply_text(
            f"❌ Opportunity Radar fehlgeschlagen:\n{exc}"
        )
        return

    run = result.get("run") or {}
    opportunities = result.get("opportunities") or []
    lines = [
        "📡 Opportunity Radar",
        str(run.get("summary") or "Scan abgeschlossen."),
        "",
    ]
    for item in opportunities:
        lines.extend([
            f"#{item['id']} {item['title']} – {item['total_score']}/10",
            str(item.get("tagline") or ""),
            f"Empfehlung: {item.get('recommendation', 'watch')}",
            "",
        ])

    await reply_long(update, "\n".join(lines).strip())

def recap_time() -> time:
    try:
        hour_text, minute_text = DAILY_RECAP_TIME.split(
            ":",
            1,
        )
        hour = int(hour_text)
        minute = int(minute_text)
    except (ValueError, AttributeError):
        hour = 20
        minute = 30

    try:
        tz = ZoneInfo(DAILY_RECAP_TZ)
    except ZoneInfoNotFoundError:
        tz = ZoneInfo("UTC")

    return time(
        hour=hour,
        minute=minute,
        tzinfo=tz,
    )


async def error_handler(
    update: object,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    logger.exception(
        "Unhandled Telegram bot error",
        exc_info=context.error,
    )


async def post_init(
    application: Application,
) -> None:
    commands = [
        BotCommand("idea", "Neue Idee speichern"),
        BotCommand("ideas", "Aktive Ideen mit Buttons"),
        BotCommand("archive", "Archivierte Ideen anzeigen"),
        BotCommand("projects", "Projekte anzeigen"),
        BotCommand("project", "Projekt mit Aufgaben anzeigen"),
        BotCommand("task", "Aufgabe zu Projekt anlegen"),
        BotCommand("calendar", "Termine der nächsten 7 Tage"),
        BotCommand("today", "Heutigen Tag anzeigen"),
        BotCommand("plan", "Heutige freie Zeit planen"),
        BotCommand("tasks", "Offene Aufgaben anzeigen"),
        BotCommand("reminders", "Erinnerungen anzeigen"),
        BotCommand("do", "Natürliche Aktion ausführen"),
        BotCommand("remind", "Erinnerung anlegen"),
        BotCommand("recap", "Tagesrückblick erstellen"),
        BotCommand("business", "Businesschancen anzeigen"),
        BotCommand("businessidea", "Businessideen generieren"),
        BotCommand("radar", "Opportunity Radar starten"),
        BotCommand("news", "Aktuelle Nachrichten anzeigen"),
        BotCommand("brief", "Persönlichen Daily Brief erstellen"),
        BotCommand("analyze", "Aktive Idee grundlegend ausarbeiten"),
        BotCommand("open", "Idee öffnen"),
        BotCommand("show", "Aktive Idee anzeigen"),
        BotCommand("close", "Aktive Idee schließen"),
        BotCommand("whoami", "Telegram-ID anzeigen"),
        BotCommand("link", "Mit Alltagshelfer-Konto verbinden"),
        BotCommand("morgen", "Persönliches Morgenbriefing anzeigen"),
    ]
    if not os.getenv("FEATURE_LEGACY_ENABLED", "false").lower() in {"true", "yes", "1"}:
        commands = [item for item in commands if item.command in {
            "task", "calendar", "today", "tasks", "reminders", "do", "remind", "whoami", "link", "morgen"
        }]
    await application.bot.set_my_commands(commands)

    legacy_enabled = os.getenv("FEATURE_LEGACY_ENABLED", "false").lower() in {"true", "yes", "1"}
    if application.job_queue is not None:
        application.job_queue.run_repeating(
            scheduled_reminders,
            interval=60,
            first=10,
            name="reminder-check",
        )
        logger.info("Reminder delivery check scheduled every 60 seconds")
        application.job_queue.run_repeating(
            scheduled_morning_brief,
            interval=60,
            first=25,
            name="morning-brief-check",
        )
        logger.info("Morning brief check scheduled every 60 seconds (opt-in only)")
        if legacy_enabled:
            application.job_queue.run_repeating(
                scheduled_daily_brief,
                interval=60,
                first=20,
                name="daily-brief-check",
            )
            logger.info("Daily brief delivery check scheduled every 60 seconds")
    else:
        logger.warning("JobQueue not available; reminder and daily brief delivery disabled")

    if DAILY_RECAP_ENABLED and legacy_enabled:
        if application.job_queue is None:
            logger.warning(
                "JobQueue not available; scheduled recap disabled"
            )
        else:
            application.job_queue.run_daily(
                scheduled_recap,
                time=recap_time(),
                name="daily-recap",
            )
            logger.info(
                "Daily recap scheduled for %s (%s)",
                DAILY_RECAP_TIME,
                DAILY_RECAP_TZ,
            )

    logger.info("Telegram bot started")


def main() -> None:
    application = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    application.add_handler(
        CommandHandler("start", start)
    )
    application.add_handler(
        CommandHandler("whoami", whoami)
    )
    application.add_handler(CommandHandler("link", link_command))
    application.add_handler(CommandHandler("morgen", morgen_command))
    application.add_handler(
        CommandHandler("idea", idea_command)
    )
    application.add_handler(
        CommandHandler("analyze", analyze_command)
    )
    application.add_handler(
        CommandHandler("ideas", ideas_command)
    )
    application.add_handler(
        CommandHandler("archive", archive_command)
    )
    application.add_handler(
        CommandHandler("projects", projects_command)
    )
    application.add_handler(
        CommandHandler("project", project_command)
    )
    application.add_handler(
        CommandHandler("task", task_command)
    )
    application.add_handler(
        CommandHandler("calendar", calendar_command)
    )
    application.add_handler(
        CommandHandler("today", today_command)
    )
    application.add_handler(
        CommandHandler("plan", plan_command)
    )
    application.add_handler(
        CommandHandler("tasks", tasks_command)
    )
    application.add_handler(
        CommandHandler("reminders", reminders_command)
    )
    application.add_handler(
        CommandHandler("remind", remind_command)
    )
    application.add_handler(
        CommandHandler("do", do_command)
    )
    application.add_handler(
        CommandHandler("recap", recap_command)
    )
    application.add_handler(
        CommandHandler("business", business_command)
    )
    application.add_handler(
        CommandHandler("businessidea", businessidea_command)
    )
    application.add_handler(
        CommandHandler("radar", radar_command)
    )
    application.add_handler(
        CommandHandler("news", news_command)
    )
    application.add_handler(
        CommandHandler("brief", brief_command)
    )
    application.add_handler(
        CommandHandler("open", open_command)
    )
    application.add_handler(
        CommandHandler("show", show_command)
    )
    application.add_handler(
        CommandHandler("close", close_command)
    )
    application.add_handler(
        CallbackQueryHandler(handle_callback)
    )
    application.add_handler(
        MessageHandler(
            filters.VOICE,
            handle_voice,
        )
    )
    application.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_text,
        )
    )

    application.add_error_handler(
        error_handler
    )

    application.run_polling(
        drop_pending_updates=True
    )


if __name__ == "__main__":
    main()
