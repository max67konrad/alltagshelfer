from __future__ import annotations

import os
import unittest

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

from app.models import Project, ProjectTask
from app.services.assistant_lifecycle import plan_lifecycle_action


class AssistantLifecycleResolutionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)

        self.roller = Project(
            title="Roller Tuning Shop fuer 50-150ccm Motoren",
            status="active",
        )
        self.other = Project(
            title="Personal Assistant",
            status="active",
        )
        self.db.add_all([self.roller, self.other])
        self.db.flush()

        self.roller_test = ProjectTask(
            project_id=self.roller.id,
            title="test",
            status="todo",
            priority="normal",
        )
        self.other_test = ProjectTask(
            project_id=self.other.id,
            title="test",
            status="todo",
            priority="normal",
        )
        self.vergaser = ProjectTask(
            project_id=self.roller.id,
            title="Vergaser testen",
            status="todo",
            priority="high",
        )
        self.db.add_all([self.roller_test, self.other_test, self.vergaser])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_unquoted_task_title_resolves_in_selected_project(self):
        plan = plan_lifecycle_action(
            self.db,
            "Loesche die Aufgabe test im Projekt",
            project_id=self.roller.id,
        )
        self.assertIsNotNone(plan)
        self.assertEqual(plan.entity_type, "task")
        self.assertEqual(plan.entity_id, self.roller_test.id)
        self.assertEqual(plan.action, "delete")
        self.assertTrue(plan.requires_confirmation)

    def test_unquoted_long_task_title_resolves_in_selected_project(self):
        plan = plan_lifecycle_action(
            self.db,
            "Markiere die Aufgabe Vergaser testen als erledigt",
            project_id=self.roller.id,
        )
        self.assertIsNotNone(plan)
        self.assertEqual(plan.entity_id, self.vergaser.id)
        self.assertEqual(plan.action, "complete")

    def test_ambiguous_task_title_without_project_is_not_resolved(self):
        plan = plan_lifecycle_action(
            self.db,
            "Loesche die Aufgabe test",
        )
        self.assertIsNone(plan)

    def test_selected_project_can_be_archived_as_this_project(self):
        plan = plan_lifecycle_action(
            self.db,
            "Archiviere dieses Projekt",
            project_id=self.roller.id,
        )
        self.assertIsNotNone(plan)
        self.assertEqual(plan.entity_type, "project")
        self.assertEqual(plan.entity_id, self.roller.id)
        self.assertEqual(plan.action, "archive")


if __name__ == "__main__":
    unittest.main()
