"""Real editorial news via fixed, official RSS/Atom feeds; no LLM or legacy NewsRun.

No user-provided fetch URLs, redirects, images, article scraping or full-text copies.
Each request serves a throttled in-memory cache to respect publishers and avoid
loading the user's dashboard on every refresh.
"""
from __future__ import annotations

import calendar
import hashlib
import html
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from threading import Lock
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import feedparser
import httpx

log = logging.getLogger(__name__)

TOPICS: dict[str, str] = {
    "deutschland": "Deutschland",
    "welt": "Welt",
    "wirtschaft": "Wirtschaft",
    "it": "IT & Technik",
    "sicherheit": "IT-Sicherheit",
    "ki": "Künstliche Intelligenz",
}

@dataclass(frozen=True)
class FeedSource:
    id: str
    name: str
    publisher: str
    topic: str
    url: str
    domains: tuple[str, ...]


# Only literal, editorially managed public feed URLs are fetched.
SOURCES: tuple[FeedSource, ...] = (
    FeedSource("tagesschau_inland", "Inland", "tagesschau", "deutschland",
               "https://www.tagesschau.de/inland/index~rss2.xml",
               ("www.tagesschau.de", "tagesschau.de")),
    FeedSource("tagesschau_welt", "Ausland", "tagesschau", "welt",
               "https://www.tagesschau.de/ausland/index~rss2.xml",
               ("www.tagesschau.de", "tagesschau.de")),
    FeedSource("tagesschau_wirtschaft", "Wirtschaft", "tagesschau", "wirtschaft",
               "https://www.tagesschau.de/wirtschaft/index~rss2.xml",
               ("www.tagesschau.de", "tagesschau.de")),
    FeedSource("deutschlandfunk", "Nachrichten", "Deutschlandfunk", "deutschland",
               "https://www.deutschlandfunk.de/nachrichten-100.rss",
               ("www.deutschlandfunk.de", "deutschlandfunk.de")),
    FeedSource("heise_it", "IT", "heise online", "it",
               "https://www.heise.de/rss/heise-Rubrik-IT-atom.xml",
               ("www.heise.de", "heise.de")),
    FeedSource("heise_security", "Security", "heise security", "sicherheit",
               "https://www.heise.de/security/rss/news-atom.xml",
               ("www.heise.de", "heise.de")),
)
SOURCE_BY_ID = {source.id: source for source in SOURCES}
DEFAULT_SOURCES = [source.id for source in SOURCES]
DEFAULT_TOPICS = ["it", "sicherheit", "ki", "deutschland"]
MAX_AGE = timedelta(days=5)
CACHE_SECONDS = 10 * 60
ERROR_RETRY_SECONDS = 120
FORCE_COOLDOWN_SECONDS = 60
MAX_PAYLOAD = 800_000

_ai_terms = re.compile(
    r"\b(?:künstliche intelligenz|artificial intelligence|openai|anthropic|"
    r"chatgpt|gemini|deepmind|copilot|large language model|"
    r"llms?|mistral|gpt(?:-[0-9])?|ki[ -](?:modell|assistent|system|anwendung|chip)|"
    r"ai[ -](?:modell|agent|system|assistant))\b",
    re.IGNORECASE,
)
_security_terms = re.compile(
    r"\b(?:sicherheitslück\w*|security|ransomware|cve-\d+|"
    r"patch(?:es|day)?|zero.day|datenschutz|angriff\w*|"
    r"cyber\w*|malware|phishing|schwachstell\w*|"
    r"exploit\w*|firewall\w*|hacker\w*|vpn)\b",
    re.IGNORECASE,
)

_cache_lock = Lock()
_cache: dict[str, Any] = {}
_cache_deadline = 0.0
_last_force = 0.0


