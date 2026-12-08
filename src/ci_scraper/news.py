"""Shared by every news connector: relevance rules, age limit and full article text."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, NamedTuple
from urllib.parse import urlsplit

import requests

from ci_scraper.content import article_date, article_text
from ci_scraper.errors import RobotsDisallowed

log = logging.getLogger(__name__)

ARTICLE_TIMEOUT = 12
MAX_ARTICLE_CHARS = 3000

class Article(NamedTuple):
    text: str | None = None
    published_at: str | None = None


# For the life of the process: one article is often found by several keywords, and a site
# that is down or refuses us should be asked once, not once per article.
_articles: dict[str, Article] = {}
_bad_hosts: set[str] = set()


def word_pattern(phrase: str) -> re.Pattern:
    """Whole-word, case-insensitive: "TV" must not match inside "Society"."""
    body = r"\s+".join(re.escape(w) for w in phrase.split())
    # Scripts written without spaces (e.g. Japanese) have no word boundaries to check.
    return re.compile(rf"(?<!\w){body}(?!\w)" if phrase.isascii() else body, re.I)


class NewsFilter:
    """params: keywords (any must appear), exclude_keywords (none may), max_age_days."""

    def __init__(self, params: dict[str, Any]):
        self.require = [word_pattern(k) for k in params.get("keywords") or []]
        self.exclude = [word_pattern(k) for k in params.get("exclude_keywords") or []]
        days = params.get("max_age_days")
        self.oldest = datetime.now(timezone.utc) - timedelta(days=int(days)) if days else None

    def fresh(self, published_at: str | None) -> bool:
        return not (self.oldest and published_at and datetime.fromisoformat(published_at) < self.oldest)

    def accepts(self, text: str, published_at: str | None) -> bool:
        if not self.fresh(published_at):
            return False
        if self.require and not any(p.search(text) for p in self.require):
            return False
        return not any(p.search(text) for p in self.exclude)


def earliest(*dates: str | None) -> str | None:
    """Search engines sometimes date an old article by when they re-indexed it."""
    return min((d for d in dates if d), key=datetime.fromisoformat, default=None)


def fetch_article(http, url: str | None) -> Article:
    """The article's text and date. Never raises: a news item without its text is still useful."""
    if not url or not url.startswith(("http://", "https://")):
        return Article()
    host = urlsplit(url).netloc
    if url in _articles:
        return _articles[url]
    if host in _bad_hosts:
        return Article()
    article = Article()
    try:
        resp = http.get(url, timeout=ARTICLE_TIMEOUT, retry=False)
        if "html" in resp.headers.get("Content-Type", "html"):
            text = article_text(resp.content)
            article = Article(text[:MAX_ARTICLE_CHARS] if text else None, article_date(resp.content))
    except RobotsDisallowed:
        pass
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code in (401, 403, 429):
            _bad_hosts.add(host)
    except requests.RequestException as e:
        log.info("Skipping article text from %s: %s", host, type(e).__name__)
        _bad_hosts.add(host)
    _articles[url] = article
    return article
