from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os
import re
import time
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.auth import require_user
from app.database import get_db
from app.models import (
    AssistantConversation,
    AssistantMessage,
    AssistantPendingAction,
    BusinessOpportunity,
    CalendarEvent,
    Idea,
    NewsItem,
    NewsRun,
    Note,
    Project,
    ProjectTask,
    Reminder,
    User,
)
from app.schemas import (
    AssistantConfirmationRead,
    AssistantConversationRead,
    AssistantConversationRename,
    AssistantExecutedActionRead,
    CentralAssistantChatRequest,
    CentralAssistantChatResponse,
    CentralAssistantMessageRead,
    MemorySearchResult,
)
from app.services.action_intent import plan_explicit_actions
from app.services.ai import AIServiceError, plain_completion
from app.services.ai_providers import ProviderError, complete_text
from app.routes.ai_models import get_selected_model, record_metric
from app.services.assistant_lifecycle import (
    execute_lifecycle_action,
    plan_lifecycle_action,
)
from app.services.memory_context import (
    get_calendar_preference,
    get_timezone,
    structured_memory_context,
)
from app.services.project_actions import execute_project_actions, format_action_results
from app.services.proxmenux_context import homelab_context
from app.services.daily import get_or_create_inbox_project


router = APIRouter(
    prefix="/assistant/chat",
    tags=["assistant"],
)

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(require_user)]


CENTRAL_SYSTEM_PROMPT = """
Du bist der zentrale persoenliche Assistent des Benutzers.
Du bekommst kompakte Daten aus Kalender, Aufgaben, Erinnerungen und optional Homelab.

Deine Rolle:
- Antworte auf Deutsch, praktisch und direkt.
- Konzentriere dich auf Termine, Aufgaben, Erinnerungen und Homelab.
- Verwende fuer Fakten nur die gelieferten Daten. Erfinde keine Termine, Aufgaben, Projekte,
  Dokumentinhalte, News oder Entscheidungen.
- Wenn Quellen vorhanden sind, verweise bei wichtigen Aussagen mit [1], [2] usw. darauf.
- Fuer Projekt-Dokumente verwende zusaetzlich die gelieferten Quellenkennungen wie [DOC3-A2].
- Wenn Daten fehlen, sage das klar.
- Behaupte niemals, etwas in der App geaendert zu haben. Echte Aenderungen werden vor deiner
  Antwort von einer separaten Aktionsschicht ausgefuehrt und dann separat bestaetigt.
- Bei Planung priorisiere wenige konkrete naechste Schritte statt langer Wunschlisten.
- Bei aktuellen Nachrichten verwende nur die gelieferten NEWS-Daten.
- Halte Antworten normalerweise kompakt; ausfuehrlicher nur wenn die Frage es verlangt.
"""


def _tz() -> ZoneInfo:
    try:
        return ZoneInfo(os.getenv("ASSISTANT_TIMEZONE", "Europe/Berlin"))
    except ZoneInfoNotFoundError:
        return ZoneInfo("Europe/Berlin")


def _message_read(row: AssistantMessage) -> CentralAssistantMessageRead:
    sources = [MemorySearchResult(**item) for item in (row.sources or [])]
    actions = [AssistantExecutedActionRead(**item) for item in (row.actions or [])]
    confirmation = AssistantConfirmationRead(**row.confirmation) if row.confirmation else None
    return CentralAssistantMessageRead(
        id=row.id,
        role=row.role,
        content=row.content,
        sources=sources,
        actions=actions,
        confirmation=confirmation,
        created_at=row.created_at,
    )


def _save_message(
    db: Session,
    user: User,
    role: str,
    content: str,
    *,
    sources: list[MemorySearchResult] | None = None,
    actions: list[AssistantExecutedActionRead] | None = None,
    confirmation: dict | None = None,
    conversation_id: int | None = None,
) -> AssistantMessage:
    row = AssistantMessage(
        user_id=user.id,
        conversation_id=conversation_id,
        role=role,
        content=content,
        sources=[item.model_dump(mode="json") for item in (sources or [])],
        actions=[item.model_dump(mode="json") for item in (actions or [])],
        confirmation=confirmation,
    )
    db.add(row)
    db.flush()
    return row


