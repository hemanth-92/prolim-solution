"""Turn raw HTML into useful text. Nothing here is specific to a site, country or industry."""

from __future__ import annotations

import json
import re
import warnings
from datetime import datetime, timezone
from typing import Any, Iterator

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

# Pages are read as HTML on purpose, also when a server sends XHTML or an XML document.
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

MIN_TEXT = 200            # shorter than this, a page has no real content
MIN_ARTICLE = 300
MAX_PRICES = 200

_INVISIBLE = ["script", "style", "noscript", "svg", "template"]
_BOILERPLATE = "nav, footer, [role=navigation], [role=contentinfo]"
_BLOCKED = re.compile(
    r"access denied|just a moment|verify (that )?you are (a )?human|are you a robot|captcha|"
    r"unusual traffic|request (was )?blocked|enable javascript and cookies", re.I)
# Script markers found only on bot-check pages (some services also add a script to normal
# pages, hence the page-length test in is_challenge).
_CHALLENGE = re.compile(r"sucuri_cloudproxy|_cf_chl_opt|_Incapsula_Resource|captcha-delivery\.com|px-captcha", re.I)
_PRICE_IN_TEXT = re.compile(
    r"(?:[$€£¥₹₩₽₺₫฿₪₦]|\b(?:rs\.?|[A-Z]{3}))\s?\d|\d\s?(?:[€₽₫₺]|(?:USD|EUR|GBP|INR|AED|SAR|zł|kr)\b)")
_CODES = "AED|AUD|BRL|CAD|CHF|CNY|EUR|GBP|IDR|INR|JPY|MXN|MYR|PHP|PLN|SAR|SEK|SGD|THB|TRY|USD|ZAR"
_PRICE = re.compile(rf"(?:[$€£¥₹₩₽₺₫฿₪₦]|\b(?:rs\.?|{_CODES}))\s?\d[\d,.]*"
                    rf"|\d[\d,.]*\s?(?:[€₽₫₺]|(?:{_CODES}|zł|kr)\b)", re.I)
_NAME_KEYS = ("name", "title", "planName", "productName", "displayName", "packName")
_PRICE_KEY = re.compile(
    r"^(price|amount|mrp|(sale|offer|selling|list|monthly|annual|final|current|base)_?price)$", re.I)


def squash(text: str) -> str:
    return " ".join(text.split())


def visible_text(soup: BeautifulSoup) -> str:
    """All visible text. Removes scripts and styles from ``soup``."""
    for tag in soup(_INVISIBLE):
        tag.decompose()
    return squash(soup.get_text(" "))


def main_text(soup: BeautifulSoup) -> str:
    """Visible text without menus and footers, so edits to those do not look like page changes."""
    full = visible_text(soup)
    for tag in soup.select(_BOILERPLATE):
        tag.decompose()
    text = squash(soup.get_text(" "))
    return text if len(text) >= MIN_TEXT else full


def price_mentions(text: str) -> list[str]:
    """The distinct prices a text states, written the same way each time: "₹ 499.00" -> "₹499"."""
    found = (re.sub(r"\s", "", m.group()).rstrip(".,").upper() for m in _PRICE.finditer(text))
    return sorted({re.sub(r"\.00?(?!\d)", "", p) for p in found})


def is_block_page(text: str) -> bool:
    """A short page that only says "access denied" or asks for a captcha."""
    return len(text) < 1500 and bool(_BLOCKED.search(text))


def is_challenge(html: bytes | str) -> bool:
    """A bot check (Cloudflare, Sucuri, Imperva, DataDome, PerimeterX) or block page instead of
    the page. A browser could pass some of them; the site is refusing automated access, so we stop."""
    raw = html.decode("utf-8", "replace") if isinstance(html, bytes) else html
    text = visible_text(BeautifulSoup(raw, "html.parser"))
    return is_block_page(text) or (bool(_CHALLENGE.search(raw)) and len(text) < 1500)


