class ScraperError(Exception):
    """Base class for all scraper errors."""


class ConfigError(ScraperError):
    """The client configuration is invalid or incomplete."""


class MissingDependency(ScraperError):
    """An optional package needed by a connector or sink is not installed."""

    def __init__(self, package: str, extra: str):
        super().__init__(
            f"Package '{package}' is required. Install it with: pip install -e \".[{extra}]\""
        )


class RobotsDisallowed(ScraperError):
    """robots.txt disallows fetching the URL."""


class SiteRefused(RobotsDisallowed):
    """The site will not even show us robots.txt (HTTP 401/403): it refuses automated access."""