def _history(
    db: Session, user: User, limit: int = 20,
    conversation_id: int | None = None,
) -> list[dict[str, str]]:
    query = select(AssistantMessage).where(AssistantMessage.user_id == user.id)
    if conversation_id is not None:
        query = query.where(AssistantMessage.conversation_id == conversation_id)
    rows = list(db.scalars(query.order_by(AssistantMessage.id.desc()).limit(limit)).all())
    rows.reverse()
    return [{"role": row.role, "content": row.content} for row in rows]


def _looks_like_action(text: str) -> bool:
    normalized = " ".join(text.lower().split())
    patterns = (
        r"\btrag(?:e)?\b",
        r"\beintragen\b",
        r"\berstell(?:e)?\b",
        r"\banlegen\b",
        r"\bleg(?:e)?\b.+\ban\b",
        r"\bspeicher(?:e)?\b",
        r"\berinner(?:e)?\b",
        r"\barchivier\w*\b",
        r"\bl[oö]sch\w*\b",
        r"\berledigt\b",
        r"\babhak\w*\b",
        r"\bwiederherstell\w*\b",
        r"\bwieder\s*[oö]ffn\w*\b",
    )
    return any(re.search(pattern, normalized) for pattern in patterns)


def _resolve_project(db: Session, text: str, explicit_project_id: int | None) -> Project | None:
    if explicit_project_id is not None:
        return db.get(Project, explicit_project_id)

    match = re.search(r"projekt\s*#?\s*(\d+)", text, flags=re.IGNORECASE)
    if match:
        return db.get(Project, int(match.group(1)))

    projects = list(db.scalars(select(Project).where(Project.status != "archived").order_by(Project.updated_at.desc())).all())
    normalized = text.lower()
    matches = [project for project in projects if project.title.lower() in normalized]
    return matches[0] if len(matches) == 1 else None


def _project_context(db: Session, project: Project | None) -> str:
    if project is None:
        return "Kein Projekt explizit ausgewaehlt."
    tasks = list(
        db.scalars(
            select(ProjectTask)
            .where(ProjectTask.project_id == project.id, ProjectTask.status != "archived")
            .order_by(ProjectTask.status, ProjectTask.priority.desc(), ProjectTask.id)
            .limit(15)
        ).all()
    )
    task_lines = [
        f"- #{task.id} [{task.status}/{task.priority}] {task.title}"
        + (f" | faellig {task.due_date.isoformat()}" if task.due_date else "")
        for task in tasks
    ]
    return "\n".join([
        f"Projekt #{project.id}: {project.title}",
        f"Status: {project.status}",
        f"Ziel: {project.goal or '-'}",
        f"Beschreibung: {project.description or '-'}",
        "Aufgaben:",
        *(task_lines or ["- keine"]),
    ])


