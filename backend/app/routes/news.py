from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import re
from typing import Annotated, Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.auth import require_auth
from app.database import get_db
from app.models import (
    BusinessOpportunity,
    BusinessProfile,
    CalendarEvent,
    DailyBrief,
    Idea,
    NewsItem,
    NewsPreference,
    NewsRun,
    Project,
    ProjectTask,
    Reminder,
)
from app.schemas import (
    DailyBriefCreate,
    DailyBriefRead,
    NewsPreferenceRead,
    NewsPreferenceUpdate,
    NewsRefreshRequest,
    NewsRunRead,
)
from app.services.ai import (
    AIServiceError,
    generate_news_category_digest,
)
from app.services.research import (
    ResearchServiceError,
    WebResult,
    fetch_article_text,
    search_web,
)

router = APIRouter(
    prefix="/news",
    tags=["news"],
    dependencies=[Depends(require_auth)],
)

DbSession = Annotated[Session, Depends(get_db)]

DEFAULT_TOPICS = ["germany", "world", "tech", "ai", "business"]
TOPIC_QUERIES = {
    "germany": [
        "Deutschland heute konkrete Nachrichten Ereignisse Politik Gesellschaft Wirtschaft",
        "Deutschland aktuelle Meldungen Bundesregierung Bundeslaender heute",
        "Deutschland Politik Wirtschaft Gesellschaft konkrete Ereignisse heute",
    ],
    "world": [
        "internationale Nachrichten heute konkrete Ereignisse Weltpolitik",
        "Europa USA Asien Nahost aktuelle Ereignisse heute Nachrichten",
        "Weltpolitik internationale Entwicklungen heute konkrete Meldungen",
    ],
    "tech": [
        "Technik IT Cybersecurity Software Hardware konkrete Nachrichten heute",
        "Cybersecurity Sicherheitsluecke Software Update Cloud Linux aktuelle Meldung",
        "Technologie Entwickler Hardware Software Unternehmen aktuelle Ereignisse",
    ],
    "ai": [
        "KI Kuenstliche Intelligenz Modelle Tools Unternehmen konkrete Nachrichten heute",
        "OpenAI Anthropic Google DeepMind Meta AI aktuelle Meldungen",
        "KI Forschung Regulierung Chips Modelle neue Entwicklung heute",
    ],
    "business": [
        "Wirtschaft Unternehmen Maerkte Startups konkrete Nachrichten heute",
        "Deutschland Europa Unternehmen Wirtschaft aktuelle Ereignisse",
        "Startups Finanzierung Unternehmen Uebernahme Maerkte aktuelle Meldungen",
    ],
}

TOPIC_LABELS = {
    "germany": "Deutschland",
    "world": "Welt",
    "tech": "Technik & IT",
    "ai": "KI",
    "business": "Wirtschaft & Business",
}

TARGET_ITEMS_PER_TOPIC = 5
SOURCE_CANDIDATES_PER_TOPIC = 14

_GENERIC_TITLE_RE = re.compile(
    r"(?:^|\b)(?:aktuelle|neueste)?\s*(?:nachrichten|news)(?:\s+aus|\s+zu|\s+ueber|\s+-)|"
    r"(?:nachrichten|news)\s+aus\s+(?:deutschland|aller welt|finanzen|wirtschaft|politik)|"
    r"(?:innenpolitik|aussenpolitik|politik|wirtschaft|technologie)\s*-\s*aktuelle\s+(?:nachrichten|news)|"
    r"(?:nachrichten|news)\s*(?:und|&)\s*(?:hintergruende|analysen)|"
    r"aktuelle gesellschaftliche themen|"
    r"die neuesten nachrichten rund um die uhr|"
    r"deutschland\s*[|:-]\s*aktuelle nachrichten|"
    r"deutschland\s*-\s*politik(?:\s*-|$)|"
    r"aktuelle berichte,?\s*news\s*(?:und|&)\s*beitraege|"
    r"aktuelle themen\s*-\s*deutschlandfunk",
    re.IGNORECASE,
)

