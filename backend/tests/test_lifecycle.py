from __future__ import annotations

import os
import unittest

os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test")
os.environ.setdefault("POSTGRES_DB", "test")

from app.schemas import ProjectTaskUpdate, ReminderUpdate


class LifecycleSchemaTests(unittest.TestCase):
    def test_task_can_be_archived(self):
        payload = ProjectTaskUpdate(status="archived")
        self.assertEqual(payload.status, "archived")

    def test_reminder_can_be_archived(self):
        payload = ReminderUpdate(status="archived")
        self.assertEqual(payload.status, "archived")


if __name__ == "__main__":
    unittest.main()