def _snapshot(db: Session) -> str:
    pref = get_calendar_preference(db)
    tz = get_timezone(pref)
    now = datetime.now(timezone.utc)
    local_now = now.astimezone(tz)
    local_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    local_end = local_start + timedelta(days=1)
    day_start = local_start.astimezone(timezone.utc)
    day_end = local_end.astimezone(timezone.utc)

    events = list(db.scalars(
        select(CalendarEvent)
        .where(CalendarEvent.end_at > day_start, CalendarEvent.start_at < day_end)
        .order_by(CalendarEvent.start_at)
        .limit(12)
    ).all())
    from app.services.daily import INBOX_PROJECT_TITLE
    tasks = list(db.scalars(
        select(ProjectTask).join(Project)
        .where(ProjectTask.status.in_(["todo", "doing"]), Project.title == INBOX_PROJECT_TITLE)
        .order_by(ProjectTask.due_date.asc().nullslast(), ProjectTask.priority.desc(), ProjectTask.id)
        .limit(12)
    ).all())
    reminders = list(db.scalars(
        select(Reminder)
        .where(Reminder.status == "pending")
        .order_by(Reminder.due_at)
        .limit(8)
    ).all())
    notes = list(db.scalars(
        select(Note).outerjoin(Project).where(or_(
            Note.project_id.is_(None), Project.title == INBOX_PROJECT_TITLE,
        )).order_by(Note.is_pinned.desc(), Note.updated_at.desc()).limit(5)
    ).all())
    legacy = os.getenv("FEATURE_LEGACY_ENABLED", "false").lower() in {"true", "1", "yes"}
    if legacy:
        projects = list(db.scalars(select(Project).where(Project.status.in_(["planning", "active", "paused"])).limit(6)).all())
        inbox_count = db.scalar(select(func.count(Idea.id)).where(Idea.status == "inbox")) or 0
        opportunity = db.scalar(select(BusinessOpportunity).where(BusinessOpportunity.status != "rejected").limit(1))
    else:
        projects, inbox_count, opportunity = [], 0, None

    lines = [f"Lokale Zeit: {local_now.strftime('%d.%m.%Y %H:%M')} ({pref.timezone})"]
    lines.append("Heutige Termine:")
    for event in events:
        start = event.start_at.astimezone(tz).strftime("%H:%M")
        end = event.end_at.astimezone(tz).strftime("%H:%M")
        lines.append(f"- {start}-{end} {event.title}" + (f" @ {event.location}" if event.location else ""))
    if not events:
        lines.append("- keine")

    lines.append("Persoenliche Aufgaben:")
    for task in tasks:
        due = task.due_date.astimezone(tz).strftime("%d.%m. %H:%M") if task.due_date else "ohne Termin"
        lines.append(f"- #{task.id} {task.title} [{task.status}/{task.priority}] | {due}")
    if not tasks:
        lines.append("- keine")

    lines.append("Naechste Erinnerungen:")
    for reminder in reminders:
        lines.append(f"- #{reminder.id} {reminder.due_at.astimezone(tz).strftime('%d.%m. %H:%M')} {reminder.title}")
    if not reminders:
        lines.append("- keine")

    lines.append("Letzte persoenliche Notizen (maximal 5):")
    for note in notes:
        lines.append(f"- {note.title}: {(note.content or '')[:150]}")
    if not notes:
        lines.append("- keine")

    if os.getenv("FEATURE_LEGACY_ENABLED", "false").lower() in {"true", "1", "yes"}:
        lines.append("Aktive Projekte:")
    for project in projects:
        lines.append(f"- #{project.id} {project.title} [{project.status}]")
    if not projects and os.getenv("FEATURE_LEGACY_ENABLED", "false").lower() in {"true", "1", "yes"}:
        lines.append("- keine")

    if os.getenv("FEATURE_LEGACY_ENABLED", "false").lower() in {"true", "1", "yes"}:
        lines.append(f"Ideen-Inbox: {inbox_count}")
    if opportunity is not None:
        lines.append(f"Staerkste Businesschance: #{opportunity.id} {opportunity.title} ({opportunity.total_score:.1f}/10)")
    return "\n".join(lines)


def _news_context(db: Session, query: str) -> str:
    normalized = query.lower()
    if not any(word in normalized for word in ("news", "nachricht", "aktuell", "heute passiert", "technik-szene", "ki-news")):
        return ""
    latest_run = db.scalar(select(NewsRun).order_by(NewsRun.created_at.desc()).limit(1))
    if latest_run is None:
        return "NEWS: Kein gespeicherter News-Lauf vorhanden."
    items = list(db.scalars(
        select(NewsItem)
        .where(NewsItem.news_run_id == latest_run.id)
        .order_by(NewsItem.personal_relevance_score.desc(), NewsItem.importance_score.desc())
        .limit(8)
    ).all())
    lines = [f"NEWS-LAUF: {latest_run.created_at.isoformat()}"]
    for item in items:
        bullets = "; ".join((item.bullet_points or [])[:3])
        lines.append(
            f"- [{item.category}] {item.headline} | Wichtig {item.importance_score}/10 | "
            f"Relevant {item.personal_relevance_score}/10 | {bullets or item.summary[:350]} | Quelle: {item.source_title}"
        )
    return "\n".join(lines)


def _create_pending_delete(db: Session, user: User, plan) -> AssistantConfirmationRead:
    pending = AssistantPendingAction(
        user_id=user.id,
        action_type=plan.action,
        entity_type=plan.entity_type,
        entity_id=plan.entity_id,
        title=plan.title,
        status="pending",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
    )
    db.add(pending)
    db.flush()
    return AssistantConfirmationRead(
        id=pending.id,
        status="pending",
        action_type=pending.action_type,
        entity_type=pending.entity_type,
        entity_id=pending.entity_id,
        title=pending.title,
        prompt=f"{pending.title} wirklich endgueltig loeschen?",
        expires_at=pending.expires_at,
    )


def _owned_conversation(db: Session, user: User, conversation_id: int) -> AssistantConversation:
    conversation = db.get(AssistantConversation, conversation_id)
    if conversation is None or conversation.user_id != user.id:
        raise HTTPException(status_code=404, detail="Chat nicht gefunden")
    return conversation


