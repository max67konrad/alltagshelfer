"""Private free-tier model selection and opt-in side-by-side text evaluation.

No paid models, arbitrary model IDs or provider fallback. A comparison
explicitly makes two free-tier requests and has a daily rate cap.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import require_user
from app.database import get_db
from app.models import AIRequestMetric, AIUserSetting, User
from app.services.ai_providers import (
    DEFAULT_MODEL, MODELS, ModelReply, ProviderError, complete_text,
    is_available, public_catalog,
)

router = APIRouter(prefix="/ai-models", tags=["ai-models"])
Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(require_user)]
ModelKey = Literal["groq", "groq_qwen", "gemini_lite", "openrouter_free"]


class ModelUpdate(BaseModel):
    model_key: ModelKey


class CompareRequest(BaseModel):
    model_a: ModelKey
    model_b: ModelKey
    prompt: str = Field(min_length=20, max_length=700)


def get_selected_model(db: Session, user_id: int) -> str:
    pref = db.get(AIUserSetting, user_id)
    if pref is None or pref.model_key not in MODELS:
        return DEFAULT_MODEL
    return pref.model_key


def record_metric(
    db: Session, user_id: int, kind: str, model: str,
    *, success: bool, duration_ms: int,
    reply: ModelReply | None = None,
) -> None:
    # Metadata ONLY; prompts, answers, credentials, and histories never stored.
    usd = reply.estimated_usd if reply is not None else None
    db.add(AIRequestMetric(
        user_id=user_id,
        model_key=model,
        request_kind=kind,
        success=success,
        duration_ms=max(0, duration_ms),
        input_tokens=reply.input_tokens if reply else None,
        output_tokens=reply.output_tokens if reply else None,
        estimated_microusd=round(usd * 1_000_000) if usd is not None else None,
    ))


def _require_available(key: str) -> None:
    if key not in MODELS:
        raise HTTPException(422, "Unbekanntes KI-Modell.")
    if not is_available(key):
        raise HTTPException(
            409, "Dieses kostenlose Modell ist noch nicht eingerichtet. "
                 "Prüfe den Free-Tier-API-Schlüssel und ggf. die Google-Free-Tier-Freigabe."
        )


def _view(db: Session, user_id: int) -> dict:
    chosen = get_selected_model(db, user_id)
    return {
        "selected": chosen,
        "models": public_catalog(),
        "selected_available": is_available(chosen),
        "description": (
            "Nur kostenlose Modelle im aktiven Free Tier. Die zentrale "
            "KI-Unterhaltung nutzt diese Auswahl. Kalender-/Aufgabenaktionen "
            "bleiben regelbasiert; Telegram-Morgenbriefings weiterhin ohne KI."
        ),
    }


@router.get("")
def config(db: Db, user: CurrentUser):
    return _view(db, user.id)


@router.patch("")
def select_model(payload: ModelUpdate, db: Db, user: CurrentUser):
    _require_available(payload.model_key)
    setting = db.get(AIUserSetting, user.id)
    if setting is None:
        setting = AIUserSetting(user_id=user.id, model_key=payload.model_key)
        db.add(setting)
    else:
        setting.model_key = payload.model_key
    db.commit()
    return _view(db, user.id)


@router.get("/usage")
def usage(db: Db, user: CurrentUser):
    from_date = datetime.now(timezone.utc) - timedelta(days=30)
    rows = db.scalars(
        select(AIRequestMetric).where(
            AIRequestMetric.user_id == user.id,
            AIRequestMetric.created_at >= from_date,
        ).order_by(AIRequestMetric.id.desc()).limit(2500)
    ).all()
    totals: dict[str, dict] = {}
    for row in rows:
        item = totals.setdefault(row.model_key, {
            "model_key": row.model_key,
            "requests": 0,
            "failed": 0,
            "known_input_tokens": 0,
            "known_output_tokens": 0,
            "cost_known_requests": 0,
            "estimated_usd": 0,
        })
        item["requests"] += 1
        if not row.success:
            item["failed"] += 1
        if row.input_tokens is not None:
            item["known_input_tokens"] += row.input_tokens
        if row.output_tokens is not None:
            item["known_output_tokens"] += row.output_tokens
        if row.estimated_microusd is not None:
            item["cost_known_requests"] += 1
            item["estimated_usd"] += row.estimated_microusd / 1_000_000
    return {
        "period_days": 30,
        "models": list(totals.values()),
        "note": "Es werden nur kostenlose Modelle angeboten. Die Nutzungsstatistik "
                "zeigt keine Abrechnung; überprüfe, dass deine Anbieteraccounts "
                "auf ihren kostenlosen Tarifen bleiben.",
    }


@router.post("/compare")
def compare_models(payload: CompareRequest, db: Db, user: CurrentUser):
    if payload.model_a == payload.model_b:
        raise HTTPException(422, "Wähle zwei unterschiedliche Modelle.")
    for key in (payload.model_a, payload.model_b):
        _require_available(key)
    # Free tiers have strict quotas. Ten attempts per rolling 24 hours
    # = maximum five side-by-side comparisons per user.
    threshold = datetime.now(timezone.utc) - timedelta(hours=24)
    used = db.scalar(select(func.count(AIRequestMetric.id)).where(
        AIRequestMetric.user_id == user.id,
        AIRequestMetric.request_kind == "compare",
        AIRequestMetric.created_at >= threshold,
    )) or 0
    if used >= 10:
        raise HTTPException(429, "Maximal fünf Modellvergleiche pro 24 Stunden möglich.")

    results: list[dict] = []
    system = (
        "Du bist ein sachlicher deutschsprachiger Assistenz-Tester. "
        "Beantworte die Frage klar und konkret, ohne persönliche Daten zu erfinden. "
        "Führe keinerlei Aktionen durch; dies ist ausschließlich ein Textvergleich. "
        "Begrenze die Antwort auf maximal 170 Wörter."
    )
    for key in (payload.model_a, payload.model_b):
        started = time.perf_counter()
        try:
            response = complete_text(
                key, system_prompt=system,
                user_content=payload.prompt.strip(),
                max_output_tokens=1400,
                temperature=0.2,
            )
            record_metric(
                db, user.id, "compare", key, success=True,
                duration_ms=response.duration_ms, reply=response,
            )
            results.append({
                "model_key": key,
                "success": True,
                "answer": response.text[:4500],
                "duration_ms": response.duration_ms,
                "input_tokens": response.input_tokens,
                "output_tokens": response.output_tokens,
                "estimated_usd": response.estimated_usd,
            })
        except ProviderError as exc:
            record_metric(
                db, user.id, "compare", key, success=False,
                duration_ms=round((time.perf_counter() - started) * 1000),
            )
            results.append({
                "model_key": key, "success": False,
                "error": str(exc),
                "answer": "",
                "duration_ms": round((time.perf_counter() - started) * 1000),
                "input_tokens": None, "output_tokens": None,
                "estimated_usd": None,
            })
        # Persist one attempt before the next API call, so even a later
        # interruption is counted against the daily spending guard.
        db.commit()

    return {
        "results": results,
        "prompt_is_stored": False,
        "selection_changed": False,
        "note": "Jeder Vergleich verbraucht zwei kostenlose Free-Tier-Anfragen. "
                "Bei ausgeschöpfter Quote wird kein kostenpflichtiges Modell genutzt.",
    }
