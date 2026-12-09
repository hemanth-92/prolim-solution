"""Run all (or some) sources of one client. A failing source never stops the others."""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import asdict, dataclass, field
from itertools import islice
from statistics import median
from typing import Any, Callable

from ci_scraper import news
from ci_scraper.config import ClientConfig, SourceConfig
from ci_scraper.errors import ConfigError, RobotsDisallowed
from ci_scraper.http import HttpClient
from ci_scraper.models import utc_now_iso
from ci_scraper.registry import get_connector, load_plugins
from ci_scraper.sinks.base import Sink
from ci_scraper.state import StateStore

log = logging.getLogger(__name__)

HttpFactory = Callable[[ClientConfig, SourceConfig], HttpClient]


@dataclass
class SourceResult:
    source_id: str
    source_type: str
    competitor: str
    status: str          # ok | failed | skipped (robots.txt disallows it)
    records: int = 0
    seconds: float = 0.0
    error: str | None = None
    warning: str | None = None   # collected, but the data looks incomplete


@dataclass
class RunSummary:
    run_id: str
    client_id: str
    started_at: str
    finished_at: str = ""
    frequency: str | None = None
    dry_run: bool = False
    results: list[SourceResult] = field(default_factory=list)

    @property
    def failed(self) -> list[SourceResult]:
        return [r for r in self.results if r.status == "failed"]

    @property
    def total_records(self) -> int:
        return sum(r.records for r in self.results)

    @property
    def warned(self) -> list[SourceResult]:
        return [r for r in self.results if r.warning]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["total_records"] = self.total_records
        d["failed_sources"] = len(self.failed)
        return d


def default_http(cfg: ClientConfig, source: SourceConfig) -> HttpClient:
    d = cfg.defaults
    return HttpClient(
        user_agent=d.user_agent,
        timeout=source.timeout_seconds if source.timeout_seconds is not None else d.timeout_seconds,
        rate_limit_seconds=(
            source.rate_limit_seconds if source.rate_limit_seconds is not None else d.rate_limit_seconds
        ),
        respect_robots=source.respect_robots if source.respect_robots is not None else d.respect_robots,
        retries=d.retries,
    )


def select_sources(
    cfg: ClientConfig, frequency: str | None = None, source_ids: list[str] | None = None
) -> list[SourceConfig]:
    if source_ids:
        unknown = set(source_ids) - {s.id for s in cfg.sources}
        if unknown:
            raise ConfigError(f"Unknown source ids for {cfg.client.id}: {sorted(unknown)}")
    return [
        s
        for s in cfg.sources
        if s.enabled
        and (frequency is None or s.frequency == frequency)
        and (not source_ids or s.id in source_ids)
    ]


def validate_sources(cfg: ClientConfig) -> None:
    """Check every source has a known connector type and its required params."""
    load_plugins(cfg.plugins)
    for s in cfg.sources:
        get_connector(s.type).check_params(s)


HEALTH_KEY = "_health"     # state entry holding each source's recent item counts
HEALTH_RUNS = 10
BLOCKED_HOSTS_KEY = "_blocked_hosts"   # news sites that refused us, so they are skipped for a while


def volume_warning(fetched: int | None, history: list[int]) -> str | None:
    """Flag a source that returned nothing, or far less than it usually does."""
    if fetched is None:
        return None
    if fetched == 0:
        return "source returned nothing"
    usual = median(history) if len(history) >= 3 else 0
    if usual >= 8 and fetched < usual / 4:
        return f"source returned {fetched} items, usually about {usual:g}"
    return None


def _keep_partial(sinks: list[Sink], records: list, client_id: str, source_id: str) -> int:
    """Write what a failed source collected before it broke, e.g. 20,000 reviews before a timeout.

    Its watermark is not saved, so the next run fetches the same items again; that is harmless,
    because CORE keeps one version per (record_key, content_hash).
    """
    try:
        for sink in sinks:
            sink.write(records)
    except Exception as e:  # noqa: BLE001 - the source has failed already; report, don't raise
        log.error("[%s] could not keep the partial records of %s: %s", client_id, source_id, e)
        return 0
    log.warning("[%s] %s failed after %d records; they were kept", client_id, source_id, len(records))
    return len(records)


def run_client(
    cfg: ClientConfig,
    sinks: list[Sink],
    state_store: StateStore,
    *,
    frequency: str | None = None,
    source_ids: list[str] | None = None,
    limit: int | None = None,
    dry_run: bool = False,
    http_factory: HttpFactory = default_http,
) -> RunSummary:
    validate_sources(cfg)
    client_id = cfg.client.id
    run_id = f"{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}-{uuid.uuid4().hex[:8]}"
    summary = RunSummary(
        run_id=run_id, client_id=client_id, started_at=utc_now_iso(),
        frequency=frequency, dry_run=dry_run,
    )

    health = state_store.get(client_id, HEALTH_KEY)
    blocked = state_store.get(client_id, BLOCKED_HOSTS_KEY)
    news.load_blocked_hosts(blocked)
    for source in select_sources(cfg, frequency, source_ids):
        t0 = time.monotonic()
        result = SourceResult(source.id, source.type, source.competitor, "ok")
        records: list = []
        fetching = True
        http = None
        try:
            http = http_factory(cfg, source)
            connector = get_connector(source.type)(source, cfg, http, state_store.get(client_id, source.id))
            for r in islice(connector.fetch(), limit):
                records.append(r.finalize(run_id))
            fetching = False
            result.records = len(records)
            if not dry_run:
                for sink in sinks:
                    sink.write(records)
                # A limited run did not see everything, so its watermark must not advance.
                if limit is None:
                    state_store.set(client_id, source.id, connector.new_state)
            if limit is None:
                history = health.get(source.id, [])
                warnings = [*connector.warnings, volume_warning(connector.fetched, history)]
                result.warning = "; ".join(w for w in warnings if w) or None
                if connector.fetched is not None:
                    health[source.id] = [*history, connector.fetched][-HEALTH_RUNS:]
        except RobotsDisallowed as e:
            result.status = "skipped"
            result.warning = str(e)
        except Exception as e:  # noqa: BLE001 - isolate every source failure
            result.status = "failed"
            result.error = f"{type(e).__name__}: {e}"
            log.error("[%s] source %s failed: %s", client_id, source.id, result.error)
            if fetching and records and not dry_run:
                result.records = _keep_partial(sinks, records, client_id, source.id)
        finally:
            if hasattr(http, "close"):
                http.close()
        result.seconds = round(time.monotonic() - t0, 2)
        log.info("[%s] %-32s %-6s %5d records  %.1fs",
                 client_id, source.id, result.status, result.records, result.seconds)
        summary.results.append(result)

    summary.finished_at = utc_now_iso()
    if not dry_run:
        if limit is None and health:
            state_store.set(client_id, HEALTH_KEY, health)
        # A site's refusal is a fact about the site, so it is kept even after a --limit run.
        if news.blocked_hosts() != blocked:
            state_store.set(client_id, BLOCKED_HOSTS_KEY, news.blocked_hosts())
        for sink in sinks:
            sink.log_run(summary.to_dict())
    return summary
