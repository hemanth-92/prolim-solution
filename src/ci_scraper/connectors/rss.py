"""RSS / Atom feeds, plus keyword news search through the Bing News RSS feed."""

from __future__ import annotations

import calendar
from datetime import datetime, timezone
from typing import Any, Iterator
from urllib.parse import parse_qs, quote_plus, urlsplit

from bs4 import BeautifulSoup

from ci_scraper.connectors.base import Connector
from ci_scraper.models import Record
from ci_scraper.news import Article, NewsFilter, earliest, fetch_articles, word_pattern
from ci_scraper.registry import register

MAX_SEEN = 1000
PAST_MONTH = "&qft=interval%3d%229%22"   # Bing News filter


def _plain(html: str | None) -> str:
    if not html:
        return ""
    return " ".join(BeautifulSoup(html, "html.parser").get_text(" ").split())


def _iso(struct: Any) -> str | None:
    if not struct:
        return None
    return datetime.fromtimestamp(calendar.timegm(struct), timezone.utc).isoformat()


@register("rss_feed")
class RssFeed(Connector):
    default_record_type = "news"
    required_params = ("url",)
    description = ("Any RSS/Atom feed. params: url, keywords, exclude_keywords (whole-word), max_items, "
                   "max_age_days, full_text (also fetch each article)")

    def feed_url(self) -> str:
        return self.params["url"]

    def entry_link(self, entry: Any) -> str | None:
        return entry.get("link")

    def entry_key(self, entry: Any) -> str | None:
        return entry.get("id") or entry.get("link") or entry.get("title")

    def read_feed(self, url: str) -> Any:
        import feedparser

        return feedparser.parse(self.http.get(url).content)

    def load(self) -> Any:
        return self.read_feed(self.feed_url())

    def fetch(self) -> Iterator[Record]:
        feed = self.load()
        self.fetched = len(feed.entries)
        seen: list[str] = list(self.state.get("seen", []))
        seen_set = set(seen)
        wanted = NewsFilter(self.params)
        max_items = int(self.params.get("max_items", 100))
        feed_title = feed.feed.get("title") if feed.get("feed") else None

        new_keys: list[str] = []
        picked = []
        for entry in feed.entries[:max_items]:
            key = self.entry_key(entry)
            if not key or key in seen_set:
                continue
            title = _plain(entry.get("title"))
            summary = _plain(entry.get("summary"))
            published_at = _iso(entry.get("published_parsed") or entry.get("updated_parsed"))
            if not wanted.accepts(f"{title} {summary}", published_at):
                continue
            new_keys.append(key)
            seen_set.add(key)
            picked.append((key, entry, title, summary, published_at, self.entry_link(entry)))

        articles = fetch_articles(self.http, [p[5] for p in picked]) if self.params.get("full_text") else {}
        for key, entry, title, summary, published_at, link in picked:
            source = entry.get("source") or {}
            article = articles.get(link, Article())
            published_at = earliest(published_at, article.published_at)
            if not wanted.fresh(published_at):
                continue
            yield self.record(
                key,
                {
                    "keyword": self.params.get("query"),
                    "title": title,
                    "summary": summary,
                    "link": link,
                    "published_at": published_at,
                    "publisher": entry.get("news_source")
                    or (source.get("title") if hasattr(source, "get") else None),
                    "feed_title": feed_title,
                    "article_text": article.text,
                    "original_url": article.url,
                },
                url=link,
            )
        self.new_state = {"seen": (new_keys + seen)[:MAX_SEEN]}


@register("bing_news")
class BingNews(RssFeed):
    required_params = ("query",)
    description = ("News by keyword (Bing News RSS). params: query, market (e.g. en-IN), keywords, "
                   "exclude_keywords, max_items, max_age_days, full_text, match (phrase | words)")

    def feed_url(self) -> str:
        keyword = str(self.params["query"]).strip()
        c = self.client.client
        market = self.params.get("market") or f"{c.language.lower()}-{c.country.upper()}"
        q = quote_plus(keyword if self.params.get("match") == "words" else f'"{keyword}"')
        return f"https://www.bing.com/news/search?q={q}&format=rss&setmkt={market}"

    def load(self) -> Any:
        """The default search is relevant but mostly old; the past-month search is fresh but padded
        with unrelated stories. Use both, keeping past-month results only if they name the keyword."""
        feed = super().load()
        query = str(self.params["query"])
        # A brand name must appear as written; a topic ("cloud pricing") may be in any word order.
        named = [word_pattern(p) for p in (query.split() if self.params.get("match") == "words" else [query])]
        recent = self.read_feed(self.feed_url() + PAST_MONTH)
        feed.entries += [e for e in recent.entries
                         if all(p.search(f"{_plain(e.get('title'))} {_plain(e.get('summary'))}") for p in named)]
        return feed

    def entry_link(self, entry: Any) -> str | None:
        # Bing wraps the article address in a redirect link; unwrap it.
        link = entry.get("link")
        if link and "bing.com/news/apiclick" in link:
            target = parse_qs(urlsplit(link).query).get("url")
            if target:
                return target[0]
        return link

    def entry_key(self, entry: Any) -> str | None:
        return self.entry_link(entry) or entry.get("title")
