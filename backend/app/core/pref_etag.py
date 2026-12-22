"""Strong session- and resource-bound ETag preconditions for preference writes."""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

from app.core.pref_errors import PreconditionFailedError


def preference_etag(
    secret_key: str,
    *,
    session_cookie: str,
    domain: str,
    user_id: str,
    saved: bool,
    preferences: dict[str, Any],
) -> str:
    representation = json.dumps(
        {"user_id": user_id, "saved": saved, "preferences": preferences},
        sort_keys=True,
        separators=(",", ":"),
    )
    payload = f"{domain}\0{session_cookie}\0{representation}".encode()
    digest = hmac.new(secret_key.encode(), payload, hashlib.sha256).hexdigest()
    return f'"{digest}"'


def require_if_match(if_match: str | None, current: str | None) -> None:
    if (
        if_match is None
        or current is None
        or not hmac.compare_digest(if_match.encode(), current.encode())
    ):
        raise PreconditionFailedError()
