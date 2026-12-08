"""Apple App Store: listing stats (iTunes Lookup API) and reviews (customer-reviews feed).

Apple's robots.txt disallows the reviews feed ("/*/rss/*"), so with respect_robots on (the
default) the reviews source is skipped. The lookup address is allowed.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Iterator

from ci_scraper.connectors.base import Connector
from ci_scraper.connectors.google_play import review_filter
from ci_scraper.errors import ScraperError
from ci_scraper.models import Record
from ci_scraper.registry import register

MAX_SEEN = 5000   # > MAX_PAGES x 50, so one full run never pushes its own keys out
MAX_PAGES = 10    # Apple's customer-reviews feed serves no more than 10 pages


def _label(node: Any) -> Any:
    return node.get("label") if isinstance(node, dict) else None


def _parse_time(value: Any) -> datetime | None:
    """Feed timestamps look like 2026-11-01T00:00:00-07:00."""
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@register("app_store_reviews")
class AppStoreReviews(Connector):
    default_record_type = "review"
    required_params = ("app_id",)
    description = ("Most recent App Store reviews. params: app_id (numeric), country, pages (1-10), "
                   "days (look-back window: pages up to 10 until older reviews are reached), keywords (keep only "
                   "reviews naming one)")

    def fetch(self) -> Iterator[Record]:
        app_id = str(self.params["app_id"])
        country = str(self.params.get("country", self.client.client.country)).lower()
        days = self.params.get("days")
        cutoff = datetime.now(timezone.utc) - timedelta(days=int(days)) if days else None
        # Apple's feed serves at most 10 pages x 50 reviews; with a window, use all of them.
        pages = max(1, min(int(self.params.get("pages", 10 if cutoff else 2)), MAX_PAGES))
        seen: list[str] = list(self.state.get("seen", []))
        seen_set = set(seen)
        new_keys: list[str] = []
        oldest: datetime | None = None
        wanted = review_filter(self.params)
        self.fetched = 0

        for page in range(1, pages + 1):
            if cutoff and oldest is not None and oldest < cutoff:
                break  # the previous page already reached past the window
            url = (
                f"https://itunes.apple.com/{country}/rss/customerreviews/"
                f"page={page}/id={app_id}/sortby=mostrecent/json"
            )
            entries = self.http.get(url).json().get("feed", {}).get("entry", [])
            if isinstance(entries, dict):
                entries = [entries]
            reviews = [e for e in entries if "im:rating" in e]
            if not reviews:
                break
            self.fetched += len(reviews)
            for e in reviews:
                at = _parse_time(_label(e.get("updated")))
                if at is not None:
                    oldest = at if oldest is None else min(oldest, at)
                if cutoff and at is not None and at < cutoff:
                    continue
                key = _label(e.get("id"))
                if not key or key in seen_set:
                    continue
                seen_set.add(key)
                new_keys.append(key)
                if wanted and not wanted(_label(e.get("title")), _label(e.get("content"))):
                    continue
                rating = _label(e.get("im:rating"))
                # Reviewer names are deliberately not stored.
                yield self.record(
                    key,
                    {
                        "store": "app_store",
                        "app_id": app_id,
                        "rating": int(rating) if rating and str(rating).isdigit() else None,
                        "title": _label(e.get("title")),
                        "text": _label(e.get("content")),
                        "thumbs_up": None,
                        "app_version": _label(e.get("im:version")),
                        "reviewed_at": _label(e.get("updated")),
                        "reply_text": None,
                        "replied_at": None,
                    },
                    url=f"https://apps.apple.com/{country}/app/id{app_id}",
                )
        self.new_state = {"seen": (new_keys + seen)[:MAX_SEEN]}


@register("app_store_app")
class AppStoreApp(Connector):
    default_record_type = "app_stats"
    required_params = ("app_id",)
    description = "Daily snapshot of an App Store listing (rating, version). params: app_id (numeric), country"

    def fetch(self) -> Iterator[Record]:
        app_id = str(self.params["app_id"])
        country = str(self.params.get("country", self.client.client.country)).lower()
        results = self.http.get(f"https://itunes.apple.com/lookup?id={app_id}&country={country}").json()["results"]
        if not results:
            raise ScraperError(f"App {app_id} is not on the App Store in country '{country}'")
        a = results[0]
        released = _parse_time(a.get("currentVersionReleaseDate"))
        day = datetime.now(timezone.utc).date().isoformat()
        yield self.record(
            f"{app_id}:{day}",
            {
                "store": "app_store",
                "app_id": app_id,
                "snapshot_date": day,
                "title": a.get("trackName"),
                "developer": a.get("sellerName"),
                "rating": a.get("averageUserRating"),
                "ratings_count": a.get("userRatingCount"),
                "version": a.get("version"),
                "last_updated": released.strftime("%b %d, %Y") if released else None,   # as Google Play
                "price": a.get("price"),
                "free": a.get("price") == 0,
                "genre": a.get("primaryGenreName"),
            },
            url=f"https://apps.apple.com/{country}/app/id{app_id}",
        )
