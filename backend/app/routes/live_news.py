"""Private editorial RSS news API, independent of disabled legacy news features."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_user
from app.database import get_db
from app.models import EditorialNewsPreference, EditorialNewsState, User
from app.services.editorial_news import (
    DEFAULT_SOURCES, DEFAULT_TOPICS, SOURCE_BY_ID, SOURCES, TOPICS,
    catalog, rank_article, source_info,
)

router = APIRouter(prefix="/live-news", tags=["live-news"])
Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(require_user)]

Topic = Literal["deutschland", "welt", "wirtschaft", "it", "sicherheit", "ki"]
SourceId = Literal[
    "tagesschau_inland", "tagesschau_welt", "tagesschau_wirtschaft",
    "deutschlandfunk", "heise_it", "heise_security",
]


class NewsSettingsUpdate(BaseModel):
    topics: list[Topic] | None = Field(default=None, max_length=6)
    sources: list[SourceId] | None = Field(default=None, max_length=6)


class StoryStateUpdate(BaseModel):
    saved: bool | None = None
    read: bool | None = None


def _prefs(db: Session, user_id: int) -> EditorialNewsPreference:
    pref = db.get(EditorialNewsPreference, user_id)
    if pref is None:
        pref = EditorialNewsPreference(
            user_id=user_id,
            topics=list(DEFAULT_TOPICS),
            sources=list(DEFAULT_SOURCES),
        )
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


def _settings(pref: EditorialNewsPreference) -> dict:
    return {
        "topics": pref.topics or [],
        "sources": pref.sources or [],
        "topic_options": [{"id": key, "label": label} for key, label in TOPICS.items()],
        "source_options": source_info(),
        "provider": "Offizielle RSS-/Atom-Feeds",
    }


def _known_states(db: Session, user_id: int, ids: list[str]) -> dict[str, EditorialNewsState]:
    if not ids:
        return {}
    return {item.article_id: item for item in db.scalars(
        select(EditorialNewsState).where(
            EditorialNewsState.user_id == user_id,
            EditorialNewsState.article_id.in_(ids),
        )
    ).all()}


def _stories(
    db: Session, user: User, *,
    topic: str = "for_you", sort: str = "relevant",
    unread_only: bool = False, limit: int = 60,
    source: str | None = None, force: bool = False,
) -> dict:
    pref = _prefs(db, user.id)
    snapshot = catalog(force=force)
    now = datetime.now(timezone.utc)
    enabled_sources = set(pref.sources or [])
    selected_topics = set(pref.topics or [])
    rows = [
        item for item in snapshot["items"]
        if bool(set(item.get("source_ids", [item["source_id"]])) & enabled_sources)
        and (topic == "all" or
             (bool(set(item["topics"]) & selected_topics) if topic == "for_you"
              else topic in item["topics"]))
        and (source is None or source in item.get("source_ids", [item["source_id"]]))
    ]
    states = _known_states(db, user.id, [item["id"] for item in rows])
    stories: list[dict] = []
    for item in rows:
        state = states.get(item["id"])
        if unread_only and state is not None and state.read_at is not None:
            continue
        stories.append({
            **item,
            "saved": bool(state and state.saved),
            "read": bool(state and state.read_at is not None),
            "score": rank_article(item, list(selected_topics), now),
        })
    if sort == "relevant":
        stories.sort(key=lambda item: (-item["score"], item["source"], item["id"]))
    else:
        stories.sort(key=lambda item: item["published_at"], reverse=True)
    return {
        "items": stories[:limit],
        "total": len(stories),
        "updated_at": snapshot["updated_at"],
        "stale": snapshot["stale"],
        "sources": source_info(snapshot["statuses"]),
        "selected_topics": pref.topics or [],
        "feed_type": "editorial",
    }


@router.get("/settings")
def get_settings(db: Db, user: CurrentUser):
    return _settings(_prefs(db, user.id))


@router.patch("/settings")
def change_settings(update: NewsSettingsUpdate, db: Db, user: CurrentUser):
    pref = _prefs(db, user.id)
    if update.topics is not None:
        pref.topics = list(dict.fromkeys(update.topics))
    if update.sources is not None:
        pref.sources = list(dict.fromkeys(update.sources))
    db.commit()
    db.refresh(pref)
    return _settings(pref)


@router.get("/highlights")
def highlights(db: Db, user: CurrentUser):
    return _stories(db, user, limit=4, topic="for_you", sort="relevant")


@router.get("/saved")
def saved_stories(db: Db, user: CurrentUser):
    rows = db.scalars(
        select(EditorialNewsState).where(
            EditorialNewsState.user_id == user.id,
            EditorialNewsState.saved.is_(True),
        ).order_by(EditorialNewsState.updated_at.desc())
        .limit(200)
    ).all()
    return {
        "items": [
            {
                "id": item.article_id,
                "title": item.title,
                "summary": "",
                "url": item.url,
                "source_id": item.source_id,
                "source": SOURCE_BY_ID[item.source_id].publisher if item.source_id in SOURCE_BY_ID else "Nachrichtenquelle",
                "section": SOURCE_BY_ID[item.source_id].name if item.source_id in SOURCE_BY_ID else "",
                "topics": [SOURCE_BY_ID[item.source_id].topic] if item.source_id in SOURCE_BY_ID else [],
                "published_at": item.published_at.isoformat() if item.published_at else None,
                "saved": True,
                "read": item.read_at is not None,
                "score": 0,
            } for item in rows
        ],
        "total": len(rows),
    }


@router.get("")
def list_news(
    db: Db, user: CurrentUser,
    topic: Literal["for_you", "all", "deutschland", "welt", "wirtschaft",
                   "it", "sicherheit", "ki"] = "for_you",
    sort: Literal["relevant", "latest"] = "relevant",
    source: SourceId | None = None,
    unread_only: bool = False,
    limit: int = Query(default=60, ge=1, le=80),
    refresh: bool = False,
):
    return _stories(
        db, user, topic=topic, sort=sort, unread_only=unread_only,
        limit=limit, source=source, force=refresh,
    )


@router.post("/state/{article_id}")
def update_story_state(article_id: str, update: StoryStateUpdate, db: Db, user: CurrentUser):
    if not re.fullmatch(r"[a-f0-9]{64}", article_id):
        raise HTTPException(422, "Ungueltige Artikel-ID")
    if update.saved is None and update.read is None:
        raise HTTPException(422, "Keine Aenderung angefordert")
    existing = db.get(EditorialNewsState, (user.id, article_id))
    if existing is None and update.saved is not True and update.read is not True:
        return {"id": article_id, "saved": False, "read": False}
    if existing is None:
        item = next(
            (story for story in catalog()["items"] if story["id"] == article_id), None
        )
        if item is None:
            raise HTTPException(404, "Dieser Artikel ist nicht mehr im Feed.")
        existing = EditorialNewsState(
            user_id=user.id,
            article_id=article_id,
            saved=False,
            title=item["title"],
            url=item["url"],
            source_id=item["source_id"],
            published_at=datetime.fromisoformat(item["published_at"]),
        )
        db.add(existing)
    if update.saved is not None:
        existing.saved = update.saved
    if update.read is not None:
        existing.read_at = datetime.now(timezone.utc) if update.read else None
    result = {
        "id": article_id,
        "saved": existing.saved,
        "read": existing.read_at is not None,
    }
    if not existing.saved and existing.read_at is None:
        db.delete(existing)
    db.commit()
    return result
