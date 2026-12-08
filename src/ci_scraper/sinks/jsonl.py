"""Local JSON-lines sink: <out_dir>/<client_id>/<run_id>.jsonl, one record per line."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ci_scraper.models import Record


class JsonlSink:
    def __init__(self, out_dir: str | Path):
        self.out_dir = Path(out_dir)

    def _client_dir(self, client_id: str) -> Path:
        d = self.out_dir / client_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def write(self, records: list[Record]) -> int:
        if not records:
            return 0
        first = records[0]
        path = self._client_dir(first.client_id) / f"{first.run_id}.jsonl"
        with path.open("a", encoding="utf-8") as f:
            for r in records:
                f.write(r.to_json() + "\n")
        return len(records)

    def log_run(self, summary: dict[str, Any]) -> None:
        path = self._client_dir(summary["client_id"]) / "_runs.jsonl"
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(summary, default=str, ensure_ascii=False) + "\n")

    def close(self) -> None:
        pass
