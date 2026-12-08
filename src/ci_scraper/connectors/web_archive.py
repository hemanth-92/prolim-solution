"""Past prices: monthly copies of a page saved by the Internet Archive (web.archive.org).

Live tracking only knows a competitor's prices from the day it started. This fills in the years
before. Copies without a readable price are skipped. An unchanged price list keeps the same
``text_hash``, so the AI step reads each price list once, however many months it was live.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from typing import Iterator

import requests
import wayback
from wayback.exceptions import MementoPlaybackError, WaybackException

from ci_scraper.connectors.base import Connector
from ci_scraper.connectors.web_page import Page
from ci_scraper.content import is_block_page, price_mentions
from ci_scraper.errors import ScraperError
from ci_scraper.models import Record
from ci_scraper.registry import register

ARCHIVE = "https://web.archive.org/web/"


def archive_client(user_agent: str, timeout: float) -> wayback.WaybackClient:
    return wayback.WaybackClient(wayback.WaybackSession(retries=3, timeout=timeout, user_agent=user_agent))


@register("web_archive")
class WebArchive(Connector):
    default_record_type = "page_snapshot"
    required_params = ("url",)
    description = ("A page's past prices, one copy a month from the Internet Archive. "
                   "params: url, years (default 3), selector, max_chars")

    def _monthly_copies(self, client: wayback.WaybackClient, url: str) -> list[wayback.CdxRecord]:
        """The first copy of each month not collected yet, oldest first."""
        last = self.state.get("last")
        since = (datetime.fromisoformat(last) if last
                 else datetime.now(timezone.utc) - timedelta(days=365 * float(self.params.get("years", 3))))
        months: dict[str, wayback.CdxRecord] = {}
        try:
            found = client.search(url, from_date=since, filter_field="statuscode:200")
            for copy in sorted(found, key=lambda c: c.timestamp):
                months.setdefault(f"{copy.timestamp:%Y-%m}", copy)
        except (WaybackException, requests.RequestException) as e:
            raise ScraperError(f"Internet Archive search failed for {url}: {e}") from e
        if last:
            months.pop(last[:7], None)
        return list(months.values())

    def fetch(self) -> Iterator[Record]:
        url = self.params["url"]
        self.http.before_request(url)        # a page we may not read live is not read from the archive
        with archive_client(self.client.defaults.user_agent, self.client.defaults.timeout_seconds) as client:
            self.http.before_request(ARCHIVE)
            copies = self._monthly_copies(client, url)
            if not copies and not self.state:
                self.warnings.append("the Internet Archive has no copies of this page")
            priced = 0
            for copy in copies:
                self.http.before_request(ARCHIVE)
                try:
                    html = client.get_memento(copy, exact=False).content
                except MementoPlaybackError:
                    continue                 # this copy is damaged; the next month's may not be
                except (WaybackException, requests.RequestException) as e:
                    # Keep what was collected; the next run continues from here.
                    self.warnings.append(f"stopped at {copy.timestamp:%Y-%m}, will continue next run: {e}")
                    return
                self.new_state = {"last": copy.timestamp.isoformat()}
                page = Page(html, self.params.get("selector"))
                prices = price_mentions(page.text) + page.prices
                if not prices or is_block_page(page.text):
                    continue
                priced += 1
                yield self.record(
                    f"{url}@{copy.timestamp:%Y-%m}",
                    {
                        "page_url": url,
                        "captured_at": copy.timestamp.isoformat(),
                        "title": page.title,
                        "text": page.text[: int(self.params.get("max_chars", 20000))],
                        "text_length": len(page.text),
                        "text_hash": hashlib.sha256("|".join(prices).encode("utf-8")).hexdigest(),
                    },
                    url=copy.view_url,
                )
            if copies and not priced and not self.state:
                self.warnings.append(f"{len(copies)} archived copies, none with a readable price")
