from __future__ import annotations

import html
import os
import re
from dataclasses import dataclass
from html.parser import HTMLParser

import httpx


class ResearchServiceError(RuntimeError):
    pass


@dataclass(frozen=True)
class WebResult:
    title: str
    url: str
    snippet: str
    published_at: str | None = None


def _clean_text(value: object) -> str:
    text = html.unescape(
        str(value or "")
    )
    text = re.sub(
        r"<[^>]+>",
        " ",
        text,
    )
    return " ".join(
        text.split()
    )



class _ArticleTextParser(HTMLParser):
    _SKIP_TAGS = {
        "script", "style", "noscript", "svg", "canvas", "nav", "header",
        "footer", "aside", "form", "button", "dialog",
    }
    _TEXT_TAGS = {"h1", "h2", "h3", "p", "li", "blockquote"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._capture_depth = 0
        self._buffer: list[str] = []
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        if tag in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth == 0 and tag in self._TEXT_TAGS:
            self._capture_depth += 1
            if self._capture_depth == 1:
                self._buffer = []

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self._SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1
            return
        if self._skip_depth == 0 and tag in self._TEXT_TAGS and self._capture_depth:
            self._capture_depth -= 1
            if self._capture_depth == 0:
                text = " ".join("".join(self._buffer).split())
                if len(text) >= 35:
                    self.parts.append(text)
                self._buffer = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and self._capture_depth:
            self._buffer.append(data)


_BOILERPLATE_PATTERNS = (
    "cookie", "datenschutz", "newsletter", "abo", "anmelden", "registrieren",
    "zustimmen", "privacy", "werbung", "mehr zum thema", "auch interessant",
)


def fetch_article_text(url: str, *, max_chars: int = 12000) -> str:
    """Best-effort extraction of readable article text without copying page chrome."""
    try:
        with httpx.Client(
            timeout=12.0,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "Chrome/124 Safari/537.36 IdeasAI/0.6.2"
                ),
                "Accept-Language": "de-DE,de;q=0.9,en;q=0.7",
            },
        ) as client:
            response = client.get(url)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "").lower()
            if "html" not in content_type:
                return ""
            html_text = response.text[:2_500_000]
    except httpx.HTTPError:
        return ""

    parser = _ArticleTextParser()
    try:
        parser.feed(html_text)
    except Exception:
        return ""

    cleaned: list[str] = []
    seen: set[str] = set()
    total = 0
    for part in parser.parts:
        normalized = " ".join(part.split())
        lowered = normalized.lower()
        if any(pattern in lowered for pattern in _BOILERPLATE_PATTERNS) and len(normalized) < 220:
            continue
        key = normalized[:180].lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(normalized)
        total += len(normalized) + 2
        if total >= max_chars:
            break

    return "\n\n".join(cleaned)[:max_chars]

def search_web(
    query: str,
    *,
    limit: int = 8,
    time_range: str | None = None,
) -> list[WebResult]:
    base_url = os.getenv(
        "SEARXNG_URL",
        "http://searxng:8080",
    ).rstrip("/")

    try:
        with httpx.Client(
            timeout=20.0,
            follow_redirects=True,
        ) as client:
            params: dict[str, object] = {
                "q": query,
                "format": "json",
                "language": "de",
                "safesearch": 1,
            }
            if time_range:
                params["time_range"] = time_range

            response = client.get(
                f"{base_url}/search",
                params=params,
            )
            response.raise_for_status()
            data = response.json()
    except (
        httpx.HTTPError,
        ValueError,
    ) as exc:
        raise ResearchServiceError(
            "Web search is unavailable"
        ) from exc

    results: list[WebResult] = []
    seen_urls: set[str] = set()

    for item in data.get("results", []):
        url = str(
            item.get("url") or ""
        ).strip()

        if (
            not url
            or url in seen_urls
            or not url.startswith((
                "http://",
                "https://",
            ))
        ):
            continue

        title = _clean_text(
            item.get("title")
        )
        snippet = _clean_text(
            item.get("content")
        )

        if not title:
            title = url

        seen_urls.add(url)
        published_at = _clean_text(
            item.get("publishedDate")
            or item.get("published_date")
            or item.get("date")
        )

        results.append(
            WebResult(
                title=title[:500],
                url=url,
                snippet=snippet[:2000],
                published_at=(published_at[:100] or None),
            )
        )

        if len(results) >= limit:
            break

    return results


def research_queries(
    base_query: str,
    *,
    deep: bool,
) -> list[str]:
    query = " ".join(
        base_query.split()
    )

    if not deep:
        return [query]

    return [
        query,
        f"{query} Alternativen Konkurrenz Erfahrungen",
        f"{query} technische Umsetzung Open Source",
    ]


def collect_research_results(
    base_query: str,
    *,
    deep: bool,
    time_range: str | None = None,
) -> list[WebResult]:
    collected: list[WebResult] = []
    seen_urls: set[str] = set()

    per_query = 7 if deep else 8
    total_limit = 16 if deep else 8

    errors = 0

    for query in research_queries(
        base_query,
        deep=deep,
    ):
        try:
            results = search_web(
                query,
                limit=per_query,
                time_range=time_range,
            )
        except ResearchServiceError:
            errors += 1
            continue

        for result in results:
            if result.url in seen_urls:
                continue

            seen_urls.add(result.url)
            collected.append(result)

            if len(collected) >= total_limit:
                return collected

    if not collected and errors:
        raise ResearchServiceError(
            "Web search is unavailable"
        )

    return collected
