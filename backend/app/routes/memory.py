from __future__ import annotations

import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import (
    BusinessOpportunity,
    CalendarEvent,
    CalendarPreference,
    DayPlan,
    Document,
    Idea,
    Note,
    NewsItem,
    NewsRun,
    Project,
    ProjectDecision,
    ProjectTask,
    Reminder,
)
from app.schemas import (
    MemoryAskRequest,
    MemoryAskResponse,
    MemorySearchResult,
)
from app.services.ai import AIServiceError, plain_completion
from app.services.memory_context import (
    get_calendar_preference,
    get_timezone,
    structured_memory_context,
)


router = APIRouter(
    prefix="/memory",
    tags=["memory"],
    dependencies=[Depends(require_auth)],
)

DbSession = Annotated[Session, Depends(get_db)]

MEMORY_SYSTEM_PROMPT = """
Du bist das zentrale Gedaechtnis eines persoenlichen Assistenten.
Du bekommst eine Benutzerfrage, die aktuelle lokale Zeit und nummerierte
Datensaetze aus der eigenen App: Ideen, Projekte, Aufgaben, Notizen,
Entscheidungen, Businesschancen, Kalendertermine, Erinnerungen, Tagesplaene oder Dokumente.

Regeln:
- Antworte auf Deutsch.
- Verwende nur Informationen aus den gelieferten Datensaetzen.
- Strukturierte Zeitdaten aus Kalender, Aufgaben und Erinnerungen haben Vorrang.
- Wenn etwas nicht enthalten ist, sage das klar.
- Verknuepfe Informationen aus mehreren Bereichen nur, wenn das sinnvoll ist.
- Verweise bei konkreten Aussagen mit [1], [2] usw. auf die gelieferten Quellen.
- Keine erfundenen Termine, Entscheidungen, Fortschritte oder Uhrzeiten.
- Antworte kompakt und praktisch.
"""


STOPWORDS = {
    "der", "die", "das", "den", "dem", "des", "ein", "eine", "einer",
    "einem", "einen", "und", "oder", "aber", "mit", "ohne", "von", "vom",
    "zu", "zum", "zur", "im", "in", "am", "an", "auf", "aus", "fuer",
    "für", "was", "wie", "wo", "wann", "warum", "wir", "ich", "du",
    "hatten", "haben", "hat", "ist", "sind", "noch", "mal", "nochmal",
    "ueber", "über", "bei", "meine", "mein", "unser", "unsere",
    "heute", "morgen", "uhr", "zwischen", "bis", "ab", "zeit", "frei",
}


def _tokens(value: str) -> list[str]:
    return [
        token
        for token in re.findall(r"[a-zA-Z0-9äöüÄÖÜß_-]+", value.lower())
        if len(token) >= 2 and token not in STOPWORDS
    ]


def _snippet(value: str, limit: int = 360) -> str:
    clean = " ".join(value.split())
    return clean if len(clean) <= limit else clean[:limit - 1] + "…"


def _score(query: str, title: str, text: str) -> int:
    query_lower = query.lower().strip()
    title_lower = title.lower()
    text_lower = text.lower()
    tokens = list(dict.fromkeys(_tokens(query)))

    score = 0
    if query_lower and query_lower in title_lower:
        score += 60
    elif query_lower and query_lower in text_lower:
        score += 40

    for token in tokens:
        if token in title_lower:
            score += 18
        elif token in text_lower:
            score += 8

    return min(score, 100)


def _calendar_text(
    event: CalendarEvent,
    pref: CalendarPreference,
    project: Project | None,
    task: ProjectTask | None,
) -> str:
    tz = get_timezone(pref)
    start_local = event.start_at.astimezone(tz)
    end_local = event.end_at.astimezone(tz)
    values = [
        event.description,
        event.location,
        f"Datum {start_local.strftime('%d.%m.%Y')}",
        f"Start {start_local.strftime('%H:%M')} Uhr",
        f"Ende {end_local.strftime('%H:%M')} Uhr",
        start_local.strftime('%A'),
        project.title if project else None,
        task.title if task else None,
    ]
    return "\n".join(value for value in values if value)


