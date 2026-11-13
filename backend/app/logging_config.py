"""Logging of the backend: what runs when, how long it takes, and where it got stuck.

Every line carries the ID of the request it belongs to, so the steps of one technique
extraction (which runs in its own thread) can be followed together:

    2026-11-13 10:31:02 INFO    [3f9a1c2e] app.extraction.extractor: decompose done in 14.2 s ...

The incident text itself is never logged, only its length: the analyst's text may be
confidential and the log file stays on disk. Text derived from it (the action sentences
of the decomposition) is logged on DEBUG level only (LOG_LEVEL=DEBUG in .env).
"""

from __future__ import annotations

import contextvars
import logging
import logging.handlers
import uuid
from pathlib import Path

LOGGER = "app"  # the package logger; uvicorn keeps its own access log
LOG_FILE = "soctip.log"
FORMAT = "%(asctime)s %(levelname)-7s [%(request_id)s] %(name)s: %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
MAX_BYTES = 5 * 1024 * 1024
BACKUP_COUNT = 5

request_id: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")


def new_request_id() -> str:
    return uuid.uuid4().hex[:8]


class _RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id.get()
        return True


def setup_logging(level: str = "INFO", log_dir: Path | None = None) -> logging.Logger:
    """Console handler, plus a rotating file in log_dir if given. Safe to call again:
    the handlers added by an earlier call are replaced, not duplicated."""
    logger = logging.getLogger(LOGGER)
    logger.setLevel(level.upper())
    for handler in [h for h in logger.handlers if getattr(h, "_soctip", False)]:
        logger.removeHandler(handler)
        handler.close()

    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        handlers.append(
            logging.handlers.RotatingFileHandler(
                log_dir / LOG_FILE, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8"
            )
        )
    formatter = logging.Formatter(FORMAT, DATE_FORMAT)
    for handler in handlers:
        handler._soctip = True  # type: ignore[attr-defined]
        handler.setFormatter(formatter)
        handler.addFilter(_RequestIdFilter())
        logger.addHandler(handler)
    return logger
