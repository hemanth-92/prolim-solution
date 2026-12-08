"""Incremental-run state (watermarks), keyed by (client_id, source_id)."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Protocol


class StateStore(Protocol):
    def get(self, client_id: str, source_id: str) -> dict[str, Any]: ...
    def set(self, client_id: str, source_id: str, state: dict[str, Any]) -> None: ...


class LocalStateStore:
    """One JSON file per client. Good for laptops and long-lived servers."""

    def __init__(self, state_dir: str | Path):
        self.state_dir = Path(state_dir)

    def _path(self, client_id: str) -> Path:
        return self.state_dir / f"{client_id}.json"

    def _load(self, client_id: str) -> dict[str, Any]:
        p = self._path(client_id)
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}

    def get(self, client_id: str, source_id: str) -> dict[str, Any]:
        return self._load(client_id).get(source_id, {})

    def set(self, client_id: str, source_id: str, state: dict[str, Any]) -> None:
        data = self._load(client_id)
        data[source_id] = state
        self.state_dir.mkdir(parents=True, exist_ok=True)
        tmp = self._path(client_id).with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        # Sync tools (OneDrive, antivirus) can briefly lock the file on Windows.
        for attempt in range(10):
            try:
                tmp.replace(self._path(client_id))
                return
            except PermissionError:
                if attempt == 9:
                    raise
                time.sleep(0.3)
