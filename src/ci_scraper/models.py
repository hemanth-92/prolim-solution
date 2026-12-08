"""The universal record envelope.

Every connector, whatever it scrapes, emits ``Record`` objects with the same
shape. Source-specific data lives in ``payload`` (stored as a Snowflake
VARIANT), so adding a new source or client never requires a schema change.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Record:
    client_id: str      # whose project this is, e.g. "dishtv"
    source_id: str      # unique source id from the client config
    source_type: str    # connector type, e.g. "google_play_reviews"
    competitor: str     # competitor id from the config, or "market"
    record_type: str    # review | app_stats | web_page | news | trend | document | ...
    record_key: str     # natural key inside the source (review id, url, ...)
    payload: dict[str, Any]
    url: str | None = None
    scraped_at: str = field(default_factory=utc_now_iso)
    run_id: str = ""
    content_hash: str = ""

    def finalize(self, run_id: str) -> "Record":
        """Stamp the run id and a content hash (used downstream for change detection)."""
        self.run_id = run_id
        canonical = json.dumps(self.payload, sort_keys=True, default=str, ensure_ascii=False)
        self.content_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return self

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), default=str, ensure_ascii=False)