_GENERIC_PATHS = {
    "", "news", "nachrichten", "aktuell", "inland", "ausland", "politik",
    "wirtschaft", "technologie", "technik", "digital", "wissen", "international",
    "deutschland", "welt", "ki", "ai", "business", "finanzen", "unternehmen",
}



def _get_preferences(db: Session) -> NewsPreference:
    pref = db.get(NewsPreference, 1)
    if pref is not None:
        return pref

    pref = NewsPreference(
        id=1,
        topics=DEFAULT_TOPICS,
        custom_interests=(
            "Technik, Softwareentwicklung, KI, Cybersecurity, Business und "
            "wichtige Entwicklungen in Deutschland"
        ),
        brief_time="07:30",
        brief_length="normal",
        telegram_enabled=False,
        timezone="Europe/Berlin",
    )
    db.add(pref)
    db.commit()
    db.refresh(pref)
    return pref


def _latest_run(db: Session) -> NewsRun | None:
    return db.scalar(
        select(NewsRun)
        .options(selectinload(NewsRun.items))
        .order_by(desc(NewsRun.created_at))
        .limit(1)
    )


def _normalize_match_text(value: str) -> str:
    return (
        value.lower()
        .replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
    )


def _article_quality(result: WebResult) -> int:
    title = result.title.strip()
    snippet = result.snippet.strip()
    parsed = urlparse(result.url)
    segments = [part for part in parsed.path.split("/") if part]
    last = _normalize_match_text(segments[-1]) if segments else ""
    normalized_title = _normalize_match_text(title)

    if _GENERIC_TITLE_RE.search(normalized_title):
        return -10
    if len(segments) <= 1 and (last in _GENERIC_PATHS or not last):
        return -8

    score = 0
    if result.published_at:
        score += 3
    if len(segments) >= 2:
        score += 2
    if len(segments) >= 3:
        score += 1
    if re.search(r"\d{3,}|\d{4}[-_/]\d{1,2}", parsed.path):
        score += 2
    if len(title) >= 35:
        score += 1
    if len(snippet) >= 100:
        score += 1
    if any(word in title.lower() for word in ("ueberblick", "ticker", "liveblog", "homepage")):
        score -= 4
    return score


def _collect_topic_results(topic: str) -> list[WebResult]:
    collected: list[WebResult] = []
    seen: set[str] = set()

    for time_range in ("day", "month"):
        for query in TOPIC_QUERIES[topic]:
            try:
                results = search_web(
                    query,
                    limit=SOURCE_CANDIDATES_PER_TOPIC,
                    time_range=time_range,
                )
            except ResearchServiceError:
                continue

            ranked = sorted(results, key=_article_quality, reverse=True)
            for item in ranked:
                if item.url in seen or _article_quality(item) < 1:
                    continue
                seen.add(item.url)
                collected.append(item)
                if len(collected) >= SOURCE_CANDIDATES_PER_TOPIC:
                    return collected

        if len(collected) >= TARGET_ITEMS_PER_TOPIC + 3:
            break

    return collected


def _enrich_sources(results: list[WebResult]) -> list[dict[str, str]]:
    sources = [
        {
            "title": item.title,
            "url": item.url,
            "snippet": item.snippet,
            "published_at": item.published_at or "",
            "content": "",
        }
        for item in results
    ]

    # Artikel parallel abrufen, damit ein News-Lauf trotz mehr Inhalt nicht ewig
    # wartet. Einzelne Paywalls/Blockaden sind unkritisch; dann bleibt das Snippet.
    with ThreadPoolExecutor(max_workers=6) as executor:
        future_map = {
            executor.submit(fetch_article_text, source["url"], max_chars=4500): index
            for index, source in enumerate(sources[:8])
        }
        for future in as_completed(future_map):
            index = future_map[future]
            try:
                sources[index]["content"] = future.result()
            except Exception:
                sources[index]["content"] = ""

    return sources


