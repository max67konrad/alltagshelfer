import unittest

from app.services.action_intent import plan_explicit_actions


class ActionIntentTests(unittest.TestCase):
    def test_direct_task_creation_with_absolute_date(self):
        plan = plan_explicit_actions(
            [],
            "Die Backup-Prüfung für Server Orion soll am Freitag, 21. August 2026 stattfinden. Erstelle dafür eine Aufgabe.",
            now_local="2026-08-14T12:51+02:00",
            timezone_name="Europe/Berlin",
        )
        self.assertEqual(len(plan.actions), 1)
        action = plan.actions[0]
        self.assertEqual(action.action, "create_task")
        self.assertEqual(action.title, "Backup-Prüfung für Server Orion")
        self.assertTrue(action.due_at.startswith("2026-08-21T18:00"))

    def test_follow_up_trage_es_ein_uses_prior_request(self):
        history = [
            {
                "role": "user",
                "content": "Die Backup-Prüfung für Server Orion soll am Freitag, 21. August 2026 stattfinden. Erstelle dafür eine Aufgabe.",
            },
            {
                "role": "assistant",
                "content": "Die Backup-Prüfung sollte am Freitag, den 21. August 2026 durchgeführt werden.",
            },
        ]
        plan = plan_explicit_actions(
            history,
            "trage es ein",
            now_local="2026-08-14T12:51+02:00",
            timezone_name="Europe/Berlin",
        )
        self.assertEqual(len(plan.actions), 1)
        self.assertEqual(plan.actions[0].action, "create_task")
        self.assertEqual(plan.actions[0].title, "Backup-Prüfung für Server Orion")
        self.assertTrue(plan.actions[0].due_at.startswith("2026-08-21T18:00"))

    def test_natural_reminder(self):
        plan = plan_explicit_actions(
            [],
            "Erinnere mich morgen um 18 Uhr daran, am Projekt weiterzumachen.",
            now_local="2026-08-14T12:51+02:00",
            timezone_name="Europe/Berlin",
        )
        self.assertEqual(len(plan.actions), 1)
        action = plan.actions[0]
        self.assertEqual(action.action, "create_reminder")
        self.assertTrue(action.due_at.startswith("2026-08-15T18:00"))
        self.assertIn("Projekt weiterzumachen", action.title)

    def test_natural_calendar_event(self):
        plan = plan_explicit_actions(
            [],
            "Leg nächsten Samstag von 14 bis 16 Uhr einen Testtermin an.",
            now_local="2026-08-14T12:51+02:00",
            timezone_name="Europe/Berlin",
        )
        self.assertEqual(len(plan.actions), 1)
        action = plan.actions[0]
        self.assertEqual(action.action, "create_calendar_event")
        self.assertTrue(action.start_at.startswith("2026-08-15T14:00"))
        self.assertTrue(action.end_at.startswith("2026-08-15T16:00"))
        self.assertEqual(action.title.lower(), "testtermin")


if __name__ == "__main__":
    unittest.main()
