"""A single web page, emitted only when its main text changes."""

from __future__ import annotations

import hashlib
from typing import Iterator

from bs4 import BeautifulSoup

from ci_scraper.config import ClientConfig, SourceConfig
from ci_scraper.connectors.base import Connector
from ci_scraper.content import MIN_TEXT, is_block_page, main_text, squash, structured_prices, visible_text
from ci_scraper.errors import ConfigError, RobotsDisallowed, ScraperError
from ci_scraper.models import Record
from ci_scraper.registry import register

RENDER_MODES = ("auto", "http", "browser")


def _fetch_browser_html(url: str, *, user_agent: str, timeout_ms: int = 30000,
                        wait_until: str = "networkidle") -> str:
    """Render a JS-heavy page with Playwright (requires `pip install -e .[browser]`)."""
    try:
        from playwright.sync_api import Error, TimeoutError, sync_playwright
    except ImportError as e:
        raise ScraperError(
            "this page needs a browser: `pip install -e .[browser]` and `playwright install chromium`"
        ) from e
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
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


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Page:
    def __init__(self, html: bytes | str, selector: str | None):
        soup = BeautifulSoup(html, "html.parser")
        self.title = soup.title.get_text(strip=True) if soup.title else None
        meta = soup.find("meta", attrs={"name": "description"})
        self.description = meta.get("content") if meta else None
        self.loads_scripts = soup.find("script", src=True) is not None
        # Read the embedded data before visible_text() removes the scripts holding it.
        data_soup = BeautifulSoup(html, "html.parser")
        full = visible_text(soup)
        self.prices: list[str] = []
        if selector:
            self.text = self.old_text = " ".join(squash(n.get_text(" ")) for n in soup.select(selector))
            return
        self.old_text = full          # how pages were read before menus and footers were dropped
        self.text = main_text(soup)
        self.prices = structured_prices(data_soup, full)
        if self.prices:
            self.text = f"Prices published by the site: {'; '.join(self.prices)}. {self.text}"


@register("web_page")
class WebPage(Connector):
    default_record_type = "web_page"
    required_params = ("url",)
    description = ("One page's text; emits on change. params: url, selector, max_chars, only_on_change, "
                   "render (auto | http | browser; auto uses a browser only when the page is empty without one)")

    @classmethod
    def check_params(cls, source: SourceConfig) -> None:
        super().check_params(source)
        render = source.params.get("render", "auto")
        if render not in RENDER_MODES:
            raise ConfigError(
                f"source '{source.id}' (type {source.type}) has invalid render={render!r}; "
                f"use one of {', '.join(RENDER_MODES)}"
            )

    def _browser_page(self) -> Page:
        url = self.params["url"]
        self.http.before_request(url)     # robots.txt + rate limit, as for any other request
        return Page(_fetch_browser_html(
            url,
            user_agent=self.client.defaults.user_agent,
            timeout_ms=int(self.client.defaults.timeout_seconds * 1000),
            wait_until=str(self.params.get("wait_until", "networkidle")),
        ), self.params.get("selector"))

    def _load(self) -> Page:
        render = self.params.get("render", "auto")
        if render == "browser":
            return self._browser_page()
        page = Page(self.http.get(self.params["url"]).content, self.params.get("selector"))
        if render == "auto" and len(page.text) < MIN_TEXT and page.loads_scripts:
            try:
                return self._browser_page()
            except RobotsDisallowed:
                raise
            except ScraperError as e:
                self.warnings.append(str(e))
        return page

    def fetch(self) -> Iterator[Record]:
        url = self.params["url"]
        page = self._load()
        text, length = page.text, len(page.text)
        # Never record an error page as if the competitor had changed their site.
        if is_block_page(text):
            raise ScraperError(f"{url} returned a block or captcha page")
        if length < MIN_TEXT <= self.state.get("text_length", 0):
            raise ScraperError(f"{url} is nearly empty ({length} characters); it had {self.state['text_length']}")
        if length < MIN_TEXT:
            self.warnings.append(f"page has only {length} characters of text")
            if page.loads_scripts:
                return     # an unrendered page, not the competitor's content

        text_hash, old_hash = _sha(text), self.state.get("text_hash")
        self.new_state = {"text_hash": text_hash, "text_length": length}
        if self.params.get("only_on_change", True):
            # State without text_length was saved when menus and footers still counted as text.
            unchanged_since_upgrade = "text_length" not in self.state and old_hash == _sha(page.old_text)
            if old_hash == text_hash or unchanged_since_upgrade:
                return
        yield self.record(
            url,
            {
                "title": page.title,
                "meta_description": page.description,
                "text": text[: int(self.params.get("max_chars", 20000))],
                "text_length": length,
                "text_hash": text_hash,
                "changed_from_hash": old_hash,
            },
            url=url,
        )
