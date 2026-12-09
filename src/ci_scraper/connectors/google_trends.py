"""Google Trends: search interest per competitor on one common scale (share of search).

Uses the unofficial pytrends package (optional extra "trends"). Google Trends returns 0-100
values relative to the terms *in the same request*, and compares at most 5 terms per request.
To put more than 5 competitors on one scale, every batch repeats an anchor term (the first
competitor's term) and later batches are rescaled so the anchor matches batch 1.

robots.txt on trends.google.com allows the /trends/api/ endpoints pytrends calls; only the
interactive /explore? pages are disallowed.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Iterator

from ci_scraper.connectors.base import Connector
from ci_scraper.errors import ConfigError, MissingDependency, ScraperError
from ci_scraper.models import Record
from ci_scraper.registry import register

if TYPE_CHECKING:
    import pandas as pd

HOST = "trends.google.com"
MAX_TERMS = 5


def _pytrends():
    try:
        from pytrends.request import TrendReq
    except ImportError:
        raise MissingDependency("pytrends", "trends") from None
    return TrendReq


def plan_batches(terms: list[str]) -> list[list[str]]:
    """Split terms into request batches of <= 5; every batch after the first starts with the anchor."""
    if len(terms) <= MAX_TERMS:
        return [list(terms)]
    anchor, rest = terms[0], terms[1:]
    first = [anchor] + rest[: MAX_TERMS - 1]
    batches = [first]
    remaining = rest[MAX_TERMS - 1:]
    for i in range(0, len(remaining), MAX_TERMS - 1):
        batches.append([anchor] + remaining[i: i + MAX_TERMS - 1])
    return batches


def combine_batches(frames: list[pd.DataFrame], anchor: str) -> pd.DataFrame:
    """Put every batch on batch 1's scale using the anchor term's mean as the bridge.

    Each frame: index = date, columns = terms (+ optional 'isPartial'). Returns one frame with
    all terms; values can exceed 100 after rescaling (only ratios matter for share of search).
    """
    import pandas as pd   # comes with pytrends; importing it here keeps the core install pandas-free

    base = frames[0].copy()
    anchor_base = base[anchor].mean()
    for f in frames[1:]:
        anchor_here = f[anchor].mean()
        if not anchor_here or pd.isna(anchor_here) or not anchor_base:
            raise ScraperError(f"Google Trends: anchor term '{anchor}' has no interest; cannot rescale batches")
        scale = anchor_base / anchor_here
        extra = f.drop(columns=[c for c in (anchor, "isPartial") if c in f.columns]) * scale
        base = base.join(extra, how="outer")
    return base


@register("google_trends")
class GoogleTrends(Connector):
    default_record_type = "trend"
    required_params = ("terms",)
    description = ("Search interest per competitor, one common scale. "
                   "params: terms {competitor_id: term}, geo, timeframe, language")

    def _interest(self, terms: list[str]) -> pd.DataFrame:
        TrendReq = _pytrends()
        geo = str(self.params.get("geo", self.client.client.country)).upper()
        lang = str(self.params.get("language", self.client.client.language))
        self.http.throttle(HOST)
        # No retries argument: pytrends' own retry uses an urllib3 argument removed in urllib3 2.x.
        client = TrendReq(hl=f"{lang}-{geo}", tz=0, timeout=(10, 30))
        client.build_payload(terms, timeframe=self.params.get("timeframe", "today 3-m"), geo=geo)
        df = client.interest_over_time()
        if df.empty:
            raise ScraperError(f"Google Trends returned no data for {terms}")
        return df

    def fetch(self) -> Iterator[Record]:
        _pytrends()            # a clear "install the trends extra" error before pandas is needed
        import pandas as pd

        mapping = self.params["terms"]
        if not isinstance(mapping, dict) or not mapping:
            raise ConfigError(f"source '{self.source.id}': params.terms must be {{competitor_id: term}}")
        ids, terms = list(mapping.keys()), [str(t) for t in mapping.values()]
        if len(set(terms)) != len(terms):
            raise ConfigError(f"source '{self.source.id}': duplicate search terms {terms}")

        batches = plan_batches(terms)
        frames = [self._interest(b) for b in batches]
        partial = frames[0]["isPartial"] if "isPartial" in frames[0] else None
        combined = combine_batches(frames, anchor=terms[0])

        geo = str(self.params.get("geo", self.client.client.country)).upper()
        timeframe = self.params.get("timeframe", "today 3-m")
        for day, row in combined.iterrows():
            date = pd.Timestamp(day).date().isoformat()
            for cid, term in zip(ids, terms, strict=True):
                value = row.get(term)
                if value is None or pd.isna(value):
                    continue
                yield self.record(
                    f"{cid}:{date}",
                    {
                        "term": term,
                        "date": date,
                        "interest": round(float(value), 3),
                        "is_partial": bool(partial.get(day, False)) if partial is not None else False,
                        "geo": geo,
                        "timeframe": timeframe,
                        "comparison_terms": terms,
                        "anchor": terms[0],
                    },
                    url=f"https://{HOST}/trends/explore?geo={geo}",
                    competitor=cid,
                )