@router.get("/conversations", response_model=list[AssistantConversationRead])
def list_conversations(db: DbSession, user: CurrentUser):
    # Never return empty conversations: drafts are client-side until first message.
    rows = db.execute(
        select(AssistantConversation, func.count(AssistantMessage.id))
        .join(AssistantMessage, AssistantMessage.conversation_id == AssistantConversation.id)
        .where(AssistantConversation.user_id == user.id)
        .group_by(AssistantConversation.id)
        .order_by(AssistantConversation.updated_at.desc(), AssistantConversation.id.desc())
        .limit(80)
    ).all()
    return [AssistantConversationRead(
        id=conversation.id, title=conversation.title,
        created_at=conversation.created_at, updated_at=conversation.updated_at,
        message_count=count,
    ) for conversation, count in rows]


@router.get("/conversations/{conversation_id}/messages", response_model=list[CentralAssistantMessageRead])
def list_conversation_messages(conversation_id: int, db: DbSession, user: CurrentUser):
    _owned_conversation(db, user, conversation_id)
    rows = list(db.scalars(
        select(AssistantMessage)
        .where(AssistantMessage.conversation_id == conversation_id, AssistantMessage.user_id == user.id)
        .order_by(AssistantMessage.id.desc()).limit(160)
    ).all())
    rows.reverse()
    return [_message_read(row) for row in rows]


@router.patch("/conversations/{conversation_id}", response_model=AssistantConversationRead)
def rename_conversation(conversation_id: int, payload: AssistantConversationRename, db: DbSession, user: CurrentUser):
    conversation = _owned_conversation(db, user, conversation_id)
    conversation.title = payload.title.strip()
    if not conversation.title:
        raise HTTPException(status_code=422, detail="Der Chatname darf nicht leer sein")
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    count = db.scalar(select(func.count(AssistantMessage.id)).where(AssistantMessage.conversation_id == conversation_id)) or 0
    return AssistantConversationRead(
        id=conversation.id, title=conversation.title,
        created_at=conversation.created_at, updated_at=conversation.updated_at,
        message_count=count,
    )


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation_id: int, db: DbSession, user: CurrentUser):
    conversation = _owned_conversation(db, user, conversation_id)
    # Explicit deletion also works in test databases without enforced FK cascades.
    db.execute(delete(AssistantMessage).where(
        AssistantMessage.conversation_id == conversation_id,
        AssistantMessage.user_id == user.id,
    ))
    db.delete(conversation)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/messages", response_model=list[CentralAssistantMessageRead])
def list_messages(db: DbSession, user: CurrentUser):
    rows = list(db.scalars(
        select(AssistantMessage)
        .where(AssistantMessage.user_id == user.id)
        .order_by(AssistantMessage.id.desc())
        .limit(120)
    ).all())
    rows.reverse()
    return [_message_read(row) for row in rows]


@router.delete("/messages", status_code=status.HTTP_204_NO_CONTENT)
def clear_messages(db: DbSession, user: CurrentUser):
    db.execute(delete(AssistantMessage).where(AssistantMessage.user_id == user.id))
    db.execute(delete(AssistantPendingAction).where(AssistantPendingAction.user_id == user.id, AssistantPendingAction.status == "pending"))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("", response_model=CentralAssistantChatResponse)