def _personal_context(db: Session, pref: NewsPreference) -> str:
    lines = [
        "News-Interessen: " + (pref.custom_interests or "(keine angegeben)"),
    ]

    business_profile = db.get(BusinessProfile, 1)
    if business_profile and business_profile.interests:
        lines.append("Business-Interessen: " + business_profile.interests)

    projects = db.scalars(
        select(Project)
        .where(Project.status.in_(["planning", "active"]))
        .order_by(desc(Project.updated_at))
        .limit(8)
    ).all()
    if projects:
        lines.append("Aktive Projekte: " + "; ".join(project.title for project in projects))

    opportunities = db.scalars(
        select(BusinessOpportunity)
        .where(BusinessOpportunity.status.in_(["new", "saved"]))
        .order_by(desc(BusinessOpportunity.total_score))
        .limit(6)
    ).all()
    if opportunities:
        lines.append("Businesschancen: " + "; ".join(item.title for item in opportunities))

    ideas = db.scalars(
        select(Idea)
        .where(Idea.status != "archived")
        .order_by(desc(Idea.updated_at))
        .limit(8)
    ).all()
    if ideas:
        lines.append("Aktive Ideen: " + "; ".join(idea.title for idea in ideas))

    return "\n".join(lines)


def _snippet_bullets(text: str) -> list[str]:
    sentences = [
        part.strip(" -•\t")
        for part in re.split(r"(?<=[.!?])\s+|\s*[;|]\s*", text)
        if len(part.strip()) >= 25
    ]
    return sentences[:4] or ([text[:240]] if text.strip() else [])


def _fallback_news_drafts(
    topic: str,
    sources: list[dict[str, str]],
    *,
    used_indexes: set[int],
    needed: int,
) -> list[dict[str, object]]:
    drafts: list[dict[str, object]] = []
    for index, source in enumerate(sources, start=1):
        if index in used_indexes:
            continue
        text = (source.get("content") or source.get("snippet") or "").strip()
        if len(text) < 80:
            continue
        snippet = (source.get("snippet") or text[:650]).strip()
        bullets = _snippet_bullets(snippet)
        drafts.append({
            "source_index": index,
            "headline": source["title"],
            "summary": snippet[:700],
            "bullet_points": bullets,
            "detail_summary": text[:2200],
            "why_relevant": (
                f"Konkrete aktuelle Meldung aus dem Bereich {TOPIC_LABELS.get(topic, topic)}. "
                "Die Inhalte stammen direkt aus der gefundenen Einzelquelle."
            ),
            "importance_score": 5,
            "personal_relevance_score": 4,
            "tags": [TOPIC_LABELS.get(topic, topic)],
        })
        if len(drafts) >= needed:
            break
    return drafts