def _all_results(
    db: Session,
    query: str,
) -> list[MemorySearchResult]:
    results: list[MemorySearchResult] = []
    pref = get_calendar_preference(db)
    tz = get_timezone(pref)

    for idea in db.scalars(
        select(Idea).order_by(Idea.updated_at.desc()).limit(250)
    ).all():
        text = "\n".join(
            value for value in [
                idea.original_text,
                idea.summary,
                idea.problem,
                idea.solution,
                idea.mvp,
                idea.difficulties,
                idea.next_steps,
            ]
            if value
        )
        score = _score(query, idea.title, text)
        if score:
            path = (
                f"/ideas/archive/{idea.id}"
                if idea.status == "archived"
                else f"/ideas/{idea.id}"
            )
            results.append(MemorySearchResult(
                kind="idea",
                id=idea.id,
                title=idea.title,
                snippet=_snippet(text),
                path=path,
                score=score,
            ))

    for project in db.scalars(
        select(Project).order_by(Project.updated_at.desc()).limit(150)
    ).all():
        text = "\n".join(
            value for value in [
                project.description,
                project.goal,
                project.status,
            ]
            if value
        )
        score = _score(query, project.title, text)
        if score:
            results.append(MemorySearchResult(
                kind="project",
                id=project.id,
                title=project.title,
                snippet=_snippet(text),
                path=f"/projects/{project.id}",
                score=score,
            ))

    for task in db.scalars(
        select(ProjectTask).where(ProjectTask.status != "archived").order_by(ProjectTask.updated_at.desc()).limit(300)
    ).all():
        due_text = ""
        if task.due_date:
            due_local = task.due_date.astimezone(tz)
            due_text = f"Faellig {due_local.strftime('%d.%m.%Y %H:%M')} Uhr"
        text = "\n".join(
            value for value in [
                task.description,
                task.status,
                task.priority,
                task.project.title,
                due_text,
            ]
            if value
        )
        score = _score(query, task.title, text)
        if score:
            results.append(MemorySearchResult(
                kind="task",
                id=task.id,
                title=task.title,
                snippet=_snippet(f"Projekt: {task.project.title}. {text}"),
                path=f"/tasks?task={task.id}",
                score=score,
            ))

    for note in db.scalars(
        select(Note).order_by(Note.updated_at.desc()).limit(250)
    ).all():
        score = _score(query, note.title, note.content)
        if score:
            results.append(MemorySearchResult(
                kind="note",
                id=note.id,
                title=note.title,
                snippet=_snippet(note.content),
                path=f"/notes/{note.id}",
                score=score,
            ))

    for opportunity in db.scalars(
        select(BusinessOpportunity)
        .where(BusinessOpportunity.status != "rejected")
        .order_by(BusinessOpportunity.updated_at.desc())
        .limit(200)
    ).all():
        text = "\n".join(
            value for value in [
                opportunity.tagline,
                opportunity.problem,
                opportunity.solution,
                opportunity.target_customer,
                opportunity.monetization,
                opportunity.differentiation,
                opportunity.mvp,
                opportunity.strengths,
                opportunity.risks,
                opportunity.recommendation_reason,
            ]
            if value
        )
        score = _score(query, opportunity.title, text)
        if score:
            results.append(MemorySearchResult(
                kind="business",
                id=opportunity.id,
                title=opportunity.title,
                snippet=_snippet(text),
                path=f"/business/{opportunity.id}",
                score=score,
            ))

    for event in db.scalars(
        select(CalendarEvent)
        .order_by(CalendarEvent.start_at.desc())
        .limit(300)
    ).all():
        project = db.get(Project, event.project_id) if event.project_id else None
        task = db.get(ProjectTask, event.task_id) if event.task_id else None
        text = _calendar_text(event, pref, project, task)
        score = _score(query, event.title, text)
        if score:
            results.append(MemorySearchResult(
                kind="event",
                id=event.id,
                title=event.title,
                snippet=_snippet(text),
                path="/calendar",
                score=score,
            ))

    for reminder in db.scalars(
        select(Reminder)
        .order_by(Reminder.due_at.desc())
        .limit(250)
    ).all():
        due_local = reminder.due_at.astimezone(tz)
        text = "\n".join(
            value for value in [
                reminder.message,
                reminder.status,
                reminder.repeat_rule,
                f"Faellig {due_local.strftime('%d.%m.%Y %H:%M')} Uhr",
            ]
            if value
        )
        score = _score(query, reminder.title, text)
        if score:
            results.append(MemorySearchResult(
                kind="reminder",
                id=reminder.id,
                title=reminder.title,
                snippet=_snippet(text),
                path="/reminders",
                score=score,
            ))

    for plan in db.scalars(
        select(DayPlan).order_by(DayPlan.date_key.desc()).limit(90)
    ).all():
        item_text = "\n".join(
            f"{item.get('start', '')}-{item.get('end', '')}: {item.get('title', '')}"
            for item in (plan.items or [])
        )
        text = f"{plan.summary}\n{item_text}"
        score = _score(query, f"Tagesplan {plan.date_key}", text)
        if score:
            results.append(MemorySearchResult(
                kind="plan",
                id=plan.id,
                title=f"Tagesplan {plan.date_key}",
                snippet=_snippet(text),
                path="/calendar",
                score=score,
            ))

    for document in db.scalars(
        select(Document).order_by(Document.updated_at.desc()).limit(200)
    ).all():
        metadata = "\n".join(
            value for value in [
                document.original_filename,
                document.summary,
            ]
            if value
        )
        score = _score(query, document.title, metadata)
        best_chunk = ""
        for chunk in document.chunks:
            chunk_score = _score(query, document.title, chunk.content)
            if chunk_score > score:
                score = chunk_score
                best_chunk = chunk.content
            if score >= 100:
                break
        text = best_chunk or document.summary or document.extracted_text[:4000]
        if score:
            results.append(MemorySearchResult(
                kind="document",
                id=document.id,
                title=document.title,
                snippet=_snippet(document.summary or document.extracted_text),
                path=f"/documents/{document.id}",
                score=score,
            ))


    latest_news_run = db.scalar(
        select(NewsRun)
        .order_by(NewsRun.created_at.desc())
        .limit(1)
    )
    if latest_news_run is not None:
        for item in db.scalars(
            select(NewsItem)
            .where(NewsItem.news_run_id == latest_news_run.id)
            .order_by(
                NewsItem.personal_relevance_score.desc(),
                NewsItem.importance_score.desc(),
            )
            .limit(50)
        ).all():
            text = "\n".join(
                value for value in [
                    item.summary,
                    " ".join(item.bullet_points or []),
                    item.detail_summary,
                    item.why_relevant,
                    item.category,
                    " ".join(item.tags or []),
                    item.source_title,
                ]
                if value
            )
            score = _score(query, item.headline, text)
            if score:
                results.append(MemorySearchResult(
                    kind="news",
                    id=item.id,
                    title=item.headline,
                    snippet=_snippet(text),
                    path="/news",
                    score=score,
                ))

    for decision in db.scalars(
        select(ProjectDecision)
        .order_by(ProjectDecision.updated_at.desc())
        .limit(250)
    ).all():
        project = db.get(Project, decision.project_id)
        text = "\n".join(
            value for value in [
                decision.decision,
                decision.reason,
                project.title if project else None,
            ]
            if value
        )
        score = _score(query, decision.title, text)
        if score:
            results.append(MemorySearchResult(
                kind="decision",
                id=decision.id,
                title=decision.title,
                snippet=_snippet(text),
                path=f"/projects/{decision.project_id}",
                score=score,
            ))

    results.sort(
        key=lambda item: (item.score, item.kind, item.id),
        reverse=True,
    )
    return results[:30]


