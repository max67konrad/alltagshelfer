"""Offline tests for v0.19 fixed-source news, filters, bookmarks and safe URLs."""
from __future__ import annotations

import hashlib
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test")
os.environ.setdefault("POSTGRES_DB", "test")

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import EditorialNewsState, User
from app.routes.live_news import (
    NewsSettingsUpdate, StoryStateUpdate, _stories,
    change_settings, get_settings, saved_stories, update_story_state,
)
from app.services import editorial_news as news


NOW = datetime(2026, 11, 18, 12, 0, tzinfo=timezone.utc)


def rss(title: str, link: str, date: str = "Wed, 18 Nov 2026 10:00:00 GMT") -> bytes:
    return (
        '<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel>'
        '<title>Editorial feed</title>'
        '<item><title>' + title + '</title><description>Eine überprüfbare Meldung.</description>'
        '<link>' + link + '</link><pubDate>' + date + '</pubDate></item>'
        '</channel></rss>'
    ).encode("utf-8")


ATOM = b"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
<title>heise IT</title>
<entry>
<title>OpenAI stellt ein neues KI-Modell vor</title>
<link href="https://www.heise.de/news/Neue-Technologie-123456.html"/>
<updated>2026-11-18T10:15:00Z</updated>
<summary>Technischer Hintergrund.</summary>
</entry>
</feed>
"""


class FeedParserTests(unittest.TestCase):
    def test_official_rss_article(self):
        source = news.SOURCE_BY_ID["tagesschau_inland"]
        rows = news.parse_feed(source, rss(
            "Bundesweite aktuelle Nachrichten", "https://www.tagesschau.de/inland/test-100.html",
        ), now=NOW)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source"], "tagesschau")
        self.assertIn("deutschland", rows[0]["topics"])
        self.assertEqual(rows[0]["published_at"], "2026-11-18T10:00:00+00:00")
        self.assertEqual(len(rows[0]["id"]), 64)

    def test_official_atom_detects_ai_keywords(self):
        source = news.SOURCE_BY_ID["heise_it"]
        rows = news.parse_feed(source, ATOM, now=NOW)
        self.assertEqual(len(rows), 1)
        self.assertIn("it", rows[0]["topics"])
        self.assertIn("ki", rows[0]["topics"])
        self.assertEqual(rows[0]["source"], "heise online")

    def test_security_feed_has_security_tag_without_ai(self):
        source = news.SOURCE_BY_ID["heise_security"]
        rows = news.parse_feed(source, rss(
            "Eine kritische Sicherheitslücke entdeckt",
            "https://www.heise.de/security/meldung-10000.html",
        ), now=NOW)
        self.assertEqual(len(rows), 1)
        self.assertIn("sicherheit", rows[0]["topics"])

    def test_tracker_queries_removed_and_deduplicated(self):
        source = news.SOURCE_BY_ID["heise_it"]
        first = news.parse_feed(source, rss(
            "Wichtige IT-Nachricht heute", "https://www.heise.de/news/Artikel-123.html?utm_source=rss",
        ), now=NOW)
        second = news.parse_feed(source, rss(
            "Wichtige IT-Nachricht heute", "https://www.heise.de/news/Artikel-123.html",
        ), now=NOW)
        result = news._combine([first, second])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["url"], "https://www.heise.de/news/Artikel-123.html")

    def test_dedup_preserves_multiple_source_sections(self):
        inland = news.parse_feed(
            news.SOURCE_BY_ID["tagesschau_inland"],
            rss("Diese Meldung betrifft auch die Welt", "https://www.tagesschau.de/inland/test-100.html"),
            now=NOW,
        )
        world = news.parse_feed(
            news.SOURCE_BY_ID["tagesschau_welt"],
            rss("Diese Meldung betrifft auch die Welt", "https://www.tagesschau.de/inland/test-100.html"),
            now=NOW,
        )
        combined = news._combine([inland, world])
        self.assertEqual(len(combined), 1)
        self.assertEqual(combined[0]["source_ids"], ["tagesschau_inland", "tagesschau_welt"])
        self.assertEqual(set(combined[0]["topics"]), {"deutschland", "welt"})

    def test_reject_untrusted_or_unencrypted_article_destinations(self):
        source = news.SOURCE_BY_ID["heise_it"]
        for url in (
            "http://www.heise.de/news/a.html",
            "https://evil.example.net/a.html",
            "https://www.heise.de.evil.example.net/a.html",
            "https://user:secret@www.heise.de/a.html",
            "https://www.heise.de:8080/news/a.html",
            "javascript:alert(1)",
        ):
            self.assertIsNone(news.canonical_link(url, source), url)

    def test_old_future_and_sponsored_entries_discarded(self):
        source = news.SOURCE_BY_ID["tagesschau_inland"]
        old = rss("Ein alter Nachrichtentitel", "https://www.tagesschau.de/inland/old-100.html",
                  "Mon, 02 Nov 2026 10:00:00 GMT")
        future = rss("Eine künftige Nachricht", "https://www.tagesschau.de/inland/future-100.html",
                     "Fri, 20 Nov 2026 10:00:00 GMT")
        ad = rss("Anzeige: Neues Software-Angebot", "https://www.tagesschau.de/inland/ad-100.html")
        for doc in (old, future, ad):
            self.assertEqual(news.parse_feed(source, doc, now=NOW), [])

    def test_html_is_plain_text_and_length_is_bounded(self):
        clean = news.clean_text("<b>Verifiziert</b> &amp; <i>wichtig</i><script>bad()</script>", 40)
        self.assertEqual(clean, "Verifiziert & wichtig")
        self.assertLessEqual(len(clean), 40)

    def test_invalid_feed_is_rejected(self):
        with self.assertRaises(ValueError):
            news.parse_feed(news.SOURCE_BY_ID["heise_it"], b"<html><body>not RSS</body></html>", now=NOW)

    def test_cache_prevents_repeat_downloads(self):
        article = news.parse_feed(news.SOURCE_BY_ID["heise_it"], ATOM, now=NOW)
        def stub(source, now):
            return source.id, article if source.id == "heise_it" else [], "ok"
        with patch.object(news, "_cache", {}), patch.object(news, "_cache_deadline", 0.0), \
             patch.object(news, "_last_force", 0.0), patch.object(news, "_fetch_source", side_effect=stub) as fetch:
            one = news.catalog()
            two = news.catalog()
            self.assertEqual(len(one["items"]), 1)
            self.assertEqual(two, one)
            self.assertEqual(fetch.call_count, len(news.SOURCES))


class PersonalNewsStateTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.user = User(username="max", password_hash="x", is_active=True)
        self.other = User(username="another", password_hash="x", is_active=True)
        self.db.add_all([self.user, self.other])
        self.db.commit()
        self.article = news.parse_feed(
            news.SOURCE_BY_ID["heise_it"], ATOM, now=NOW,
        )[0]
        self.catalog = {
            "items": [self.article],
            "statuses": {source.id: "ok" for source in news.SOURCES},
            "updated_at": NOW.isoformat(),
            "stale": False,
        }
        self.mock = patch("app.routes.live_news.catalog", return_value=self.catalog)
        self.mock.start()

    def tearDown(self):
        self.mock.stop()
        self.db.close()
        self.engine.dispose()

    def test_defaults_match_real_source_ids(self):
        config = get_settings(self.db, self.user)
        self.assertIn("heise_it", config["sources"])
        self.assertIn("it", config["topics"])

    def test_topic_filter_and_empty_source_selection(self):
        result = _stories(self.db, self.user, topic="for_you")
        self.assertEqual(len(result["items"]), 1)
        change_settings(NewsSettingsUpdate(sources=[]), self.db, self.user)
        self.assertEqual(_stories(self.db, self.user, topic="all")["items"], [])

    def test_overlapping_source_can_show_stories_when_first_source_is_disabled(self):
        self.article["source_ids"] = ["heise_it", "heise_security"]
        change_settings(NewsSettingsUpdate(sources=["heise_security"]), self.db, self.user)
        result = _stories(self.db, self.user, topic="it", source="heise_security")
        self.assertEqual(len(result["items"]), 1)

    def test_user_can_save_article_then_retrieve_after_feed_disappears(self):
        article_id = self.article["id"]
        result = update_story_state(article_id, StoryStateUpdate(saved=True), self.db, self.user)
        self.assertTrue(result["saved"])
        self.catalog["items"] = []
        saved = saved_stories(self.db, self.user)
        self.assertEqual(len(saved["items"]), 1)
        self.assertEqual(saved["items"][0]["url"], self.article["url"])

    def test_saved_stories_are_isolated_per_user(self):
        article_id = self.article["id"]
        update_story_state(article_id, StoryStateUpdate(saved=True), self.db, self.user)
        self.assertEqual(saved_stories(self.db, self.other)["items"], [])

    def test_read_flag_can_be_set_and_reset(self):
        article_id = self.article["id"]
        self.assertTrue(update_story_state(
            article_id, StoryStateUpdate(read=True), self.db, self.user,
        )["read"])
        self.assertEqual(_stories(self.db, self.user, unread_only=True)["items"], [])
        self.assertFalse(update_story_state(
            article_id, StoryStateUpdate(read=False), self.db, self.user,
        )["read"])
        self.assertEqual(len(_stories(self.db, self.user, unread_only=True)["items"]), 1)

    def test_noop_state_does_not_insert_transient_entity(self):
        self.assertEqual(update_story_state(
            self.article["id"], StoryStateUpdate(saved=False), self.db, self.user,
        )["saved"], False)
        self.assertIsNone(self.db.get(EditorialNewsState, (self.user.id, self.article["id"])))

    def test_unsaving_existing_article_removes_state(self):
        article_id = self.article["id"]
        update_story_state(article_id, StoryStateUpdate(saved=True), self.db, self.user)
        update_story_state(article_id, StoryStateUpdate(saved=False), self.db, self.user)
        self.assertEqual(saved_stories(self.db, self.user)["items"], [])
        self.assertIsNone(self.db.get(EditorialNewsState, (self.user.id, article_id)))

    def test_settings_isolated_per_user(self):
        change_settings(
            NewsSettingsUpdate(topics=["ki"], sources=["heise_it"]), self.db, self.user,
        )
        self.assertEqual(get_settings(self.db, self.user)["topics"], ["ki"])
        self.assertIn("deutschland", get_settings(self.db, self.other)["topics"])

    def test_unknown_saved_article_cannot_be_injected(self):
        from fastapi import HTTPException
        with self.assertRaises(HTTPException) as ctx:
            update_story_state("1" * 64, StoryStateUpdate(saved=True), self.db, self.user)
        self.assertEqual(ctx.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
