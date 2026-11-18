"""Lightweight Telegram text/voice assistant, independent of disabled idea features.

Only callable by the pre-existing internal bot service key; no old business,
idea or project tables are retrieved.
"""
from datetime import datetime
import os
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import AuthContext, require_auth
from app.database import get_db
from app.routes.central_assistant import _snapshot
from app.services.action_intent import plan_explicit_actions
from app.services.ai import AIServiceError, plain_completion
from app.services.daily import get_or_create_inbox_project
from app.services.homelab import homelab_context
from app.services.project_actions import execute_project_actions, format_action_results

router = APIRouter(tags=["telegram"])
ALLOW = {"create_task", "create_reminder", "create_calendar_event", "create_note"}


class TelegramMessage(BaseModel):
    content: str = Field(min_length=1, max_length=5000)


@router.post("/telegram/chat")
def telegram_chat(
    payload: TelegramMessage,
    db: Annotated[Session, Depends(get_db)],
    auth: Annotated[AuthContext, Depends(require_auth)],
):
    if auth.kind != "service":
        raise HTTPException(403, "Nur fuer den Telegram-Dienst")
    timezone_name = os.getenv("ASSISTANT_TIMEZONE", "Europe/Berlin")
    try:
        zone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        timezone_name, zone = "Europe/Berlin", ZoneInfo("Europe/Berlin")
    actions = plan_explicit_actions(
        [], payload.content.strip(),
        now_local=datetime.now(zone).isoformat(timespec="minutes"),
        timezone_name=timezone_name,
    ).actions
    if actions:
        if any(action.action not in ALLOW for action in actions):
            return {"message": "Ideen- und Projektverwaltung ist pausiert. Ich kann Aufgaben, Notizen, Termine und Erinnerungen anlegen."}
        inbox = get_or_create_inbox_project(db) if any(action.action in {"create_task", "create_note"} for action in actions) else None
        results = execute_project_actions(db, inbox, payload.content.strip(), actions)
        return {"message": format_action_results(results)}
    try:
        answer = plain_completion(
            "Du bist Alltagshelfer, ein praktischer persoenlicher Assistent. Antworte kurz und auf Deutsch. "
            "Nutze nur die gelieferten Kalender-, Aufgaben- und Homelab-Daten. Erfinde keine Fakten. "
            "Behaupte niemals, etwas angelegt oder geaendert zu haben, wenn keine Aktion stattgefunden hat.",
            f"APP-STATUS:\n{_snapshot(db)}\n\n{homelab_context(db, payload.content)}\n\nNACHRICHT:\n{payload.content}",
            max_completion_tokens=650,
            temperature=0.25,
        )
    except AIServiceError as exc:
        raise HTTPException(502, "Groq ist gerade nicht erreichbar") from exc
    return {"message": answer}
