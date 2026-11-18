from __future__ import annotations

import os
import unittest
from datetime import datetime, timedelta, timezone
import sys
import types
from unittest.mock import patch

os.environ.setdefault('POSTGRES_USER', 'test')
os.environ.setdefault('POSTGRES_PASSWORD', 'test')
os.environ.setdefault('POSTGRES_DB', 'test')

import sqlalchemy
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

_real_create_engine = sqlalchemy.create_engine
sqlalchemy.create_engine = lambda *args, **kwargs: _real_create_engine('sqlite+pysqlite:///:memory:')
from app.database import Base
sqlalchemy.create_engine = _real_create_engine

# The test does not authenticate or hash passwords; avoid requiring the
# production-only password backend in this isolated unit-test environment.
try:
    import pwdlib  # noqa: F401
except ImportError:
    fake_pwdlib = types.ModuleType('pwdlib')
    class FakeHasher:
        @classmethod
        def recommended(cls): return cls()
        def hash(self, value): return value
        def verify(self, value, hashed): return value == hashed
    fake_pwdlib.PasswordHash = FakeHasher
    sys.modules['pwdlib'] = fake_pwdlib

try:
    import groq  # noqa: F401
except ImportError:
    fake_groq = types.ModuleType('groq')
    class FakeGroq:
        def __init__(self, *args, **kwargs): pass
    class FakeAPIError(Exception): pass
    fake_groq.Groq = FakeGroq
    fake_groq.APIError = FakeAPIError
    sys.modules['groq'] = fake_groq

from app.models import AssistantConversation, AssistantMessage, User, CalendarIntegration, ExternalCalendar, CalendarEvent
from app.schemas import CentralAssistantChatRequest, AssistantConversationRename
from app.routes import central_assistant as service
from app.routes.calendar import list_events
from fastapi import HTTPException


class ChatThreadsTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite+pysqlite:///:memory:')
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.alex = User(username='alex', password_hash='not-real', is_active=True)
        self.other = User(username='another', password_hash='not-real', is_active=True)
        self.db.add_all([self.alex, self.other])
        self.db.commit()
        self.patches = [
            patch.object(service, '_snapshot', return_value='Keine Termine'),
            patch.object(service, 'homelab_context', return_value='Nicht eingerichtet'),
            patch.object(service, 'plain_completion', return_value='OK'),
        ]
        for item in self.patches: item.start()

    def tearDown(self):
        for item in reversed(self.patches): item.stop()
        self.db.close()
        self.engine.dispose()

    def test_two_threads_have_separate_context_and_can_be_reopened(self):
        first = service.chat(CentralAssistantChatRequest(content='Frage A', new_conversation=True), self.db, self.alex)
        second = service.chat(CentralAssistantChatRequest(content='Frage B', new_conversation=True), self.db, self.alex)
        self.assertNotEqual(first.conversation_id, second.conversation_id)
        self.assertEqual([m.content for m in service.list_conversation_messages(first.conversation_id, self.db, self.alex)], ['Frage A', 'OK'])
        self.assertEqual([m.content for m in service.list_conversation_messages(second.conversation_id, self.db, self.alex)], ['Frage B', 'OK'])
        followup = service.chat(CentralAssistantChatRequest(content='B weiter', conversation_id=second.conversation_id), self.db, self.alex)
        self.assertEqual(followup.conversation_id, second.conversation_id)
        self.assertEqual(len(service.list_conversation_messages(second.conversation_id, self.db, self.alex)), 4)
        self.assertEqual(len(service.list_conversations(self.db, self.alex)), 2)
        self.assertEqual(len(service.list_conversations(self.db, self.other)), 0)

    def test_cross_user_threads_cannot_be_read_or_deleted(self):
        result = service.chat(CentralAssistantChatRequest(content='Privater Test', new_conversation=True), self.db, self.alex)
        with self.assertRaises(HTTPException) as denial:
            service.list_conversation_messages(result.conversation_id, self.db, self.other)
        self.assertEqual(denial.exception.status_code, 404)
        with self.assertRaises(HTTPException):
            service.delete_conversation(result.conversation_id, self.db, self.other)
        with self.assertRaises(HTTPException):
            service.chat(CentralAssistantChatRequest(content='Hijack', conversation_id=result.conversation_id), self.db, self.other)

    def test_disabled_calendar_events_stay_in_db_but_not_ui_feed(self):
        link = CalendarIntegration(
            provider='apple', label='iCloud', server_url='https://caldav.icloud.com/',
            username='example@domain.test', secret_encrypted='fake', enabled=True,
        )
        self.db.add(link); self.db.flush()
        cal = ExternalCalendar(integration_id=link.id, external_url='https://example.test/cal/', name='Familie', enabled=True)
        self.db.add(cal);self.db.flush()
        now = datetime.now(timezone.utc)
        event = CalendarEvent(title='Privattermin', source='apple', external_id='uuid-example',
                              integration_id=link.id, external_calendar_id=cal.id,
                              start_at=now + timedelta(minutes=5), end_at=now + timedelta(hours=1))
        self.db.add(event); self.db.commit()
        kwargs = dict(db=self.db, start=now, end=now+timedelta(days=1))
        self.assertEqual(len(list_events(**kwargs)), 1)
        cal.enabled = False;self.db.commit()
        self.assertEqual(list_events(**kwargs), [])
        self.assertIsNotNone(self.db.get(CalendarEvent, event.id))
        cal.enabled = True;link.enabled = False;self.db.commit()
        self.assertEqual(list_events(**kwargs), [])

    def test_delete_one_thread_keeps_other(self):
        a = service.chat(CentralAssistantChatRequest(content='A', new_conversation=True), self.db, self.alex)
        b = service.chat(CentralAssistantChatRequest(content='B', new_conversation=True), self.db, self.alex)
        service.rename_conversation(b.conversation_id, AssistantConversationRename(title='Angepasster Titel'), self.db, self.alex)
        self.assertEqual(self.db.get(AssistantConversation, b.conversation_id).title, 'Angepasster Titel')
        service.delete_conversation(a.conversation_id, self.db, self.alex)
        self.assertIsNone(self.db.get(AssistantConversation, a.conversation_id))
        self.assertEqual(len(service.list_conversation_messages(b.conversation_id, self.db, self.alex)), 2)
        self.db.expire_all()
        self.assertEqual(len(self.db.scalars(select(AssistantMessage).where(AssistantMessage.conversation_id == a.conversation_id)).all()), 0)


if __name__ == '__main__':
    unittest.main()
