from __future__ import annotations

from typing import Any, Protocol

from ci_scraper.models import Record


class Sink(Protocol):
    def write(self, records: list[Record]) -> int:
        """Persist records; return how many were written."""
        ...

    def log_run(self, summary: dict[str, Any]) -> None:
        """Persist the run summary (one per client run)."""
        ...

    def close(self) -> None: ...
