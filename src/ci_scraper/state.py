"""Incremental-run state (watermarks), keyed by (client_id, source_id)."""

from __future__ import annotations

import json
import logging
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from typing import IO, Any, Iterator, Protocol

from ci_scraper.errors import ScraperError

log = logging.getLogger(__name__)

LOCK_WAIT_SECONDS = 3 * 3600   # longer than a full daily run, so an overlapping run waits for it
LOCK_POLL_SECONDS = 5


class StateStore(Protocol):
    def get(self, client_id: str, source_id: str) -> dict[str, Any]: ...
    def set(self, client_id: str, source_id: str, state: dict[str, Any]) -> None: ...


def _try_lock(f: IO[bytes]) -> bool:
    """Take an exclusive OS lock on ``f`` without waiting. The OS drops it if the process dies."""
    try:
        if sys.platform == "win32":
            import msvcrt

            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def _unlock(f: IO[bytes]) -> None:
    if sys.platform == "win32":
        import msvcrt

        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(f.fileno(), fcntl.LOCK_UN)


class LocalStateStore:
    """One JSON file per client. Good for laptops and long-lived servers."""

    def __init__(self, state_dir: str | Path):
        self.state_dir = Path(state_dir)

    def _path(self, client_id: str) -> Path:
        return self.state_dir / f"{client_id}.json"

    @contextmanager
    def lock(self, client_id: str, wait_seconds: float = LOCK_WAIT_SECONDS) -> Iterator[None]:
        """One run of a client at a time.

        A run reads its watermarks, health history and blocked sites when it starts and writes
        them back as it goes; two overlapping runs (e.g. the daily and weekly scheduled tasks)
        would overwrite each other's. A second run waits here until the first one finishes.
        """
        self.state_dir.mkdir(parents=True, exist_ok=True)
        path = self.state_dir / f"{client_id}.lock"
        with path.open("a+b") as f:
            deadline = time.monotonic() + wait_seconds
            waiting = False
            while not _try_lock(f):
                if time.monotonic() >= deadline:
                    raise ScraperError(
                        f"Another run of '{client_id}' still holds {path} after {wait_seconds / 60:.0f} minutes")
                if not waiting:
                    log.warning("Another run of '%s' is in progress; waiting for it to finish", client_id)
                    waiting = True
                time.sleep(LOCK_POLL_SECONDS)
            try:
                yield
            finally:
                _unlock(f)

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
