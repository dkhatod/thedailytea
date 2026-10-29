"""Cursor for the account-scoped stored-reading search."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import uuid
from datetime import datetime

from app.core.errors import AppError


class InvalidCursor(AppError):
    code = "invalid_cursor"
    http_status = 400


def _fingerprint(user_id: uuid.UUID, query: str) -> str:
    return hashlib.sha256(f"1\0{user_id}\0{query}".encode()).hexdigest()


def encode_cursor(user_id: uuid.UUID, query: str, created_at: datetime, item_id: uuid.UUID) -> str:
    data = [1, _fingerprint(user_id, query), created_at.isoformat(), str(item_id)]
    return base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode()).decode()


def decode_cursor(cursor: str, user_id: uuid.UUID, query: str) -> tuple[datetime, uuid.UUID]:
    try:
        raw = base64.b64decode(cursor.encode("ascii"), altchars=b"-_", validate=True)
        data = json.loads(raw)
        if not isinstance(data, list) or len(data) != 4 or type(data[0]) is not int:
            raise ValueError
        if data[0] != 1 or data[1] != _fingerprint(user_id, query):
            raise ValueError
        if not isinstance(data[2], str) or not isinstance(data[3], str):
            raise ValueError
        created_at = datetime.fromisoformat(data[2])
        if created_at.tzinfo is None or created_at.utcoffset() is None:
            raise ValueError
        return created_at, uuid.UUID(data[3])
    except (ValueError, TypeError, UnicodeError, binascii.Error, OverflowError) as exc:
        raise InvalidCursor("invalid cursor") from exc
