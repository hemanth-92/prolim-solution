"""Render a page that builds its content with JavaScript. Optional: `pip install -e .[browser]`.

Callers check robots.txt and bot challenges first: a browser is for pages that are empty
without one, never for getting past a site that refuses automated access.
"""

from __future__ import annotations

from ci_scraper.errors import ScraperError


class BrowserUnavailable(ScraperError):
    """Playwright is not installed."""


def fetch_browser_html(url: str, *, user_agent: str, timeout_ms: int = 30000,
                       wait_until: str = "networkidle") -> str:
    try:
        from playwright.sync_api import Error, TimeoutError, sync_playwright
    except ImportError as e:
        raise BrowserUnavailable(
            "this page needs a browser: `pip install -e .[browser]` and `playwright install chromium`"
        ) from e
    try:
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=True)
            except Error as e:
                if "Executable doesn't exist" in str(e):
                    raise BrowserUnavailable(
                        "the browser is not downloaded yet: run `playwright install chromium`") from e
                raise
            try:
                page = browser.new_page(user_agent=user_agent)
                resp = page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                if resp is not None and resp.status >= 400:
                    raise ScraperError(f"HTTP {resp.status} in the browser for {url}")
                try:
                    page.wait_for_load_state(wait_until, timeout=timeout_ms)
                except TimeoutError:
                    pass   # pages that keep polling never go idle; use what has rendered
                return page.content()
            finally:
                browser.close()
    except Error as e:
        raise ScraperError(f"browser could not load {url}: {str(e).splitlines()[0]}") from e