def _refresh_news(db: Session, pref: NewsPreference, topics: list[str]) -> NewsRun:
    personal_context = _personal_context(db, pref)
    topic_payloads: dict[str, list[dict[str, str]]] = {}

    for topic in topics:
        if topic not in TOPIC_QUERIES:
            continue
        results = _collect_topic_results(topic)
        if not results:
            continue
        topic_payloads[topic] = _enrich_sources(results)

    if not topic_payloads:
        raise HTTPException(
            status_code=503,
            detail="Keine aktuellen Webquellen gefunden. SearXNG ist eventuell nicht erreichbar.",
        )

    run = NewsRun(
        overview="",
        categories=list(topic_payloads.keys()),
    )
    db.add(run)
    db.flush()

    created_by_topic: dict[str, int] = {}
    first_headline_by_topic: dict[str, str] = {}
    used_urls_global: set[str] = set()

    for topic, sources in topic_payloads.items():
        used_indexes: set[int] = set()
        normalized_drafts: list[dict[str, object]] = []

        # Die KI wird pro Kategorie aufgerufen. Das ist deutlich robuster als
        # ein einziger grosser JSON-Call ueber 40+ Quellen. Wenn ein einzelner
        # KI-Lauf scheitert, behalten wir trotzdem die anderen Kategorien.
        try:
            digest = generate_news_category_digest(
                topic,
                sources,
                personal_context=personal_context,
                max_items=TARGET_ITEMS_PER_TOPIC,
            )
            for draft in digest.items:
                source_index = draft.source_index
                if source_index < 1 or source_index > len(sources):
                    continue
                if source_index in used_indexes:
                    continue
                normalized_drafts.append({
                    "source_index": source_index,
                    "headline": draft.headline,
                    "summary": draft.summary,
                    "bullet_points": draft.bullet_points,
                    "detail_summary": draft.detail_summary,
                    "why_relevant": draft.why_relevant,
                    "importance_score": draft.importance_score,
                    "personal_relevance_score": draft.personal_relevance_score,
                    "tags": draft.tags,
                })
                used_indexes.add(source_index)
        except AIServiceError:
            # Kein kompletter Refresh-Fehler mehr: Rohquellen dienen als
            # verlaesslicher Fallback und koennen beim naechsten Lauf erneut
            # von der KI kuratiert werden.
            normalized_drafts = []

        if len(normalized_drafts) < TARGET_ITEMS_PER_TOPIC:
            normalized_drafts.extend(
                _fallback_news_drafts(
                    topic,
                    sources,
                    used_indexes=used_indexes,
                    needed=TARGET_ITEMS_PER_TOPIC - len(normalized_drafts),
                )
            )

        topic_created = 0
        for draft in normalized_drafts[:TARGET_ITEMS_PER_TOPIC]:
            source_index = int(draft["source_index"]) - 1
            if source_index < 0 or source_index >= len(sources):
                continue
            source = sources[source_index]
            if source["url"] in used_urls_global:
                continue

            used_urls_global.add(source["url"])
            headline = str(draft["headline"]).strip() or source["title"]
            summary = str(draft["summary"]).strip() or source.get("snippet") or source["title"]
            why_relevant = str(draft["why_relevant"]).strip()
            raw_bullets = draft.get("bullet_points")
            bullets = raw_bullets if isinstance(raw_bullets, list) else []
            detail_summary = str(draft.get("detail_summary") or "").strip()
            raw_tags = draft.get("tags")
            tags = raw_tags if isinstance(raw_tags, list) else []

            db.add(NewsItem(
                news_run_id=run.id,
                category=topic,
                headline=headline[:500],
                summary=summary[:5000],
                bullet_points=[str(point).strip()[:500] for point in bullets[:5] if str(point).strip()],
                detail_summary=detail_summary[:8000] or summary[:5000],
                why_relevant=why_relevant[:3000] or None,
                importance_score=int(draft["importance_score"]),
                personal_relevance_score=int(draft["personal_relevance_score"]),
                tags=[str(tag).strip()[:50] for tag in tags[:5] if str(tag).strip()],
                source_title=source["title"][:500],
                source_url=source["url"],
                source_snippet=(source.get("snippet") or None),
                source_published_at=(source.get("published_at") or None),
            ))
            topic_created += 1
            if topic not in first_headline_by_topic:
                first_headline_by_topic[topic] = headline[:220]

        # Falls eine KI-Auswahl mit einer bereits in einer anderen Kategorie
        # verwendeten URL kollidiert, fuellen wir mit weiteren Rohquellen auf,
        # damit ein Thema nicht wegen Cross-Topic-Dubletten leer bleibt.
        if topic_created < TARGET_ITEMS_PER_TOPIC:
            for source in sources:
                if topic_created >= TARGET_ITEMS_PER_TOPIC:
                    break
                if source["url"] in used_urls_global:
                    continue
                used_urls_global.add(source["url"])
                text = (source.get("content") or source.get("snippet") or "").strip()
                if len(text) < 80:
                    continue
                snippet = (source.get("snippet") or text[:700]).strip()
                db.add(NewsItem(
                    news_run_id=run.id,
                    category=topic,
                    headline=source["title"][:500],
                    summary=snippet[:5000],
                    bullet_points=_snippet_bullets(snippet),
                    detail_summary=text[:8000],
                    why_relevant=(
                        f"Konkrete aktuelle Meldung aus dem Bereich {TOPIC_LABELS.get(topic, topic)}. "
                        "Die Inhalte stammen direkt aus der gefundenen Einzelquelle."
                    ),
                    importance_score=5,
                    personal_relevance_score=4,
                    tags=[TOPIC_LABELS.get(topic, topic)],
                    source_title=source["title"][:500],
                    source_url=source["url"],
                    source_snippet=(source.get("snippet") or None),
                    source_published_at=(source.get("published_at") or None),
                ))
                topic_created += 1
                if topic not in first_headline_by_topic:
                    first_headline_by_topic[topic] = source["title"][:220]

        created_by_topic[topic] = topic_created

    total_created = sum(created_by_topic.values())
    if total_created == 0:
        db.rollback()
        raise HTTPException(
            status_code=502,
            detail="Aus den gefundenen Quellen konnten keine Meldungen gespeichert werden.",
        )

    overview_parts = [
        f"{TOPIC_LABELS.get(topic, topic)}: {headline}"
        for topic, headline in first_headline_by_topic.items()
    ]
    count_text = ", ".join(
        f"{TOPIC_LABELS.get(topic, topic)} {count}"
        for topic, count in created_by_topic.items()
        if count > 0
    )
    run.overview = (
        f"{total_created} aktuelle Meldungen wurden aus Webquellen zusammengestellt "
        f"({count_text})."
        + (" Schwerpunkte: " + " · ".join(overview_parts) if overview_parts else "")
    )[:5000]

    db.commit()
    result = db.scalar(
        select(NewsRun)
        .options(selectinload(NewsRun.items))
        .where(NewsRun.id == run.id)
    )
    assert result is not None
    return result


