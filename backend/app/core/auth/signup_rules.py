"""Signup input rules (docs/auth-and-api.md §1-2, ADR-0001).

Pure functions over values: normalize what the client sent, or raise a typed
error. The database `CHECK` constraints are the backstop; these run first so a
bad value gets a stable `code` instead of an integrity error.
"""

from __future__ import annotations

import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.auth.errors import InvalidTimezoneError, InvalidUsernameError

# Mirrors the `users.username` CHECK in the schema. `fullmatch`, because `$`
# would let a trailing newline through.
_USERNAME_RE = re.compile(r"[a-z0-9_]{3,}")
RESERVED_USERNAMES = frozenset({"admin"})


def normalize_username(raw: str) -> str:
    """Trim, lowercase, and validate. Returns the stored form."""
    username = raw.strip().lower()
    if _USERNAME_RE.fullmatch(username) is None or username in RESERVED_USERNAMES:
        raise InvalidUsernameError("username is not allowed")
    return username


def resolve_timezone(raw: str | None, *, default: str) -> str:
    """The client's IANA zone if given and known, else the instance default."""
    if raw is None:
        return default
    name = raw.strip()
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError) as exc:
        raise InvalidTimezoneError("timezone is not known") from exc
    return name
