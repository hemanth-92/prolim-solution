"""Polite HTTP client: retries with backoff, per-host rate limiting, robots.txt."""

from __future__ import annotations

import logging
import time
from urllib.parse import urlsplit

import requests
from protego import Protego
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from ci_scraper.errors import RobotsDisallowed, SiteRefused

log = logging.getLogger(__name__)


class HttpClient:
    # Shared across instances so two sources hitting the same host stay throttled.
    _host_last_request: dict[str, float] = {}
    _robots_cache: dict[str, Protego | bool] = {}   # rules, or allow/disallow everything

    def __init__(
        self,
        user_agent: str,
        timeout: float = 30.0,
        rate_limit_seconds: float = 2.0,
        respect_robots: bool = True,
        retries: int = 3,
    ):
        self.user_agent = user_agent
        self.timeout = timeout
        self.rate_limit_seconds = rate_limit_seconds
        self.respect_robots = respect_robots
        self.session = requests.Session()
        self.session.headers.update(
            {"User-Agent": user_agent, "Accept-Language": "en;q=0.9,*;q=0.5"}
        )
        retry = Retry(
            total=retries,
            backoff_factor=1.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET", "HEAD"}),
            respect_retry_after_header=True,
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        self._once = requests.Session()   # no retries: for optional pages
        self._once.headers.update(self.session.headers)

    # -- robots.txt ---------------------------------------------------------
    def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        # Protego, not urllib.robotparser: the latter ignores "*" wildcards before Python 3.15.
        rules = self._robots_cache.get(base)
        if rules is None:
            try:
                self._throttle(parts.netloc)
                resp = self.session.get(f"{base}/robots.txt", timeout=self.timeout)
                if resp.status_code in (401, 403):
                    rules = False
                elif resp.status_code >= 400:
                    rules = True
                else:
                    rules = Protego.parse(resp.text)
            except requests.RequestException as e:
                log.warning("Could not read %s/robots.txt (%s); assuming allowed", base, e)
                rules = True
            self._robots_cache[base] = rules
        return rules if isinstance(rules, bool) else rules.can_fetch(url, self.user_agent)

    # -- throttling -----------------------------------------------------------
    def _throttle(self, host: str) -> None:
        last = self._host_last_request.get(host)
        if last is not None:
            wait = self.rate_limit_seconds - (time.monotonic() - last)
            if wait > 0:
                time.sleep(wait)
        self._host_last_request[host] = time.monotonic()

    def throttle(self, host: str) -> None:
        """Rate-limit only; for libraries that make their own requests to ``host``."""
        self._throttle(host)

    def before_request(self, url: str) -> None:
        """robots check + throttle; call this before any non-requests fetch (e.g. a browser)."""
        if self.respect_robots and not self.allowed(url):
            parts = urlsplit(url)
            if self._robots_cache.get(f"{parts.scheme}://{parts.netloc}") is False:
                raise SiteRefused(f"{parts.netloc} refuses automated access (robots.txt answered 401/403)")
            raise RobotsDisallowed(f"robots.txt disallows {url}")
        self._throttle(urlsplit(url).netloc)

    def get(self, url: str, *, retry: bool = True, **kwargs) -> requests.Response:
        self.before_request(url)
        resp = (self.session if retry else self._once).get(url, timeout=kwargs.pop("timeout", self.timeout), **kwargs)
        resp.raise_for_status()
        return resp