def _timezone(pref: NewsPreference) -> ZoneInfo:
    try:
        return ZoneInfo(pref.timezone)
    except ZoneInfoNotFoundError:
        return ZoneInfo("Europe/Berlin")


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def _news_is_stale(run: NewsRun | None) -> bool:
    if run is None:
        return True
    return datetime.now(timezone.utc) - _aware(run.created_at) > timedelta(hours=8)


def _brief_context(
    db: Session,
    pref: NewsPreference,
    run: NewsRun | None,
) -> tuple[dict[str, Any], dict[str, int]]:
    tz = _timezone(pref)
    now_local = datetime.now(timezone.utc).astimezone(tz)

    tasks = db.scalars(
        select(ProjectTask)
        .where(
            ProjectTask.status != "done",
            ProjectTask.status != "archived",
        )
        .order_by(ProjectTask.due_date.asc().nullslast(), ProjectTask.id)
        .limit(120)
    ).all()

    due_today: list[ProjectTask] = []
    overdue: list[ProjectTask] = []
    for task in tasks:
        if task.due_date is None:
            continue
        due_local = _aware(task.due_date).astimezone(tz)
        if due_local.date() < now_local.date():
            overdue.append(task)
        elif due_local.date() == now_local.date():
            due_today.append(task)

    day_start_local = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end_local = day_start_local + timedelta(days=1)
    events_today = db.scalars(
        select(CalendarEvent)
        .where(
            CalendarEvent.start_at < day_end_local.astimezone(timezone.utc),
            CalendarEvent.end_at > day_start_local.astimezone(timezone.utc),
        )
        .order_by(CalendarEvent.start_at.asc())
        .limit(30)
    ).all()

    reminders = db.scalars(
        select(Reminder)
        .where(Reminder.status == "pending")
        .order_by(Reminder.due_at.asc())
        .limit(40)
    ).all()
    reminders_today = [
        item for item in reminders
        if _aware(item.due_at).astimezone(tz).date() == now_local.date()
    ]

    projects = db.scalars(
        select(Project)
        .where(Project.status.in_(["planning", "active"]))
        .order_by(desc(Project.updated_at))
        .limit(8)
    ).all()
    inbox_ideas = db.scalars(
        select(Idea)
        .where(Idea.status == "inbox")
        .order_by(desc(Idea.created_at))
        .limit(12)
    ).all()
    opportunities = db.scalars(
        select(BusinessOpportunity)
        .where(BusinessOpportunity.status.in_(["new", "saved"]))
        .order_by(desc(BusinessOpportunity.total_score))
        .limit(5)
    ).all()

    open_tasks_by_project: dict[int, int] = {}
    for task in tasks:
        open_tasks_by_project[task.project_id] = open_tasks_by_project.get(task.project_id, 0) + 1

    data: dict[str, Any] = {
        "now_local": now_local,
        "timezone": tz,
        "events_today": events_today,
        "due_today": due_today,
        "overdue": overdue,
        "reminders_today": reminders_today,
        "projects": projects,
        "inbox_ideas": inbox_ideas,
        "opportunities": opportunities,
        "open_tasks_by_project": open_tasks_by_project,
        "run": run,
    }

    counts = {
        "task_count": len(due_today),
        "overdue_count": len(overdue),
        "reminder_count": len(reminders_today),
        "inbox_count": len(inbox_ideas),
        "active_project_count": len(projects),
    }
    return data, counts