def chat(payload: CentralAssistantChatRequest, db: DbSession, user: CurrentUser):
    content = payload.content.strip()
    # Validate ownership before reading prior messages or writing new ones.
    if payload.conversation_id is not None:
        conversation = _owned_conversation(db, user, payload.conversation_id)
    elif payload.new_conversation:
        conversation = None
    else:
        conversation = db.scalar(
            select(AssistantConversation).where(AssistantConversation.user_id == user.id)
            .order_by(AssistantConversation.updated_at.desc(), AssistantConversation.id.desc()).limit(1)
        )
    history = _history(db, user, limit=12, conversation_id=conversation.id) if conversation is not None else []
    legacy = os.getenv("FEATURE_LEGACY_ENABLED", "false").lower() in {"true", "1", "yes"}
    project = _resolve_project(db, content, payload.project_id) if legacy else None

    if conversation is None:
        title = content.splitlines()[0].strip()[:75] or "Neuer Chat"
        conversation = AssistantConversation(user_id=user.id, title=title)
        db.add(conversation)
        db.flush()
    conversation.updated_at = datetime.now(timezone.utc)
    user_row = _save_message(db, user, "user", content, conversation_id=conversation.id)
    assistant_text = ""
    sources: list[MemorySearchResult] = []
    actions: list[AssistantExecutedActionRead] = []
    confirmation: AssistantConfirmationRead | None = None

    lifecycle = plan_lifecycle_action(
        db, content, project_id=project.id if project is not None else None,
    ) if legacy else None
    if lifecycle is not None:
        if lifecycle.requires_confirmation:
            confirmation = _create_pending_delete(db, user, lifecycle)
            assistant_text = f"Das ist endgueltig. Bitte bestaetige, dass ich '{lifecycle.title}' wirklich loeschen soll."
        else:
            result = execute_lifecycle_action(db, lifecycle)
            actions = [result]
            assistant_text = result.message
    else:
        timezone_name = os.getenv("ASSISTANT_TIMEZONE", "Europe/Berlin")
        local_tz = _tz()
        plan = plan_explicit_actions(
            history[-8:],
            content,
            now_local=datetime.now(local_tz).isoformat(timespec="minutes"),
            timezone_name=timezone_name,
        ) if _looks_like_action(content) else None

        if plan is not None and plan.actions and (legacy or any(action.action in {"create_task", "create_calendar_event", "create_reminder", "create_note"} for action in plan.actions)):
            if not legacy:
                allowed = {"create_task", "create_calendar_event", "create_reminder", "create_note"}
                plan.actions = [action for action in plan.actions if action.action in allowed]
            needs_project = any(action.action in {"create_task", "create_milestone", "create_note", "create_decision"} for action in plan.actions)
            if needs_project and project is None and not legacy:
                project = get_or_create_inbox_project(db)
            if needs_project and project is None:
                assistant_text = "Dafuer brauche ich einen Projektbezug."
            else:
                raw_results = execute_project_actions(db, project, content, plan.actions)
                actions = [AssistantExecutedActionRead(**item.model_dump()) for item in raw_results]
                assistant_text = format_action_results(raw_results)
        elif _looks_like_action(content):
            assistant_text = (
                "Ich erkenne, dass du eine Aktion willst, kann sie aber noch nicht sicher genug bestimmen. "
                "Sag mir kurz was angelegt/geaendert werden soll und ggf. welches Projekt gemeint ist."
            )
        else:
            from types import SimpleNamespace
            structured = structured_memory_context(db, content) if legacy else SimpleNamespace(
                parsed=SimpleNamespace(is_temporal=False), sources=[], answer=None
            )
            if structured.parsed.is_temporal and structured.answer is not None:
                assistant_text = structured.answer
                sources = structured.sources
            else:
                if legacy:
                    # Skip legacy memory-router imports and the search query in
                    # everyday mode; neither is needed for the daily assistant.
                    from app.routes.memory import _all_results, _merge_sources
                    sources = _merge_sources(structured.sources, _all_results(db, content), limit=6)
                else:
                    sources = []
                document_context = ""
                if project is not None:
                    from app.services.documents import format_project_document_context, project_document_hits
                    document_hits = project_document_hits(db, project.id, content)
                    document_context = format_project_document_context(document_hits)
                    for hit in document_hits:
                        source = MemorySearchResult(
                            kind="document",
                            id=hit.document_id,
                            title=hit.document_title,
                            snippet=" ".join(hit.content.split())[:360],
                            path=f"/documents/{hit.document_id}",
                            score=min(100, max(65, hit.score)),
                        )
                        if not any(item.kind == source.kind and item.id == source.id for item in sources):
                            sources.append(source)
                    sources = sources[:12]
                source_text = "\n\n".join(
                    f"[{index}] {item.kind.upper()} - {item.title}\n{item.snippet}"
                    for index, item in enumerate(sources, start=1)
                ) or "Keine passenden Memory-Quellen."
                history_text = "\n".join(
                    f"{item['role'].upper()}: {item['content'][:900]}"
                    for item in history[-10:]
                ) or "Noch kein Verlauf."
                prompt = (
                    f"APP-STATUS:\n{_snapshot(db)}\n\n"
                    f"AUSGEWAEHLTER PROJEKTKONTEXT:\n{_project_context(db, project)}\n\n"
                    f"{_news_context(db, content) if legacy else ''}\n\n"
                    f"{homelab_context(db, content)}\n\n"
                    f"PASSENDE MEMORY-QUELLEN:\n{source_text}\n\n"
                    f"PROJEKT-DOKUMENTE:\n{document_context or '-'}\n\n"
                    f"AKTUELLES CHAT-THEMA: {conversation.title}\n\n"
                    f"LETZTER CHATVERLAUF:\n{history_text}\n\n"
                    f"NEUE NACHRICHT:\n{content}"
                )
                model_key = get_selected_model(db, user.id)
                ai_started = time.perf_counter()
                reply = None
                try:
                    if model_key == "groq":
                        # Keep the existing Groq path untouched, including AI_MODEL
                        # and the testable behaviour in old chat workflows.
                        assistant_text = plain_completion(
                            CENTRAL_SYSTEM_PROMPT,
                            prompt,
                            max_completion_tokens=700,
                            temperature=0.25,
                        )
                    else:
                        reply = complete_text(
                            model_key,
                            system_prompt=CENTRAL_SYSTEM_PROMPT,
                            user_content=prompt,
                            max_output_tokens=1600,
                            temperature=0.25,
                        )
                        assistant_text = reply.text
                except (AIServiceError, ProviderError) as exc:
                    # Never silently switch to a different company: personal
                    # calendar, task and chat context is provider-sensitive.
                    raise HTTPException(status_code=502, detail=str(exc)) from exc
                record_metric(
                    db, user.id, "chat", model_key, success=True,
                    duration_ms=(reply.duration_ms if reply is not None else
                                 round((time.perf_counter() - ai_started) * 1000)),
                    reply=reply,
                )

    confirmation_payload = confirmation.model_dump(mode="json") if confirmation else None
    assistant_row = _save_message(
        db,
        user,
        "assistant",
        assistant_text,
        sources=sources,
        actions=actions,
        confirmation=confirmation_payload,
        conversation_id=conversation.id,
    )
    db.commit()
    db.refresh(user_row)
    db.refresh(assistant_row)

    return CentralAssistantChatResponse(
        conversation_id=conversation.id,
        user_message=_message_read(user_row),
        assistant_message=_message_read(assistant_row),
    )


