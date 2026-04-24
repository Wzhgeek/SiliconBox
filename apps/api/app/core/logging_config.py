"""Structured JSON logging with request ID support."""

from __future__ import annotations

import json
import logging
import uuid
from contextvars import ContextVar

# Context variable for per-request request_id
request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")


class JsonFormatter(logging.Formatter):
    """Emit log records as single-line JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "request_id": request_id_ctx.get() or None,
            "module": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info and record.exc_info[1]:
            entry["exception"] = str(record.exc_info[1])
        if record.stack_info:
            entry["stack_info"] = record.stack_info
        extra = getattr(record, "extra", None)
        if isinstance(extra, dict) and extra:
            entry["extra"] = extra
        return json.dumps(entry, ensure_ascii=False, default=str)


def configure_json_logging() -> None:
    """Configure the root logger to output structured JSON."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    # Remove default handlers to avoid duplicate output
    for h in list(root.handlers):
        root.removeHandler(h)
    root.addHandler(handler)
    root.setLevel(logging.INFO)


def generate_request_id() -> str:
    """Generate a new UUID request_id and store it in the context variable."""
    rid = uuid.uuid4().hex[:12]
    request_id_ctx.set(rid)
    return rid
