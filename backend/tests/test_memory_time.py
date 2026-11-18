from __future__ import annotations

import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test")
os.environ.setdefault("POSTGRES_DB", "test")

import sqlalchemy
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

_real_create_engine = sqlalchemy.create_engine
sqlalchemy.create_engine = lambda *args, **kwargs: _real_create_engine("sqlite+pysqlite:///:memory:")
from app.database import Base
sqlalchemy.create_engine = _real_create_engine
from app.models import CalendarEvent, CalendarPreference, DayPlan
from app.services.memory_context import parse_temporal_query, structured_memory_context


class TemporalParserTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 8, 13, 12, 51, tzinfo=ZoneInfo("Europe/Berlin"))

    def test_exact_today_range(self):
        parsed = parse_temporal_query(
            "was mach ich heute ab 13 uhr bis 14 uhr",
            self.now,
        )
        self.assertTrue(parsed.is_temporal)
        self.assertEqual(parsed.date_start.isoformat(), "2026-08-13")
        self.assertEqual(parsed.minute_start, 13 * 60)
        self.assertEqual(parsed.minute_end, 14 * 60)
        self.assertTrue(parsed.wants_calendar)

    def test_week_availability_duration(self):
        parsed = parse_temporal_query(
            "wann habe ich diese woche 2 stunden frei",
            self.now,
        )
        self.assertTrue(parsed.wants_availability)
        self.assertEqual(parsed.duration_minutes, 120)
        self.assertEqual(parsed.date_start.isoformat(), "2026-08-10")
        self.assertEqual(parsed.date_end.isoformat(), "2026-08-16")

    def test_tomorrow_evening(self):
        parsed = parse_temporal_query("was steht morgen abend an", self.now)
        self.assertEqual(parsed.date_start.isoformat(), "2026-08-14")
        self.assertEqual(parsed.minute_start, 18 * 60)
        self.assertEqual(parsed.minute_end, 22 * 60)


class StructuredMemoryTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add(CalendarPreference(
            timezone="Europe/Berlin",
            day_start="08:00",
            day_end="22:00",
            default_focus_minutes=60,
        ))
        self.db.add(CalendarEvent(
            title="Roller Vergaser touch",
            description="Vergaser zurueckschicken.",
            location="Bei Moritz",
            start_at=datetime(2026, 8, 13, 11, 0, tzinfo=timezone.utc),
            end_at=datetime(2026, 8, 13, 12, 0, tzinfo=timezone.utc),
            all_day=False,
            source="manual",
        ))
        self.db.add(DayPlan(
            date_key="2026-08-13",
            summary="Alter Testplan",
            items=[{
                "start": "00:00",
                "end": "01:00",
                "title": "test",
                "kind": "task",
                "reason": "fallback",
            }],
        ))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_exact_time_question_finds_event(self):
        fake_now = datetime(2026, 8, 13, 10, 51, tzinfo=timezone.utc)
        with patch("app.services.memory_context.datetime") as dt:
            dt.now.return_value = fake_now
            dt.combine.side_effect = datetime.combine
            context = structured_memory_context(
                self.db,
                "was mach ich heute ab 13 uhr bis 14 uhr",
            )
        self.assertIsNotNone(context.answer)
        self.assertIn("Roller Vergaser touch", context.answer)
        self.assertEqual(len(context.sources), 1)
        self.assertEqual(context.sources[0].kind, "event")


if __name__ == "__main__":
    unittest.main()