def _update_confirmation_message(db: Session, user: User, pending: AssistantPendingAction) -> None:
    rows = db.scalars(
        select(AssistantMessage)
        .where(AssistantMessage.user_id == user.id, AssistantMessage.confirmation.is_not(None))
        .order_by(AssistantMessage.id.desc())
        .limit(40)
    ).all()
    for row in rows:
        data = row.confirmation or {}
        if data.get("id") == pending.id:
            data["status"] = pending.status
            row.confirmation = dict(data)
            break


@router.post("/confirm/{pending_id}", response_model=CentralAssistantMessageRead)
def confirm_action(pending_id: int, db: DbSession, user: CurrentUser):
    pending = db.get(AssistantPendingAction, pending_id)
    if pending is None or pending.user_id != user.id:
        raise HTTPException(status_code=404, detail="Confirmation not found")
    if pending.status != "pending":
        raise HTTPException(status_code=409, detail="Confirmation already handled")
    if pending.expires_at <= datetime.now(timezone.utc):
        pending.status = "expired"
        _update_confirmation_message(db, user, pending)
        db.commit()
        raise HTTPException(status_code=410, detail="Confirmation expired")

    from app.services.assistant_lifecycle import LifecyclePlan
    plan = LifecyclePlan(
        action="delete",
        entity_type=pending.entity_type,
        entity_id=pending.entity_id,
        title=pending.title,
        requires_confirmation=False,
    )
    result = execute_lifecycle_action(db, plan)
    pending.status = "confirmed"
    _update_confirmation_message(db, user, pending)
    row = _save_message(db, user, "assistant", result.message, actions=[result])
    db.commit()
    db.refresh(row)
    return _message_read(row)


@router.post("/cancel/{pending_id}", response_model=CentralAssistantMessageRead)
def cancel_action(pending_id: int, db: DbSession, user: CurrentUser):
    pending = db.get(AssistantPendingAction, pending_id)
    if pending is None or pending.user_id != user.id:
        raise HTTPException(status_code=404, detail="Confirmation not found")
    if pending.status != "pending":
        raise HTTPException(status_code=409, detail="Confirmation already handled")
    pending.status = "cancelled"
    _update_confirmation_message(db, user, pending)
    row = _save_message(db, user, "assistant", f"Abgebrochen. '{pending.title}' wurde nicht geloescht.")
    db.commit()
    db.refresh(row)
    return _message_read(row)
