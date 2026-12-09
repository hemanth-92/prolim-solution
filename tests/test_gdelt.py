"""Offline tests for the GDELT news connector (no network)."""

from datetime import datetime, timedelta, timezone

import pytest

from ci_scraper import news
from ci_scraper.errors import ScraperError

from test_pipeline import Resp, cfg, make


class GdeltHttp:
    rate_limit_seconds = 2.0
    timeout = 30.0

    def __init__(self, payload=None, text=None):
        self.payload, self.text = payload, text
        self.requests = []

    def get(self, url, params=None, **_):
        self.requests.append((url, params))
        if self.text is not None:
            r = Resp(self.text.encode())
            r.json = lambda: (_ for _ in ()).throw(ValueError("not JSON"))
            return r
        return Resp(payload=self.payload)


def _seen(days_ago):
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime("%Y%m%dT%H%M%SZ")


def _gdelt(**params):
    c = cfg(sources=[{"id": "g", "type": "gdelt_news", "competitor": "rival",
                      "params": {"query": "Rival Plus", **params}}])
    return c


ARTICLES = {"articles": [
    {"url": "https://a.example/1", "title": "Rival Plus cuts prices", "seendate": _seen(1),
     "domain": "a.example", "language": "English", "sourcecountry": "India"},
    {"url": "https://b.example/2", "title": "Weather report", "seendate": _seen(1)},
    {"url": "https://c.example/3", "title": "Rival Plus old story", "seendate": _seen(400)},
    {"url": "https://a.example/1", "title": "Rival Plus cuts prices", "seendate": _seen(1)},   # repeat
]}


def test_query_quotes_phrases_and_adds_source_filters():
    http = GdeltHttp({"articles": []})
    list(make(_gdelt(source_country="india", source_lang="english"), "g", http).fetch())
    (url, params), = http.requests
    assert params["query"] == '"Rival Plus" sourcecountry:india sourcelang:english'
    assert params["mode"] == "artlist" and params["format"] == "json"

    http = GdeltHttp({"articles": []})
    list(make(_gdelt(match="words"), "g", http).fetch())
    assert http.requests[0][1]["query"] == "Rival Plus"      # a topic: words in any order


def test_keeps_matching_fresh_articles_once_and_remembers_them():
    http = GdeltHttp(ARTICLES)
    conn = make(_gdelt(keywords=["Rival Plus"], max_age_days=90), "g", http)
    records = list(conn.fetch())
    assert [r.record_key for r in records] == ["https://a.example/1"]
    assert records[0].payload["publisher"] == "a.example"
    assert records[0].payload["article_text"] is None        # full_text not asked for
    assert conn.fetched == 4
    assert conn.new_state["seen"] == ["https://a.example/1"]

    again = make(_gdelt(keywords=["Rival Plus"], max_age_days=90), "g", GdeltHttp(ARTICLES), conn.new_state)
    assert list(again.fetch()) == []                          # seen last run


def test_full_text_reads_the_kept_articles(monkeypatch):
    from ci_scraper.connectors import gdelt

    asked = []
    monkeypatch.setattr(gdelt, "fetch_articles",
                        lambda http, urls: asked.extend(urls) or {u: news.Article("Body text") for u in urls})
    records = list(make(_gdelt(keywords=["Rival Plus"], max_age_days=90, full_text=True), "g",
                        GdeltHttp(ARTICLES)).fetch())
    assert asked == ["https://a.example/1"]                   # filtered-out items are not read
    assert records[0].payload["article_text"] == "Body text"


def test_rejected_query_is_reported():
    with pytest.raises(ScraperError, match="GDELT rejected the query"):
        list(make(_gdelt(), "g", GdeltHttp(text="Your search contained a phrase that is too short")).fetch())


def test_waits_at_least_the_interval_gdelt_asks_for():
    http = GdeltHttp({"articles": []})
    list(make(_gdelt(), "g", http).fetch())
    assert http.rate_limit_seconds >= 5