_WEEKDAYS_DE = [
    "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag",
]
_MONTHS_DE = [
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
]
_TOPIC_ICONS = {
    "germany": "🇩🇪",
    "world": "🌍",
    "tech": "💻",
    "ai": "🤖",
    "business": "💼",
}


def _short_line(value: str | None, *, limit: int = 180) -> str:
    text = re.sub(r"\s+", " ", (value or "").strip())
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 1)].rstrip(" ,;:-") + "…"


def _brief_news_quality(item: NewsItem) -> int:
    normalized_headline = _normalize_match_text(item.headline)
    normalized_source = _normalize_match_text(item.source_title)
    if _GENERIC_TITLE_RE.search(normalized_headline) or _GENERIC_TITLE_RE.search(normalized_source):
        return -100

    score = item.personal_relevance_score * 3 + item.importance_score * 2
    if item.bullet_points:
        score += 5
    if item.detail_summary and len(item.detail_summary) >= 180:
        score += 2
    if item.source_published_at:
        score += 2
    if item.why_relevant and "direkt aus der gefundenen einzelquelle" in item.why_relevant.lower():
        score -= 6
    return score


def _select_brief_news(run: NewsRun | None, *, limit: int) -> list[NewsItem]:
    if run is None:
        return []

    candidates = [
        item for item in run.items
        if (
            item.importance_score >= 6
            or item.personal_relevance_score >= 6
        )
        and _brief_news_quality(item) > 0
    ]
    candidates.sort(key=_brief_news_quality, reverse=True)

    selected: list[NewsItem] = []
    category_counts: dict[str, int] = {}
    for item in candidates:
        if category_counts.get(item.category, 0) >= 2:
            continue
        selected.append(item)
        category_counts[item.category] = category_counts.get(item.category, 0) + 1
        if len(selected) >= limit:
            break
    return selected


def _brief_focus_line(data: dict[str, Any]) -> str | None:
    overdue: list[ProjectTask] = data["overdue"]
    due_today: list[ProjectTask] = data["due_today"]
    reminders: list[Reminder] = data["reminders_today"]
    projects: list[Project] = data["projects"]

    if overdue:
        return f"Zuerst überfällig: {_short_line(overdue[0].title, limit=110)}"
    if due_today:
        return f"Wichtigste Aufgabe heute: {_short_line(due_today[0].title, limit=110)}"
    if reminders:
        return f"Nächster Reminder: {_short_line(reminders[0].title, limit=110)}"
    if projects:
        return f"Wenn du Zeit hast: an {_short_line(projects[0].title, limit=100)} weiterarbeiten."
    return None


