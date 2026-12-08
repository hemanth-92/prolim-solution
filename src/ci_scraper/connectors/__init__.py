"""Built-in connectors. Importing this package registers all of them."""

from ci_scraper.connectors import (  # noqa: F401
    app_store, gdelt, google_play, google_trends, rss, sitemap, web_archive, web_page,
)
from ci_scraper.connectors.base import Connector

__all__ = ["Connector"]
