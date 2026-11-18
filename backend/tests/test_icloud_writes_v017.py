"""No-live-network checks for safe iCloud writes in v0.17."""
from __future__ import annotations

import os
import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test")
os.environ.setdefault("POSTGRES_DB", "test")

from icalendar import Calendar, Event
from app.models import CalendarEvent, ExternalCalendar
from app.services.calendar_sync import (
    CalendarSyncConflict,
    _checked_remote_event,
    _event_snapshot,
    _parse_remote_event,
    delete_remote_event,
    update_remote_event,
)


START = datetime(2026, 11, 25, 10, 0, tzinfo=timezone.utc)
END = START + timedelta(hours=1)


class FakeResource:
    url = "https://caldav.example.test/user/event.ics"

    def __init__(self, *, summary="Testtermin", recurring=False, invite=False):
        self.doc = Calendar()
        self.doc.add("version", "2.0")
        self.item = Event()
        self.item.add("uid", "iphone-uid-123")
        self.item.add("summary", summary)
        self.item.add("dtstart", START)
        self.item.add("dtend", END)
        if recurring:
            self.item.add("rrule", {"freq": "weekly"})
        if invite:
            self.item.add("organizer", "mailto:someone@example.test")
            self.item.add("attendee", "mailto:user@example.test")
        self.doc.add_component(self.item)
        self.loaded = 0
        self.saved = 0
        self.deleted = 0

    def load(self):
        self.loaded += 1
        return self

    def get_icalendar_instance(self):
        return self.doc

    def get_icalendar_component(self):
        return self.item

    @contextmanager
    def edit_icalendar_component(self):
        yield self.item

    def save(self):
        self.saved += 1

    def delete(self):
        self.deleted += 1


class FakeCalendar:
    def __init__(self, remote):
        self.remote = remote

    def event_by_url(self, href):
        assert href == self.remote.url
        return self.remote


class FakeDb:
    def __init__(self, writable=True):
        self.external = ExternalCalendar(
            id=4, integration_id=2,
            external_url="https://caldav.example.test/user/",
            enabled=True, writable=writable, name="Privat",
        )

    def get(self, _type, _id):
        return self.external

    def scalar(self, _stmt):
        return None


def local_event() -> CalendarEvent:
    return CalendarEvent(
        id=42,
        title="Testtermin",
        description=None,
        location=None,
        start_at=START,
        end_at=END,
        all_day=False,
        source="apple",
        external_calendar_id=4,
        external_uid="iphone-uid-123",
        external_href=FakeResource.url,
        read_only=False,
    )


class ICloudWriteTests(unittest.TestCase):
    def test_plain_iphone_event_is_writable_candidate(self):
        parsed = _parse_remote_event(FakeResource(), ZoneInfo("Europe/Berlin"))
        self.assertTrue(parsed["editable"])
        self.assertEqual(parsed["uid"], "iphone-uid-123")

    def test_recurring_event_is_never_an_editable_candidate(self):
        parsed = _parse_remote_event(FakeResource(recurring=True), ZoneInfo("Europe/Berlin"))
        self.assertFalse(parsed["editable"])

    def test_invitation_is_never_an_editable_candidate(self):
        parsed = _parse_remote_event(FakeResource(invite=True), ZoneInfo("Europe/Berlin"))
        self.assertFalse(parsed["editable"])

    def test_matching_remote_snapshot_passes(self):
        remote = FakeResource()
        event = local_event()
        self.assertIs(
            _checked_remote_event(FakeDb(), FakeCalendar(remote), event, _event_snapshot(event)),
            remote,
        )
        self.assertEqual(remote.loaded, 1)

    def test_stale_iphone_event_refused(self):
        remote = FakeResource(summary="Schon am iPhone geändert")
        event = local_event()
        with self.assertRaises(CalendarSyncConflict) as ctx:
            _checked_remote_event(FakeDb(), FakeCalendar(remote), event, _event_snapshot(event))
        self.assertIn("synchronisieren", str(ctx.exception))

    def test_recurring_master_refused_before_write(self):
        remote = FakeResource(recurring=True)
        event = local_event()
        with self.assertRaises(CalendarSyncConflict):
            _checked_remote_event(FakeDb(), FakeCalendar(remote), event, _event_snapshot(event))

    def test_invitation_refused_before_write(self):
        remote = FakeResource(invite=True)
        event = local_event()
        with self.assertRaises(CalendarSyncConflict):
            _checked_remote_event(FakeDb(), FakeCalendar(remote), event, _event_snapshot(event))

    def test_update_writes_event_directly_to_icloud(self):
        event = local_event()
        before = _event_snapshot(event)
        event.title = "Geänderter Termin"
        remote = FakeResource()
        fake_client = type("Client", (), {"close": lambda self: None})()
        with patch("app.services.calendar_sync._load_remote_calendar",
                   return_value=(None, fake_client, FakeCalendar(remote))):
            update_remote_event(FakeDb(), event, expected=before)
        self.assertEqual(remote.item["SUMMARY"], "Geänderter Termin")
        self.assertEqual(remote.saved, 1)

    def test_delete_refuses_changed_remote_event(self):
        event = local_event()
        remote = FakeResource(summary="Jetzt anderer Termin")
        fake_client = type("Client", (), {"close": lambda self: None})()
        with patch("app.services.calendar_sync._load_remote_calendar",
                   return_value=(None, fake_client, FakeCalendar(remote))):
            with self.assertRaises(CalendarSyncConflict):
                delete_remote_event(FakeDb(), event)
        self.assertEqual(remote.deleted, 0)

    def test_delete_matching_event(self):
        event = local_event()
        remote = FakeResource()
        fake_client = type("Client", (), {"close": lambda self: None})()
        with patch("app.services.calendar_sync._load_remote_calendar",
                   return_value=(None, fake_client, FakeCalendar(remote))):
            delete_remote_event(FakeDb(), event)
        self.assertEqual(remote.deleted, 1)

    def test_read_only_calendar_refuses_remote_write(self):
        event = local_event()
        event.title = "Neuer Titel"
        with self.assertRaisesRegex(Exception, "nicht beschreibbar"):
            update_remote_event(FakeDb(writable=False), event, expected={})


if __name__ == "__main__":
    unittest.main()
