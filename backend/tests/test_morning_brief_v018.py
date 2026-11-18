"""v0.18 morning briefing tests. No Telegram, iCloud or ProxMenux network calls."""
from __future__ import annotations

import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test")
os.environ.setdefault("POSTGRES_DB", "test")

import sqlalchemy
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.auth import AuthContext
from app.database import Base
from app.models import (
    CalendarEvent, MorningBriefSetting, Project, ProjectTask, Reminder, User,
)
from app.routes.morning_brief import (
    ClaimResult, LinkRequest, SettingsUpdate,
    _local_due, change_settings, claim_due, confirm_pairing, create_pairing,
    delivery_result, disconnect, manual_for_telegram, ManualRequest, preview,
)
from app.services.daily import INBOX_PROJECT_TITLE
from app.services.morning_brief import render_morning_brief


class MorningBriefTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.user = User(username="max", password_hash="not-actual-password", is_active=True)
        self.db.add(self.user)
        self.db.commit()
        self.user_id = self.user.id
        self.internal = AuthContext(kind="service", user=None)
        self.mon = patch("app.routes.proxmenux.get_summary", return_value={"configured": False})
        self.mon.start()

    def tearDown(self):
        self.mon.stop()
        self.db.close()
        self.engine.dispose()

    def _create_preference(self, *, enabled=False, chat=123456) -> MorningBriefSetting:
        setting = MorningBriefSetting(
            user_id=self.user_id, enabled=enabled,
            telegram_chat_id=chat,
            brief_time="07:30", timezone="Europe/Berlin",
        )
        self.db.add(setting)
        self.db.commit()
        return setting

    def _make_due_now(self):
        now = datetime.now(timezone.utc).astimezone(ZoneInfo("Europe/Berlin"))
        self.db.get(MorningBriefSetting, self.user_id).brief_time = now.strftime("%H:%M")
        self.db.commit()

    def test_no_user_is_auto_subscribed(self):
        with self.assertRaises(HTTPException) as ctx:
            change_settings(SettingsUpdate(enabled=True), self.user, self.db)
        self.assertEqual(ctx.exception.status_code, 409)

    def test_pairing_code_is_single_use_and_not_stored_plaintext(self):
        issued = create_pairing(self.user, self.db)
        code = issued["code"]
        setting = self.db.get(MorningBriefSetting, self.user_id)
        self.assertNotEqual(setting.pairing_hash, code)
        self.assertEqual(len(setting.pairing_hash), 64)

        result = confirm_pairing(
            LinkRequest(code=code, telegram_chat_id=123456),
            self.internal, self.db,
        )
        self.assertTrue(result["ok"])
        self.assertEqual(self.db.get(MorningBriefSetting, self.user_id).telegram_chat_id, 123456)
        with self.assertRaises(HTTPException) as ctx:
            confirm_pairing(LinkRequest(code=code, telegram_chat_id=123456), self.internal, self.db)
        self.assertEqual(ctx.exception.status_code, 404)

    def test_wrong_code_cannot_link(self):
        create_pairing(self.user, self.db)
        with self.assertRaises(HTTPException) as ctx:
            confirm_pairing(
                LinkRequest(code="invalid-code-abc", telegram_chat_id=123456),
                self.internal, self.db,
            )
        self.assertEqual(ctx.exception.status_code, 404)

    def test_one_chat_cannot_link_two_users(self):
        first = self._create_preference()
        second = User(username="second", password_hash="x", is_active=True)
        self.db.add(second)
        self.db.commit()
        issued = create_pairing(second, self.db)
        with self.assertRaises(HTTPException) as ctx:
            confirm_pairing(
                LinkRequest(code=issued["code"], telegram_chat_id=first.telegram_chat_id),
                self.internal, self.db,
            )
        self.assertEqual(ctx.exception.status_code, 409)

    def test_multiple_active_users_prevents_forwarding_shared_task_data(self):
        self._create_preference(enabled=False)
        another = User(username="colleague", password_hash="x", is_active=True)
        self.db.add(another)
        self.db.commit()
        with self.assertRaises(HTTPException) as ctx:
            change_settings(SettingsUpdate(enabled=True), self.user, self.db)
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertEqual(claim_due(self.internal, self.db), [])

    def test_non_service_cannot_claim_messages(self):
        with self.assertRaises(HTTPException) as ctx:
            claim_due(AuthContext(kind="user", user=self.user), self.db)
        self.assertEqual(ctx.exception.status_code, 403)

    def test_no_broadcast_when_disabled(self):
        self._create_preference(enabled=False)
        self._make_due_now()
        self.assertEqual(claim_due(self.internal, self.db), [])

    def test_claim_exactly_once_even_when_due_is_polled_twice(self):
        self._create_preference(enabled=True)
        self._make_due_now()
        first = claim_due(self.internal, self.db)
        second = claim_due(self.internal, self.db)
        self.assertEqual(len(first), 1)
        self.assertEqual(first[0]["telegram_chat_id"], 123456)
        self.assertEqual(second, [])
        self.assertIn("Guten Morgen", first[0]["content"])
        self.assertTrue(first[0]["claim_token"])

    def test_result_requires_matching_claim(self):
        self._create_preference(enabled=True)
        self._make_due_now()
        claimed = claim_due(self.internal, self.db)[0]
        with self.assertRaises(HTTPException) as ctx:
            delivery_result(
                ClaimResult(user_id=self.user_id, claim_token="badtoken" * 5, success=True),
                self.internal, self.db,
            )
        self.assertEqual(ctx.exception.status_code, 409)

        result = delivery_result(
            ClaimResult(user_id=self.user_id, claim_token=claimed["claim_token"], success=True),
            self.internal, self.db,
        )
        self.assertEqual(result, {"ok": True})
        self.assertIsNotNone(self.db.get(MorningBriefSetting, self.user_id).last_sent_at)
        self.assertEqual(claim_due(self.internal, self.db), [])

    def test_failed_sends_are_not_automatically_retried(self):
        self._create_preference(enabled=True)
        self._make_due_now()
        item = claim_due(self.internal, self.db)[0]
        delivery_result(
            ClaimResult(user_id=self.user_id, claim_token=item["claim_token"], success=False),
            self.internal, self.db,
        )
        self.assertEqual(claim_due(self.internal, self.db), [])
        self.assertIn("fehlgeschlagen", self.db.get(MorningBriefSetting, self.user_id).last_error)

    def test_local_due_matches_timezone_and_is_not_repeated(self):
        pref = MorningBriefSetting(
            user_id=self.user_id, telegram_chat_id=123456,
            timezone="Europe/Berlin", brief_time="07:30",
        )
        clock = datetime(2026, 11, 18, 6, 31, tzinfo=timezone.utc)
        self.assertEqual(_local_due(pref, clock), "2026-11-18")
        pref.last_claimed_date = "2026-11-18"
        self.assertIsNone(_local_due(pref, clock))
        pref.last_claimed_date = None
        self.assertIsNone(_local_due(pref, clock - timedelta(minutes=3)))

    def test_preview_renders_real_events_tasks_and_reminders(self):
        project = Project(title=INBOX_PROJECT_TITLE, status="active")
        self.db.add(project)
        self.db.flush()
        now = datetime(2026, 11, 18, 10, tzinfo=timezone.utc)
        self.db.add_all([
            CalendarEvent(
                title="Termin beim Kunden",
                start_at=now + timedelta(hours=1),
                end_at=now + timedelta(hours=2),
                all_day=False, source="manual",
            ),
            ProjectTask(
                title="Backup kontrollieren",
                project_id=project.id, status="todo",
                priority="high", due_date=now - timedelta(hours=1),
            ),
            Reminder(
                title="Support zurückrufen",
                due_at=now - timedelta(minutes=20), status="pending",
            ),
        ])
        self.db.commit()
        content = render_morning_brief(self.db, now=now, tz=ZoneInfo("Europe/Berlin"))
        self.assertIn("Termin beim Kunden", content)
        self.assertIn("Backup kontrollieren", content)
        self.assertIn("Support zurückrufen", content)
        self.assertIn("Mein Vorschlag", content)

    def test_unlink_disables_future_delivery_and_manual_lookup(self):
        self._create_preference(enabled=True)
        result = disconnect(self.user, self.db)
        self.assertFalse(result["enabled"])
        self.assertFalse(result["telegram_connected"])
        with self.assertRaises(HTTPException) as ctx:
            manual_for_telegram(ManualRequest(telegram_chat_id=123456), self.internal, self.db)
        self.assertEqual(ctx.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
