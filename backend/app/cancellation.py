"""Cancelling a running technique extraction.

The extraction runs in its own thread and spends almost all its time in language model
calls (30-70 s locally). When the analyst stops it, or closes the page, the work must
stop too: otherwise the abandoned request keeps the model busy, and as Ollama serves one
request at a time, every later extraction waits behind it.

The token travels in a context variable, like the request ID, so the clients deep in
the call chain see it without every signature taking an extra argument. It is checked
between the steps, while waiting for the model, and between the streamed chunks of the
model's answer; leaving the stream closes the connection, which makes Ollama stop
generating.
"""

from __future__ import annotations

import contextvars
import threading


class Cancelled(Exception):
    """The client stopped the extraction. Not an LLMError: no fallback may run."""


class CancelToken:
    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def raise_if_cancelled(self) -> None:
        if self._event.is_set():
            raise Cancelled()


# Default: a token nobody cancels (evaluation scripts, the non-streaming endpoint)
current: contextvars.ContextVar[CancelToken] = contextvars.ContextVar("cancel_token", default=CancelToken())


def acquire(lock: threading.Lock, poll_seconds: float = 0.2) -> None:
    """Take the lock, giving up as soon as the current token is cancelled."""
    token = current.get()
    while not lock.acquire(timeout=poll_seconds):
        token.raise_if_cancelled()
    if token.cancelled:  # cancelled while the lock was being handed over
        lock.release()
        raise Cancelled()
