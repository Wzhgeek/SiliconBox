"""Cancellation signal management for long-running operations.

Uses threading.Event for O(1) cross-thread cancellation checks
instead of polling a DB column (which would be impacted by SQLAlchemy
identity-map caching across sessions).
"""

import threading
from collections.abc import Callable

_lock = threading.Lock()
_events: dict[str, threading.Event] = {}


def register_operation(project_id: str) -> None:
    """Register a running operation for *project_id*.

    If a previous event exists it is replaced, which implicitly resets
    the cancellation signal so a new operation always starts clean.
    """
    with _lock:
        _events[project_id] = threading.Event()


def unregister_operation(project_id: str) -> None:
    """Remove the cancellation event after the operation completes."""
    with _lock:
        _events.pop(project_id, None)


def request_cancellation(project_id: str) -> bool:
    """Signal cancellation for *project_id*.

    Returns ``True`` if there was an active operation to cancel,
    ``False`` if no operation was registered (idempotent).
    """
    with _lock:
        ev = _events.get(project_id)
        if ev is None:
            return False
        ev.set()
        return True


def is_cancelled(project_id: str) -> bool:
    """Return ``True`` if cancellation has been requested.

    Safe to call from any thread.  O(1) – no DB round-trip.
    """
    with _lock:
        ev = _events.get(project_id)
        if ev is None:
            return False
        return ev.is_set()


def make_is_cancelled_cb(project_id: str) -> Callable[[], bool]:
    """Return a bound callable ``() -> bool`` for passing into workers."""
    return lambda pid=project_id: is_cancelled(pid)