def _render_daily_brief(
    data: dict[str, Any],
    pref: NewsPreference,
) -> str:
    now_local: datetime = data["now_local"]
    tz: ZoneInfo = data["timezone"]
    events_today: list[CalendarEvent] = data["events_today"]
    due_today: list[ProjectTask] = data["due_today"]
    overdue: list[ProjectTask] = data["overdue"]
    reminders_today: list[Reminder] = data["reminders_today"]
    projects: list[Project] = data["projects"]
    inbox_ideas: list[Idea] = data["inbox_ideas"]
    opportunities: list[BusinessOpportunity] = data["opportunities"]
    open_tasks_by_project: dict[int, int] = data["open_tasks_by_project"]
    run: NewsRun | None = data["run"]

    limits = {
        "compact": {"events": 3, "tasks": 2, "projects": 1, "news": 3},
        "detailed": {"events": 6, "tasks": 5, "projects": 3, "news": 6},
    }.get(pref.brief_length, {"events": 4, "tasks": 3, "projects": 2, "news": 4})

    date_label = (
        f"{_WEEKDAYS_DE[now_local.weekday()]}, {now_local.day}. "
        f"{_MONTHS_DE[now_local.month - 1]}"
    )
    lines = [f"☀️ Daily Brief · {date_label}"]

    if events_today:
        lines.extend(["", "📅 Heute"])
        for item in events_today[: limits["events"]]:
            if item.all_day:
                when = "ganztägig"
            else:
                start = _aware(item.start_at).astimezone(tz)
                end = _aware(item.end_at).astimezone(tz)
                when = f"{start:%H:%M}-{end:%H:%M}"
            suffix = f" · {item.location}" if item.location else ""
            lines.append(f"• {when} {_short_line(item.title, limit=110)}{suffix}")
        remaining = len(events_today) - limits["events"]
        if remaining > 0:
            lines.append(f"• +{remaining} weitere Termine")

    if overdue:
        lines.extend(["", "⚠️ Überfällig"])
        for item in overdue[: limits["tasks"]]:
            lines.append(f"• {_short_line(item.title, limit=120)}")
        remaining = len(overdue) - limits["tasks"]
        if remaining > 0:
            lines.append(f"• +{remaining} weitere")

    if due_today:
        lines.extend(["", "✅ Heute fällig"])
        for item in due_today[: limits["tasks"]]:
            lines.append(f"• {_short_line(item.title, limit=120)}")
        remaining = len(due_today) - limits["tasks"]
        if remaining > 0:
            lines.append(f"• +{remaining} weitere")

    if reminders_today:
        lines.extend(["", "⏰ Erinnerungen"])
        for item in reminders_today[:3]:
            due = _aware(item.due_at).astimezone(tz)
            lines.append(f"• {due:%H:%M} {_short_line(item.title, limit=120)}")

    if projects:
        lines.extend(["", "🔨 Projektfokus"])
        for item in projects[: limits["projects"]]:
            task_count = open_tasks_by_project.get(item.id, 0)
            task_text = f" · {task_count} offene Aufgaben" if task_count else ""
            lines.append(f"• {_short_line(item.title, limit=110)}{task_text}")

    news = _select_brief_news(run, limit=limits["news"])
    if news:
        lines.extend(["", "📰 Wichtigste Meldungen"])
        for item in news:
            icon = _TOPIC_ICONS.get(item.category, "📰")
            lines.append(f"• {icon} {_short_line(item.headline, limit=135)}")
            bullet = next((point for point in item.bullet_points if point.strip()), "")
            if not bullet:
                bullet = item.summary
            if bullet:
                lines.append(f"  ↳ {_short_line(bullet, limit=170)}")
    elif run is not None:
        lines.extend(["", "📰 News", "• Keine ausreichend relevanten Einzelmeldungen im letzten Lauf."])

    strong_opportunities = [
        item for item in opportunities
        if float(item.total_score or 0) >= 7.5
    ]
    if strong_opportunities:
        item = strong_opportunities[0]
        lines.extend([
            "",
            "💼 Business",
            f"• {_short_line(item.title, limit=115)} · {float(item.total_score):.1f}/10",
        ])

    if inbox_ideas:
        lines.extend(["", "💡 Inbox", f"• {len(inbox_ideas)} Ideen warten auf Sichtung."])

    focus = _brief_focus_line(data)
    if focus:
        lines.extend(["", "🎯 Fokus", f"• {focus}"])

    return "\n".join(lines).strip()


def _today_key(pref: NewsPreference) -> str:
    return datetime.now(timezone.utc).astimezone(_timezone(pref)).date().isoformat()