class _TextOnly(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.depth = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in {"script", "style"}:
            self.depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self.depth:
            self.depth -= 1

    def handle_data(self, data: str) -> None:
        if not self.depth:
            self.parts.append(data)


def clean_text(value: Any, limit: int) -> str:
    if not isinstance(value, str):
        return ""
    parser = _TextOnly()
    parser.feed(value[:3000])
    raw = html.unescape(" ".join(parser.parts))
    return " ".join(raw.split())[:limit].strip()


def canonical_link(link: Any, source: FeedSource) -> str | None:
    if not isinstance(link, str) or len(link) > 2048:
        return None
    try:
        parsed = urlsplit(link.strip())
        if (parsed.scheme != "https" or parsed.hostname not in source.domains
            or parsed.username or parsed.password or parsed.port not in {None, 443}):
            return None
        # Publisher article paths suffice for our fixed feeds. Strip tracking
        # queries and fragments so the same article is not counted twice.
        if not parsed.path.startswith("/") or parsed.path == "/":
            return None
        return urlunsplit(("https", parsed.hostname, parsed.path, "", ""))
    except ValueError:
        return None


def _published(entry: Any) -> datetime | None:
    record = entry.get("published_parsed") or entry.get("updated_parsed")
    if not record:
        return None
    try:
        return datetime.fromtimestamp(calendar.timegm(record), tz=timezone.utc)
    except (OverflowError, TypeError, ValueError):
        return None


def _topics_for(source: FeedSource, title: str, summary: str) -> list[str]:
    topics = [source.topic]
    # Classification is transparent keyword matching, NOT AI-generated facts.
    combined = title + " " + summary[:220]
    if _ai_terms.search(combined) and "ki" not in topics:
        topics.append("ki")
    if _security_terms.search(combined) and "sicherheit" not in topics:
        topics.append("sicherheit")
    return topics


def parse_feed(source: FeedSource, raw: bytes, *, now: datetime | None = None) -> list[dict[str, Any]]:
    now = now or datetime.now(timezone.utc)
    if len(raw) > MAX_PAYLOAD:
        raise ValueError("feed too large")
    parsed = feedparser.parse(raw)
    if not parsed.version or (parsed.bozo and not parsed.entries):
        raise ValueError("invalid RSS/Atom document")
    items: list[dict[str, Any]] = []
    for entry in parsed.entries[:65]:
        title = clean_text(entry.get("title", ""), 260)
        if len(title) < 9 or re.match(r"^(?:anzeige|werbung|sponsored)\b", title, re.I):
            continue
        url = canonical_link(entry.get("link"), source)
        date = _published(entry)
        if not url or date is None or date > now + timedelta(minutes=30) or now - date > MAX_AGE:
            continue
        description = clean_text(entry.get("summary", entry.get("description", "")), 220)
        # The server never reproduces full articles, copyright-restricted images,
        # author metadata, trackers, or the publisher's HTML.
        items.append({
            "id": hashlib.sha256(url.encode("utf-8")).hexdigest(),
            "title": title,
            "summary": description,
            "url": url,
            "source_id": source.id,
            "source": source.publisher,
            "section": source.name,
            "topics": _topics_for(source, title, description),
            "published_at": date.isoformat(),
        })
    return items


def _download(source: FeedSource) -> bytes:
    # Fixed HTTPS destinations, no redirects, no env-driven proxy, bounded body.
    with httpx.Client(
        timeout=httpx.Timeout(8.0, connect=4.0),
        follow_redirects=False,
        trust_env=False,
        headers={"User-Agent": "Alltagshelfer-News/0.19 (+personal feed reader)",
                 "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"},
    ) as client:
        with client.stream("GET", source.url) as response:
            response.raise_for_status()
            if response.status_code != 200:
                raise ValueError("feed not available")
            size = 0
            chunks: list[bytes] = []
            for chunk in response.iter_bytes():
                size += len(chunk)
                if size > MAX_PAYLOAD:
                    raise ValueError("feed too large")
                chunks.append(chunk)
            return b"".join(chunks)


def _fetch_source(source: FeedSource, now: datetime) -> tuple[str, list[dict], str]:
    try:
        articles = parse_feed(source, _download(source), now=now)
        return source.id, articles, "ok"
    except (ValueError, httpx.HTTPError, UnicodeError) as exc:
        log.warning("RSS feed unavailable for %s (%s)", source.id, type(exc).__name__)
        return source.id, [], "unavailable"


def _combine(groups: list[list[dict]]) -> list[dict[str, Any]]:
    by_url: dict[str, dict] = {}
    for group in groups:
        for item in group:
            previous = by_url.get(item["url"])
            if previous is None:
                by_url[item["url"]] = {**item, "source_ids": [item["source_id"]]}
            else:
                previous["topics"] = list(dict.fromkeys(previous["topics"] + item["topics"]))
                if item["source_id"] not in previous["source_ids"]:
                    previous["source_ids"].append(item["source_id"])
    return sorted(by_url.values(), key=lambda item: item["published_at"], reverse=True)[:240]


def catalog(*, force: bool = False) -> dict[str, Any]:
    global _cache_deadline, _cache, _last_force
    with _cache_lock:
        moment = time.monotonic()
        if _cache and moment < _cache_deadline:
            if not force or moment - _last_force < FORCE_COOLDOWN_SECONDS:
                return _cache
        if force:
            _last_force = moment
        now = datetime.now(timezone.utc)
        groups_by_source: dict[str, list[dict]] = {}
        statuses: dict[str, str] = {}
        with ThreadPoolExecutor(max_workers=len(SOURCES)) as pool:
            jobs = {pool.submit(_fetch_source, source, now): source.id for source in SOURCES}
            for future in as_completed(jobs):
                source_id, articles, state = future.result()
                statuses[source_id] = state
                groups_by_source[source_id] = articles
        # Stable source priority avoids deduplication changing categorization
        # depending on whichever network request finishes first.
        fresh = _combine([groups_by_source.get(source.id, []) for source in SOURCES])
        working_sources = sum(s == "ok" for s in statuses.values())
        # An outage cannot silently replace verified stories with invented or
        # empty stories. Keep last cached headlines, explicitly marked stale.
        if not fresh and _cache.get("items"):
            _cache = {**_cache, "statuses": statuses, "stale": True}
        else:
            _cache = {
                "items": fresh,
                "statuses": statuses,
                "updated_at": now.isoformat(),
                "stale": working_sources == 0,
            }
        _cache_deadline = moment + (CACHE_SECONDS if working_sources else ERROR_RETRY_SECONDS)
        return _cache


def rank_article(article: dict, topics: list[str], now: datetime) -> float:
    matched = sum(1 for topic in article["topics"] if topic in topics)
    age = max(0.0, (now - datetime.fromisoformat(article["published_at"])).total_seconds())
    return round(matched * 3.0 + max(0.0, 1.0 - age / 86400), 4)


def source_info(statuses: dict[str, str] | None = None) -> list[dict[str, str]]:
    return [
        {
            "id": source.id, "name": source.name,
            "publisher": source.publisher, "topic": source.topic,
            "status": (statuses or {}).get(source.id, "unknown"),
        } for source in SOURCES
    ]
