"""Progress of the backend's start, for the UI while the service is loading.

The service loads in a background thread (app.api.main), so the server answers at once;
/api/health reports this progress until the service is ready. The slow part is the first
build of the search index (embedding every document, about an hour on a CPU); with the
bundled or cached index it takes seconds.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Literal

Stage = Literal["data", "index", "ready", "error"]

# Measured on a CPU (qwen3-embedding:0.6b, docs/experiments.md): the estimate before the
# first batch is done, after that the measured rate is used
SECONDS_PER_DOCUMENT_GUESS = 1.25


@dataclass(frozen=True)
class Snapshot:
    stage: Stage
    done: int
    total: int
    eta_seconds: float | None
    error: str


class StartupProgress:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._stage: Stage = "data"
            self._done = 0
            self._total = 0
            self._index_started: float | None = None
            self._error = ""

    def embedded(self, done: int, total: int) -> None:
        """Called by the index build: done of total documents embedded so far."""
        with self._lock:
            if self._index_started is None:
                self._index_started = time.monotonic()
            self._stage, self._done, self._total = "index", done, total

    def ready(self) -> None:
        with self._lock:
            self._stage = "ready"

    def failed(self, error: str) -> None:
        with self._lock:
            self._stage, self._error = "error", error

    def snapshot(self) -> Snapshot:
        with self._lock:
            eta = None
            if self._stage == "index" and self._total:
                left = self._total - self._done
                if self._done and self._index_started is not None:
                    eta = left * (time.monotonic() - self._index_started) / self._done
                else:
                    eta = left * SECONDS_PER_DOCUMENT_GUESS
            return Snapshot(self._stage, self._done, self._total, eta, self._error)


STARTUP = StartupProgress()
