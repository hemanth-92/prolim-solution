"""Connector base class. A connector turns one configured source into Records."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Iterator

from ci_scraper.config import ClientConfig, SourceConfig
from ci_scraper.errors import ConfigError
from ci_scraper.http import HttpClient
from ci_scraper.models import Record


class Connector(ABC):
    type_name: str = ""                      # set by @register
    default_record_type: str = "record"
    required_params: tuple[str, ...] = ()
    description: str = ""

    def __init__(
        self,
        source: SourceConfig,
        client: ClientConfig,
        http: HttpClient,
        state: dict[str, Any] | None = None,
    ):
        self.source = source
        self.client = client
        self.http = http
        self.params = source.params
        self.state: dict[str, Any] = dict(state or {})
        # Connectors write their next watermark here; the runner persists it
        # only after the records were written successfully.
        self.new_state: dict[str, Any] = dict(self.state)
        # Items the source returned, before filtering out old or already-seen ones. The runner
        # uses it to spot a source that quietly stopped working. None = not applicable.
        self.fetched: int | None = None
        self.warnings: list[str] = []

    @classmethod
    def check_params(cls, source: SourceConfig) -> None:
        missing = [p for p in cls.required_params if source.params.get(p) in (None, "", [])]
        if missing:
            raise ConfigError(
                f"source '{source.id}' (type {source.type}) is missing params: {', '.join(missing)}"
            )

    def record(
        self,
        key: str,
        payload: dict[str, Any],
        url: str | None = None,
        record_type: str | None = None,
        competitor: str | None = None,
    ) -> Record:
        """Build a record. `competitor` overrides the source's owner, for sources that cover
        several competitors at once (e.g. a Google Trends comparison)."""
        return Record(
            client_id=self.client.client.id,
            source_id=self.source.id,
            source_type=self.source.type,
            competitor=competitor or self.source.competitor,
            record_type=record_type or self.source.record_type or self.default_record_type,
            record_key=str(key),
            payload=payload,
            url=url,
        )

    @abstractmethod
    def fetch(self) -> Iterator[Record]:
        """Yield new records since the last successful run."""