def _merge_sources(
    exact: list[MemorySearchResult],
    semantic: list[MemorySearchResult],
    limit: int = 12,
) -> list[MemorySearchResult]:
    result: list[MemorySearchResult] = []
    seen: set[tuple[str, int]] = set()
    for item in exact + semantic:
        key = (item.kind, item.id)
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
        if len(result) >= limit:
            break
    return result


@router.get("/search", response_model=list[MemorySearchResult])
def search_memory(
    query: str,
    db: DbSession,
):
    structured = structured_memory_context(db, query)
    if structured.parsed.is_temporal:
        return _merge_sources(structured.sources, _all_results(db, query), limit=30)
    return _all_results(db, query)


@router.post("/ask", response_model=MemoryAskResponse)
def ask_memory(
    payload: MemoryAskRequest,
    db: DbSession,
):
    structured = structured_memory_context(db, payload.query)

    # Exact time/calendar/task/reminder questions should never depend on semantic
    # similarity or on the language model. The deterministic answer is the source
    # of truth for these queries.
    if structured.parsed.is_temporal and structured.answer is not None:
        return MemoryAskResponse(
            answer=structured.answer,
            sources=structured.sources,
        )

    sources = _merge_sources(
        structured.sources,
        _all_results(db, payload.query),
        limit=12,
    )

    if not sources:
        return MemoryAskResponse(
            answer=(
                "Dazu finde ich im aktuellen Gedaechtnis noch keine "
                "passenden gespeicherten Informationen."
            ),
            sources=[],
        )

    pref = get_calendar_preference(db)
    tz = get_timezone(pref)
    now_local = __import__("datetime").datetime.now(__import__("datetime").timezone.utc).astimezone(tz)

    source_text = "\n\n".join(
        f"[{index}] {item.kind.upper()} - {item.title}\n{item.snippet}"
        for index, item in enumerate(sources, start=1)
    )

    try:
        answer = plain_completion(
            MEMORY_SYSTEM_PROMPT,
            (
                f"AKTUELLE LOKALE ZEIT: {now_local.strftime('%d.%m.%Y %H:%M')} "
                f"({pref.timezone})\n\n"
                f"FRAGE:\n{payload.query}\n\nGEDAECHTNIS:\n{source_text}"
            ),
            max_completion_tokens=1200,
            temperature=0.2,
        )
    except AIServiceError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc

    return MemoryAskResponse(
        answer=answer,
        sources=sources,
    )
