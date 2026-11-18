"""Opt-in Telegram morning briefing with proof-of-possession linking.

Web settings require the signed-in user. Telegram operations require the
pre-existing internal service key AND the bot's private-chat allowlist.
No Telegram or Groq API secrets are exposed to the browser.
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import AuthContext, require_auth, require_user
from app.database import get_db
from app.models import MorningBriefSetting, User
from app.services.morning_brief import render_morning_brief

router = APIRouter(prefix="/morning-brief", tags=["morning-brief"])
Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(require_user)]
Service = Annotated[AuthContext, Depends(require_auth)]


class SettingsUpdate(BaseModel):
    enabled: bool | None = None
    brief_time: str | None = Field(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    timezone: str | None = Field(default=None, min_length=1, max_length=64)


class LinkRequest(BaseModel):
    code: str = Field(min_length=10, max_length=60)
    telegram_chat_id: int = Field(gt=0)


class ClaimResult(BaseModel):
    user_id: int = Field(gt=0)
    claim_token: str = Field(min_length=20, max_length=40)
    success: bool


class ManualRequest(BaseModel):
    telegram_chat_id: int = Field(gt=0)


def _require_service(auth: AuthContext) -> None:
    if auth.kind != "service":
        raise HTTPException(403, "Nur fuer den internen Telegram-Dienst")


def _get_or_create(db: Session, user_id: int) -> MorningBriefSetting:
    pref = db.get(MorningBriefSetting, user_id)
    if pref is None:
        pref = MorningBriefSetting(user_id=user_id)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


def _read(pref: MorningBriefSetting) -> dict:
    return {
        "enabled": pref.enabled,
        "brief_time": pref.brief_time,
        "timezone": pref.timezone,
        "telegram_connected": pref.telegram_chat_id is not None,
        "telegram_chat_id": pref.telegram_chat_id,
        "last_sent_at": pref.last_sent_at,
        "last_error": pref.last_error,
    }


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(422, "Unbekannte Zeitzone") from exc


def _ensure_single_user(db: Session) -> None:
    """The legacy inbox/reminder tables are not user-owned yet.

    Until the planned multi-user migration, never forward globally shared
    personal data to multiple private Telegram accounts.
    """
    count = db.scalar(select(func.count(User.id)).where(User.is_active.is_(True)))
    if count != 1:
        raise HTTPException(
            409,
            "Morgenbriefing ist derzeit nur fuer einen aktiven Alltagshelfer-Benutzer freigegeben."
        )


def _local_due(pref: MorningBriefSetting, now: datetime) -> str | None:
    """Return today's date in the user's timezone during a 3-hour catch-up window."""
    local = now.astimezone(_zone(pref.timezone))
    hour, minute = map(int, pref.brief_time.split(":"))
    # Wall-clock minutes avoid false scheduling from a UTC transition.
    elapsed = local.hour * 60 + local.minute - (hour * 60 + minute)
    today = local.date().isoformat()
    if 0 <= elapsed <= 180 and pref.last_claimed_date != today:
        return today
    return None


@router.get("/settings")
def settings(user: CurrentUser, db: Db):
    return _read(_get_or_create(db, user.id))


@router.patch("/settings")
def change_settings(update: SettingsUpdate, user: CurrentUser, db: Db):
    pref = _get_or_create(db, user.id)
    data = update.model_dump(exclude_unset=True)
    if data.get("timezone") is not None:
        _zone(data["timezone"])
    if data.get("enabled") is True and pref.telegram_chat_id is None:
        raise HTTPException(409, "Verbinde zuerst dein privates Telegram-Konto mit /link.")
    if data.get("enabled") is True:
        _ensure_single_user(db)
    for key, value in data.items():
        if value is None:
            raise HTTPException(422, "Dieses Feld darf nicht leer sein")
        setattr(pref, key, value)
    db.commit()
    db.refresh(pref)
    return _read(pref)


@router.post("/pairing")
def create_pairing(user: CurrentUser, db: Db):
    pref = _get_or_create(db, user.id)
    # 96 random bits, used only once; persist the hash, never the raw code.
    code = secrets.token_urlsafe(12)
    pref.pairing_hash = hashlib.sha256(code.encode()).hexdigest()
    pref.pairing_expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    db.commit()
    return {"code": code, "expires_in_seconds": 600,
            "instruction": f"Sende /link {code} als private Nachricht an deinen Alltagshelfer-Bot."}


@router.delete("/link")
def disconnect(user: CurrentUser, db: Db):
    pref = _get_or_create(db, user.id)
    pref.enabled = False
    pref.telegram_chat_id = None
    pref.pairing_hash = None
    pref.pairing_expires_at = None
    pref.last_claim_token = None
    pref.last_error = None
    db.commit()
    return _read(pref)


@router.post("/preview")
def preview(user: CurrentUser, db: Db):
    pref = _get_or_create(db, user.id)
    return {"content": render_morning_brief(
        db, now=datetime.now(timezone.utc), tz=_zone(pref.timezone)
    )}


@router.post("/internal/link")
def confirm_pairing(payload: LinkRequest, auth: Service, db: Db):
    _require_service(auth)
    now = datetime.now(timezone.utc)
    digest = hashlib.sha256(payload.code.encode()).hexdigest()
    # One-use codes, verified only via Telegram Bot's private allowlist.
    pending = db.scalars(
        select(MorningBriefSetting)
        .where(MorningBriefSetting.pairing_hash == digest)
        .with_for_update()
    ).all()
    match = next((
        item for item in pending
        if item.pairing_expires_at is not None and (item.pairing_expires_at.replace(tzinfo=timezone.utc) if item.pairing_expires_at.tzinfo is None else item.pairing_expires_at) > now
    ), None)
    if match is None:
        raise HTTPException(404, "Verbindungscode ungueltig oder abgelaufen.")
    owner = db.get(User, match.user_id)
    if owner is None or not owner.is_active:
        raise HTTPException(403, "Dieses Alltagshelfer-Konto ist nicht aktiv.")
    existing = db.scalar(select(MorningBriefSetting).where(
        MorningBriefSetting.telegram_chat_id == payload.telegram_chat_id,
        MorningBriefSetting.user_id != match.user_id,
    ))
    if existing:
        raise HTTPException(409, "Dieses Telegram-Konto ist bereits verknuepft.")
    match.telegram_chat_id = payload.telegram_chat_id
    match.pairing_hash = None
    match.pairing_expires_at = None
    match.last_error = None
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Telegram-Verknuepfung bereits vorhanden.") from exc
    return {"ok": True, "username": owner.username}


@router.post("/internal/manual")
def manual_for_telegram(payload: ManualRequest, auth: Service, db: Db):
    _require_service(auth)
    _ensure_single_user(db)
    pref = db.scalar(
        select(MorningBriefSetting).join(User, User.id == MorningBriefSetting.user_id).where(
            MorningBriefSetting.telegram_chat_id == payload.telegram_chat_id,
            User.is_active.is_(True),
        )
    )
    if not pref:
        raise HTTPException(404, "Verbinde Telegram zuerst in den Alltagshelfer-Einstellungen.")
    return {"content": render_morning_brief(
        db, now=datetime.now(timezone.utc), tz=_zone(pref.timezone),
    )}


@router.post("/internal/due")
def claim_due(auth: Service, db: Db):
    _require_service(auth)
    try:
        _ensure_single_user(db)
    except HTTPException:
        return []
    now = datetime.now(timezone.utc)
    # The row lock and daily claim prevent duplicate dispatches even after restart.
    candidates = db.scalars(
        select(MorningBriefSetting)
        .join(User, User.id == MorningBriefSetting.user_id)
        .where(
            MorningBriefSetting.enabled.is_(True),
            MorningBriefSetting.telegram_chat_id.is_not(None),
            User.is_active.is_(True),
        )
        .order_by(MorningBriefSetting.user_id.asc())
        .with_for_update(skip_locked=True)
        .limit(100)
    ).all()
    outgoing: list[dict] = []
    for pref in candidates:
        date_key = _local_due(pref, now)
        if date_key is None:
            continue
        try:
            content = render_morning_brief(db, now=now, tz=_zone(pref.timezone))
        except Exception:
            pref.last_error = "Morgenbriefing konnte nicht erstellt werden."
            # Failed rendering is not claimed, so a later poll may succeed.
            continue
        token = secrets.token_hex(18)
        pref.last_claimed_date = date_key
        pref.last_claim_token = token
        pref.last_error = None
        outgoing.append({
            "user_id": pref.user_id,
            "telegram_chat_id": pref.telegram_chat_id,
            "claim_token": token,
            "content": content,
        })
    db.commit()
    return outgoing


@router.post("/internal/result")
def delivery_result(payload: ClaimResult, auth: Service, db: Db):
    _require_service(auth)
    pref = db.get(MorningBriefSetting, payload.user_id)
    if pref is None or not pref.last_claim_token or not secrets.compare_digest(
        pref.last_claim_token, payload.claim_token
    ):
        raise HTTPException(409, "Morgenbriefing-Claim ist nicht mehr aktuell.")
    # No automatic retries for failed sends: at-most-once daily dispatch.
    # This avoids duplicate private messages if Telegram succeeds but its
    # acknowledgement to this server is lost.
    pref.last_sent_at = datetime.now(timezone.utc) if payload.success else pref.last_sent_at
    pref.last_error = None if payload.success else (
        "Telegram-Zustellung fehlgeschlagen. Du kannst /morgen manuell verwenden."
    )
    pref.last_claim_token = None
    db.commit()
    return {"ok": True}