def needs_browser(html: bytes | str) -> bool:
    """An empty page that builds its content with JavaScript."""
    soup = BeautifulSoup(html, "html.parser")
    return soup.find("script", src=True) is not None and len(visible_text(soup)) < MIN_TEXT


def _json_scripts(soup: BeautifulSoup, mime: str) -> Iterator[Any]:
    for tag in soup.find_all("script", type=mime):
        try:
            yield json.loads(tag.string or "", strict=False)
        except ValueError:
            continue


def _dicts(node: Any) -> Iterator[dict]:
    stack = [node]
    while stack:
        n = stack.pop()
        if isinstance(n, dict):
            yield n
            stack.extend(n.values())
        elif isinstance(n, list):
            stack.extend(n)


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        n = float(str(value).replace(",", ""))
    except ValueError:
        return None
    return n if 0 < n < float("inf") else None


def structured_prices(soup: BeautifulSoup, text: str) -> list[str]:
    """Prices the site publishes as data: "Plan name: INR 199". Call before scripts are removed.

    schema.org offers are always read. Other embedded JSON (e.g. a Next.js page's data) is
    only read when the visible text states no price, because it is noisier.
    """
    found: set[str] = set()
    for data in _json_scripts(soup, "application/ld+json"):
        for item in _dicts(data):
            offers = item.get("offers")
            for offer in offers if isinstance(offers, list) else [offers]:
                if not isinstance(offer, dict):
                    continue
                price = _number(offer.get("price")) or _number(offer.get("lowPrice"))
                name = offer.get("name") or item.get("name")
                if price and isinstance(name, str):
                    found.add(f"{squash(name)}: {offer.get('priceCurrency') or ''} {price:g}".replace("  ", " "))
    if not found and not _PRICE_IN_TEXT.search(text):
        for data in _json_scripts(soup, "application/json"):
            for item in _dicts(data):
                name = next((item[k] for k in _NAME_KEYS if isinstance(item.get(k), str) and item[k].strip()), None)
                price = next((p for k, v in item.items() if _PRICE_KEY.match(k) and (p := _number(v))), None)
                if name and price:
                    found.add(f"{squash(name)[:120]}: {price:g}")
    return sorted(found)[:MAX_PRICES]


def utc_iso(value: Any) -> str | None:
    """An ISO timestamp in UTC ("Z" and missing offsets read as UTC), or None if it is not one."""
    try:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).isoformat()


def article_date(html: bytes | str) -> str | None:
    """When the page itself says the article was published (ISO, UTC)."""
    soup = BeautifulSoup(html, "html.parser")
    values = [item.get("datePublished") for data in _json_scripts(soup, "application/ld+json") for item in _dicts(data)]
    meta = soup.find("meta", property="article:published_time")
    values.insert(0, meta.get("content") if meta else None)
    return next((d for d in map(utc_iso, values) if d), None)


def article_text(html: bytes | str) -> str | None:
    """The body of a news article, or None when no real article text is found."""
    soup = BeautifulSoup(html, "html.parser")
    for data in _json_scripts(soup, "application/ld+json"):
        for item in _dicts(data):
            body = item.get("articleBody")
            if isinstance(body, str):
                body = squash(BeautifulSoup(body, "html.parser").get_text(" "))
                if len(body) >= MIN_ARTICLE:
                    return body
    for tag in soup([*_INVISIBLE, "nav", "footer", "aside", "form"]):
        tag.decompose()

    def paragraphs(node) -> str:
        texts = (squash(p.get_text(" ")) for p in node.find_all("p"))
        return " ".join(t for t in texts if len(t) >= 40)

    text = max((paragraphs(a) for a in soup.find_all("article")), key=len, default="")
    if len(text) < MIN_ARTICLE:
        text = paragraphs(soup)
    return text if len(text) >= MIN_ARTICLE and not is_block_page(text) else None
