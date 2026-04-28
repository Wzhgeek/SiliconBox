"""Cursor-based pagination helpers."""
from __future__ import annotations

import base64
import json
from typing import Any


def encode_cursor(payload: dict[str, Any]) -> str:
    """Encode a dict as an opaque cursor string."""
    return base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")


def decode_cursor(cursor: str | None) -> dict[str, Any] | None:
    """Decode an opaque cursor string back to a dict, or None if invalid."""
    if not cursor:
        return None
    try:
        # Re-pad the cursor (stripped of = during encoding)
        padded = cursor + "=" * (4 - len(cursor) % 4) if len(cursor) % 4 else cursor
        return json.loads(base64.urlsafe_b64decode(padded.encode()).decode())
    except Exception:
        return None
