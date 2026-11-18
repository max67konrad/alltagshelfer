"""Small Telegram-compatible action endpoint, without legacy idea/project APIs."""
from datetime import datetime
import os
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import AuthContext, require_auth
from app.database import get_db
from app.schemas import AssistantActionRequest, AssistantActionResponse
from app.services.action_intent import plan_explicit_actions
from app.services.daily import get_or_create_inbox_project
from app.services.project_actions import execute_project_actions, format_action_results

router = APIRouter(tags=["daily-actions"])
ALLOW = {"create_task", "create_reminder", "create_calendar_event", "create_note"}


@router.post("/assistant/actions", response_model=AssistantActionResponse)
def execute_daily_action(
    payload: AssistantActionRequest,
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
    if not actions or any(action.action not in ALLOW for action in actions):
        raise HTTPException(422, "Erkannt werden derzeit nur Aufgaben, Erinnerungen, Notizen und Kalendertermine.")
    inbox = get_or_create_inbox_project(db) if any(action.action in {"create_task", "create_note"} for action in actions) else None
    results = execute_project_actions(db, inbox, payload.content.strip(), actions)
    return AssistantActionResponse(message=format_action_results(results), executed_actions=results)
