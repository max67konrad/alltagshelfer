from __future__ import annotations

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test")
os.environ.setdefault("POSTGRES_DB", "test")
os.environ.setdefault("ASSISTANT_TIMEZONE", "Europe/Berlin")

import sqlalchemy
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

_real_create_engine = sqlalchemy.create_engine
sqlalchemy.create_engine = lambda *args, **kwargs: _real_create_engine("sqlite+pysqlite:///:memory:")
from app.database import Base
sqlalchemy.create_engine = _real_create_engine

from app.models import (
    AssistantActionLog,
    CalendarEvent,
    CalendarIntegration,
    CalendarPreference,
    ExternalCalendar,
    Idea,
    Note,
    Project,
    ProjectTask,
    Reminder,
)
from app.schemas import ProjectActionSpec
from app.services.project_actions import execute_project_actions


class ProjectActionExecutionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.project = Project(
            title="Personal Assistant",
            description="Test",
            status="active",
        )
        self.db.add(self.project)
        self.db.commit()
        self.db.refresh(self.project)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_explicit_actions_create_real_entities(self):
        actions = [
            ProjectActionSpec(
                action="create_task",
                title="Backup pruefen",
                description="Orion Backup testen",
                priority="high",
                due_at="2026-08-21T18:00:00+02:00",
            ),
            ProjectActionSpec(
                action="create_calendar_event",
                title="Backup-Pruefung Orion",
                start_at="2026-08-21T00:00:00+02:00",
                all_day=True,
            ),
            ProjectActionSpec(
                action="create_note",
                title="Backup Kontext",
                content="Server Orion am Freitag pruefen.",
            ),
            ProjectActionSpec(
                action="create_idea",
                title="Backup Dashboard",
                original_text="Ein Dashboard fuer Backup-Pruefungen bauen.",
            ),
            ProjectActionSpec(
                action="create_project",
                title="Backup Automation",
                description="Backup-Pruefungen automatisieren.",
            ),
        ]
        results = execute_project_actions(
            self.db,
            self.project,
            "Trage das ein und speichere die weiteren Punkte.",
            actions,
        )

        self.assertEqual(len(results), 5)
        self.assertTrue(all(item.status == "created" for item in results))
        self.assertEqual(self.db.scalar(select(ProjectTask).where(ProjectTask.project_id == self.project.id)).title, "Backup pruefen")
        self.assertEqual(self.db.scalar(select(CalendarEvent).where(CalendarEvent.project_id == self.project.id)).source, "assistant")
        self.assertEqual(self.db.scalar(select(Note).where(Note.project_id == self.project.id)).title, "Backup Kontext")
        self.assertEqual(self.db.scalar(select(Idea).where(Idea.title == "Backup Dashboard")).status, "inbox")
        self.assertIsNotNone(self.db.scalar(select(Project).where(Project.title == "Backup Automation")))
        self.assertEqual(len(self.db.scalars(select(AssistantActionLog)).all()), 5)


    def test_global_calendar_and_reminder_actions_work_without_project(self):
        actions = [
            ProjectActionSpec(
                action="create_calendar_event",
                title="Testtermin",
                start_at="2026-08-15T14:00:00+02:00",
                end_at="2026-08-15T16:00:00+02:00",
                all_day=False,
            ),
            ProjectActionSpec(
                action="create_reminder",
                title="Backup pruefen",
                due_at="2026-08-15T18:00:00+02:00",
            ),
        ]
        results = execute_project_actions(
            self.db,
            None,
            "Globale Aktionen",
            actions,
        )

        self.assertEqual([item.status for item in results], ["created", "created"])
        event = self.db.scalar(select(CalendarEvent).where(CalendarEvent.title == "Testtermin"))
        reminder = self.db.scalar(select(Reminder).where(Reminder.title == "Backup pruefen"))
        self.assertIsNone(event.project_id)
        self.assertIsNone(reminder.project_id)

    def test_calendar_action_uses_default_external_calendar_when_configured(self):
        integration = CalendarIntegration(
            provider="apple",
            label="iCloud",
            server_url="https://caldav.icloud.com/",
            username="test@example.com",
            secret_encrypted="encrypted",
        )
        self.db.add(integration)
        self.db.flush()
        external = ExternalCalendar(
            integration_id=integration.id,
            external_url="https://example.test/calendar/",
            name="Privat",
            enabled=True,
            writable=True,
            is_default_target=True,
        )
        self.db.add(external)
        self.db.flush()
        self.db.add(CalendarPreference(default_external_calendar_id=external.id))
        self.db.commit()

        action = ProjectActionSpec(
            action="create_calendar_event",
            title="Sync-Test",
            start_at="2026-08-15T14:00:00+02:00",
            end_at="2026-08-15T15:00:00+02:00",
        )
        with patch("app.services.project_actions.push_new_event") as mocked:
            results = execute_project_actions(self.db, self.project, "Trag den Termin ein", [action])

        self.assertEqual(results[0].status, "created")
        mocked.assert_called_once()
        self.assertEqual(mocked.call_args.args[2].id, external.id)
        self.assertFalse(mocked.call_args.kwargs["commit"])

    def test_same_action_request_is_idempotent(self):
        actions = [
            ProjectActionSpec(
                action="create_task",
                title="Backup pruefen",
                due_at="2026-08-21T18:00:00+02:00",
            )
        ]
        first = execute_project_actions(
            self.db,
            self.project,
            "Trage es ein",
            actions,
        )
        second = execute_project_actions(
            self.db,
            self.project,
            "Trage es ein",
            actions,
        )

        self.assertEqual(first[0].status, "created")
        self.assertEqual(second[0].status, "already_done")
        self.assertEqual(len(self.db.scalars(select(ProjectTask)).all()), 1)
        self.assertEqual(len(self.db.scalars(select(AssistantActionLog)).all()), 1)


if __name__ == "__main__":
    unittest.main()
