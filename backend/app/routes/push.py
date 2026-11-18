"""Authenticated device subscriptions and internal reminder dispatch."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import AuthContext, require_auth, require_user
from app.database import get_db
from app.models import PushSubscription, Reminder, User
from app.services.push import deliver_reminder, push_ready, send, validate_endpoint

router = APIRouter(prefix="/push", tags=["push"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(require_user)]


class SubscriptionKeys(BaseModel):
    p256dh: str = Field(min_length=20, max_length=300)
    auth: str = Field(min_length=10, max_length=100)


class SubscribeRequest(BaseModel):
    endpoint: str = Field(min_length=25, max_length=2100)
    keys: SubscriptionKeys


@router.get("/config")
def config(user: CurrentUser, db: DbSession):
    n = len(db.scalars(select(PushSubscription.id).where(PushSubscription.user_id == user.id)).all())
    return {"enabled": push_ready(), "public_key": os.getenv("VAPID_PUBLIC_KEY", "") if push_ready() else "", "devices": n}


@router.post("/subscribe", status_code=201)
def subscribe(data: SubscribeRequest, user: CurrentUser, db: DbSession, request: Request):
    if not push_ready():
        raise HTTPException(503, "Web Push nicht eingerichtet")
    if not validate_endpoint(data.endpoint):
        raise HTTPException(422, "Unzulässiger Push-Endpoint")
    sub = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == data.endpoint))
    if sub is None:
        sub = PushSubscription(endpoint=data.endpoint, user_id=user.id, p256dh=data.keys.p256dh, auth_key=data.keys.auth)
        db.add(sub)
    else:
        sub.user_id = user.id
        sub.p256dh = data.keys.p256dh
        sub.auth_key = data.keys.auth
    sub.user_agent = (request.headers.get("User-Agent") or "")[:300]
    db.commit()
    return {"ok": True}


@router.post("/unsubscribe")
def unsubscribe(data: SubscribeRequest, user: CurrentUser, db: DbSession):
    sub = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == data.endpoint, PushSubscription.user_id == user.id))
    if sub:
        db.delete(sub)
        db.commit()
    return {"ok": True}


@router.post("/test")
def test_push(user: CurrentUser, db: DbSession):
    subs = db.scalars(select(PushSubscription).where(PushSubscription.user_id == user.id)).all()
    if not subs:
        raise HTTPException(409, "Kein Gerät registriert")
    successful = 0
    for sub in subs:
        try:
            send(sub, "Alltagshelfer", "Push-Benachrichtigungen funktionieren!", "/settings")
            successful += 1
        except Exception:
            continue
    if not successful:
        raise HTTPException(502, "Push-Zustellung fehlgeschlagen. Prüfe VAPID-Konfiguration und Netzwerk.")
    return {"ok": True, "sent": successful}


@router.post("/internal/reminder/{reminder_id}")
def dispatch(reminder_id: int, auth: Annotated[AuthContext, Depends(require_auth)], db: DbSession):
    if auth.kind != "service":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Nur für den internen Telegram-Dienst")
    reminder = db.get(Reminder, reminder_id)
    if reminder is None:
        raise HTTPException(404, "Erinnerung nicht gefunden")
    if reminder.status != "pending" or reminder.due_at > datetime.now(timezone.utc):
        return {"sent": 0}
    return {"sent": deliver_reminder(db, reminder)}