def _create_brief(
    db: Session,
    pref: NewsPreference,
    *,
    refresh_news: bool,
    reuse_today: bool = False,
) -> DailyBrief:
    today = _today_key(pref)
    if reuse_today:
        existing = db.scalar(
            select(DailyBrief)
            .where(DailyBrief.date_key == today)
            .order_by(desc(DailyBrief.created_at))
            .limit(1)
        )
        if existing is not None:
            if datetime.now(timezone.utc) - _aware(existing.created_at) < timedelta(hours=2):
                return existing

    run = _latest_run(db)
    if refresh_news or _news_is_stale(run):
        try:
            run = _refresh_news(db, pref, list(pref.topics or DEFAULT_TOPICS))
        except HTTPException:
            if run is None:
                raise

    data, counts = _brief_context(db, pref, run)
    content = _render_daily_brief(data, pref)

    brief = DailyBrief(
        date_key=today,
        content=content,
        news_run_id=run.id if run else None,
        **counts,
    )
    db.add(brief)
    db.commit()
    db.refresh(brief)
    return brief


@router.get("/preferences", response_model=NewsPreferenceRead)
def get_preferences(db: DbSession):
    return _get_preferences(db)


@router.patch("/preferences", response_model=NewsPreferenceRead)
def update_preferences(payload: NewsPreferenceUpdate, db: DbSession):
    pref = _get_preferences(db)
    data = payload.model_dump(exclude_unset=True)

    if "topics" in data and not data["topics"]:
        raise HTTPException(status_code=400, detail="Mindestens ein News-Thema muss aktiv sein.")

    if data.get("timezone"):
        try:
            ZoneInfo(data["timezone"])
        except ZoneInfoNotFoundError as exc:
            raise HTTPException(status_code=400, detail="Unbekannte Zeitzone.") from exc

    for key, value in data.items():
        setattr(pref, key, value)

    db.commit()
    db.refresh(pref)
    return pref


@router.get("/latest", response_model=NewsRunRead | None)
def latest_news(db: DbSession):
    return _latest_run(db)


@router.get("/runs", response_model=list[NewsRunRead])
def list_runs(db: DbSession, limit: int = 10):
    safe_limit = max(1, min(limit, 30))
    return db.scalars(
        select(NewsRun)
        .options(selectinload(NewsRun.items))
        .order_by(desc(NewsRun.created_at))
        .limit(safe_limit)
    ).all()


@router.post("/refresh", response_model=NewsRunRead)
def refresh_news(payload: NewsRefreshRequest, db: DbSession):
    pref = _get_preferences(db)
    topics = list(payload.topics or pref.topics or DEFAULT_TOPICS)
    return _refresh_news(db, pref, topics)


@router.get("/brief/latest", response_model=DailyBriefRead | None)
def latest_brief(db: DbSession):
    return db.scalar(
        select(DailyBrief)
        .order_by(desc(DailyBrief.created_at))
        .limit(1)
    )


@router.post("/brief", response_model=DailyBriefRead)
def create_brief(payload: DailyBriefCreate, db: DbSession):
    pref = _get_preferences(db)
    return _create_brief(db, pref, refresh_news=payload.refresh_news)


@router.get("/brief/telegram-due", response_model=DailyBriefRead | None)
def telegram_due_brief(db: DbSession):
    pref = _get_preferences(db)
    if not pref.telegram_enabled:
        return None

    tz = _timezone(pref)
    now_utc = datetime.now(timezone.utc)
    now_local = now_utc.astimezone(tz)
    try:
        hour_text, minute_text = pref.brief_time.split(":", 1)
        scheduled = now_local.replace(
            hour=int(hour_text),
            minute=int(minute_text),
            second=0,
            microsecond=0,
        )
    except (ValueError, AttributeError):
        scheduled = now_local.replace(hour=7, minute=30, second=0, microsecond=0)

    if not (scheduled <= now_local < scheduled + timedelta(hours=2)):
        return None

    if pref.last_telegram_brief_at is not None:
        last_local = _aware(pref.last_telegram_brief_at).astimezone(tz)
        if last_local.date() == now_local.date():
            return None

    return _create_brief(db, pref, refresh_news=False, reuse_today=True)


@router.post("/brief/telegram-sent", response_model=NewsPreferenceRead)
def mark_telegram_brief_sent(db: DbSession):
    pref = _get_preferences(db)
    pref.last_telegram_brief_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(pref)
    return pref
