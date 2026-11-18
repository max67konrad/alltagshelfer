from __future__ import annotations

import os
import unittest
import sys
import types


class _DummyPasswordHash:
    @classmethod
    def recommended(cls):
        return cls()

    def hash(self, value):
        return "dummy-hash"

    def verify(self, value, hashed):
        return True


pwdlib = types.ModuleType("pwdlib")
pwdlib.PasswordHash = _DummyPasswordHash
sys.modules.setdefault("pwdlib", pwdlib)


class _DummyGroq:
    def __init__(self, *args, **kwargs):
        pass


class _DummyAPIError(Exception):
    pass


groq_module = types.ModuleType("groq")
groq_module.Groq = _DummyGroq
groq_module.APIError = _DummyAPIError
sys.modules.setdefault("groq", groq_module)

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test")
os.environ.setdefault("POSTGRES_DB", "test")
os.environ.setdefault("GROQ_API_KEY", "test")

import sqlalchemy

_real_create_engine = sqlalchemy.create_engine
sqlalchemy.create_engine = lambda *args, **kwargs: _real_create_engine("sqlite+pysqlite:///:memory:")
from app.database import Base
sqlalchemy.create_engine = _real_create_engine

from app.models import (
    BusinessOpportunity,
    Idea,
    NewsItem,
    NewsPreference,
    NewsRun,
    Project,
    ProjectTask,
)
from app.routes.news import _render_daily_brief, _select_brief_news


class DailyBriefTests(unittest.TestCase):
    def _news(self, *, headline: str, category: str = "tech", importance: int = 8, relevance: int = 8) -> NewsItem:
        return NewsItem(
            news_run_id=1,
            category=category,
            headline=headline,
            summary="Konkrete Zusammenfassung der einzelnen Meldung mit genug Kontext.",
            bullet_points=["Ein konkreter Kernpunkt der Meldung."],
            detail_summary="Ausfuehrlicher Kontext zur konkreten Einzelmeldung. " * 8,
            why_relevant="Relevant fuer die gespeicherten Interessen.",
            importance_score=importance,
            personal_relevance_score=relevance,
            tags=["Test"],
            source_title=headline,
            source_url="https://example.com/news/2026/08/test-artikel",
            source_snippet="Snippet",
            source_published_at="2026-08-14",
        )

    def test_generic_news_pages_are_not_used_in_brief(self):
        run = NewsRun(overview="test", categories=["germany", "tech"])
        generic = self._news(
            headline="Deutschland | Aktuelle Nachrichten, Hintergründe und Kommentare",
            category="germany",
            importance=10,
            relevance=10,
        )
        specific = self._news(
            headline="Bundestag beschließt neue Regeln für digitale Dienste",
            category="tech",
        )
        run.items = [generic, specific]

        selected = _select_brief_news(run, limit=4)
        self.assertEqual([item.headline for item in selected], [specific.headline])

    def test_brief_is_compact_and_grouped(self):
        run = NewsRun(overview="test", categories=["tech"])
        run.items = [self._news(headline="Neue Linux-Sicherheitslücke wird gepatcht")]
        pref = NewsPreference(
            topics=["tech"],
            custom_interests="Linux",
            brief_time="07:30",
            brief_length="normal",
            telegram_enabled=True,
            timezone="Europe/Berlin",
        )
        project = Project(
            id=1,
            title="Personal Assistant",
            description="Eine sehr lange Beschreibung, die im Brief nicht erscheinen soll.",
            status="active",
        )
        task = ProjectTask(
            id=1,
            project_id=1,
            title="API testen",
            status="todo",
            priority="high",
            due_date=datetime(2026, 8, 13, 12, 0, tzinfo=timezone.utc),
        )
        opportunity = BusinessOpportunity(
            title="AI Ops Helper",
            tagline="test",
            problem="p",
            solution="s",
            target_customer="t",
            monetization="m",
            differentiation="d",
            technical_approach="a",
            mvp="mvp",
            validation_steps="v",
            strengths="s",
            risks="r",
            recommendation="pursue",
            recommendation_reason="gut",
            source="generated",
            status="new",
            total_score=8.2,
            difficulty_score=4,
            effort_score=4,
            start_capital_score=2,
            scalability_score=9,
            market_potential_score=8,
            monetization_score=8,
            competition_score=5,
            automation_score=9,
            time_to_revenue_score=7,
            personal_fit_score=9,
        )
        ideas = [
            Idea(title=f"Idee {idx}", original_text="x", status="inbox", source="web")
            for idx in range(4)
        ]
        data = {
            "now_local": datetime(2026, 8, 14, 7, 30, tzinfo=ZoneInfo("Europe/Berlin")),
            "timezone": ZoneInfo("Europe/Berlin"),
            "events_today": [],
            "due_today": [],
            "overdue": [task],
            "reminders_today": [],
            "projects": [project],
            "inbox_ideas": ideas,
            "opportunities": [opportunity],
            "open_tasks_by_project": {1: 1},
            "run": run,
        }

        content = _render_daily_brief(data, pref)
        self.assertIn("⚠️ Überfällig", content)
        self.assertIn("🔨 Projektfokus", content)
        self.assertIn("📰 Wichtigste Meldungen", content)
        self.assertIn("💡 Inbox", content)
        self.assertIn("4 Ideen warten auf Sichtung", content)
        self.assertNotIn("Eine sehr lange Beschreibung", content)
        self.assertNotIn("Idee 0", content)
        self.assertLess(len(content), 1800)


if __name__ == "__main__":
    unittest.main()
