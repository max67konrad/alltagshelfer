from __future__ import annotations

import os
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone

os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test")
os.environ.setdefault("POSTGRES_DB", "test")
os.environ.setdefault("INTERNAL_API_KEY", "test-calendar-secret-key")

import sqlalchemy
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

_real_create_engine = sqlalchemy.create_engine
sqlalchemy.create_engine = lambda *args, **kwargs: _real_create_engine("sqlite+pysqlite:///:memory:")
from app.database import Base
sqlalchemy.create_engine = _real_create_engine

from app.models import CalendarEvent, CalendarIntegration, CalendarPreference, ExternalCalendar
from app.services.calendar_sync import (
    _connection_error_message,
    _get_client,
    _remote_key,
    decrypt_secret,
    disconnect_integration,
    encrypt_secret,
)


class CalendarIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_calendar_secret_roundtrip(self):
        encrypted = encrypt_secret("abcd-efgh-ijkl-mnop")
        self.assertNotIn("abcd", encrypted)
        self.assertEqual(decrypt_secret(encrypted), "abcd-efgh-ijkl-mnop")

    def test_icloud_client_uses_direct_davclient_without_feature_profile(self):
        calls = []

        class FakeDAVClient:
            def __init__(self, **kwargs):
                calls.append(kwargs)

        fake_module = types.ModuleType("caldav")
        fake_module.DAVClient = FakeDAVClient
        original = sys.modules.get("caldav")
        sys.modules["caldav"] = fake_module
        try:
            _get_client(
                provider="apple",
                server_url="https://caldav.icloud.com/",
                username="apple@example.com",
                password="app-password",
            )
        finally:
            if original is None:
                sys.modules.pop("caldav", None)
            else:
                sys.modules["caldav"] = original

        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["url"], "https://caldav.icloud.com/")
        self.assertEqual(calls[0]["username"], "apple@example.com")
        self.assertEqual(calls[0]["password"], "app-password")
        self.assertNotIn("features", calls[0])

    def test_calendar_connection_error_explains_401(self):
        class FakeResponse:
            status_code = 401

        exc = RuntimeError("authentication failed")
        exc.response = FakeResponse()
        message = _connection_error_message(exc, stage="iCloud-CalDAV-Verbindung")
        self.assertIn("HTTP 401", message)
        self.assertIn("App-spezifisches Passwort", message)

    def test_remote_key_for_assistant_uid_is_stable_when_time_changes(self):
        a = _remote_key(
            integration_id=1,
            calendar_id=2,
            uid="ideas-ai-42@test",
            recurrence_id=None,
            start_at=datetime(2026, 8, 14, 10, tzinfo=timezone.utc),
        )
        b = _remote_key(
            integration_id=1,
            calendar_id=2,
            uid="ideas-ai-42@test",
            recurrence_id=None,
            start_at=datetime(2026, 8, 14, 12, tzinfo=timezone.utc),
        )
        self.assertEqual(a, b)

    def test_disconnect_removes_imports_but_keeps_assistant_created_copy(self):
        integration = CalendarIntegration(
            provider="apple",
            label="iCloud",
            server_url="https://caldav.icloud.com/",
            username="test@example.com",
            secret_encrypted=encrypt_secret("abcd-efgh"),
        )
        self.db.add(integration)
        self.db.flush()
        calendar = ExternalCalendar(
            integration_id=integration.id,
            external_url="https://example.test/cal/",
            name="Privat",
            enabled=True,
            writable=True,
            is_default_target=True,
        )
        self.db.add(calendar)
        self.db.flush()
        pref = CalendarPreference(default_external_calendar_id=calendar.id)
        self.db.add(pref)
        now = datetime.now(timezone.utc)
        imported = CalendarEvent(
            title="Von iCloud",
            start_at=now,
            end_at=now + timedelta(hours=1),
            source="apple",
            external_id="caldav:imported",
            integration_id=integration.id,
            external_calendar_id=calendar.id,
            external_uid="external-uid",
            read_only=True,
        )
        created = CalendarEvent(
            title="Vom Assistant",
            start_at=now,
            end_at=now + timedelta(hours=1),
            source="apple",
            external_id="caldav:created",
            integration_id=integration.id,
            external_calendar_id=calendar.id,
            external_uid="ideas-ai-1@test",
            read_only=False,
        )
        self.db.add_all([imported, created])
        self.db.commit()
        created_id = created.id

        disconnect_integration(self.db, integration)

        self.assertIsNone(self.db.scalar(select(CalendarEvent).where(CalendarEvent.title == "Von iCloud")))
        kept = self.db.get(CalendarEvent, created_id)
        self.assertIsNotNone(kept)
        self.assertEqual(kept.source, "manual")
        self.assertIsNone(kept.integration_id)
        self.assertIsNone(kept.external_id)
        pref = self.db.scalar(select(CalendarPreference))
        self.assertIsNone(pref.default_external_calendar_id)


if __name__ == "__main__":
    unittest.main()
