"""Signup input rules (docs/auth-and-api.md §1-2, ADR-0001).

Pure functions over values: normalize what the client sent, or raise a typed
error. The database `CHECK` constraints are the backstop; these run first so a
bad value gets a stable `code` instead of an integrity error.
"""

from __future__ import annotations

import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.auth.errors import InvalidEmailError, InvalidTimezoneError, InvalidUsernameError

# Mirrors the `users.username` CHECK in the schema. `fullmatch`, because `$`
# would let a trailing newline through.
_USERNAME_RE = re.compile(r"[a-z0-9_]{3,}")
RESERVED_USERNAMES = frozenset({"admin"})

# RFC 5321 path limit. The shape check is deliberately loose: no email is sent
# in the MVP, so this only rejects obvious typos.
MAX_EMAIL_LENGTH = 254
_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def normalize_username(raw: str) -> str:
    """Trim, lowercase, and validate. Returns the stored form."""
    username = raw.strip().lower()
    if _USERNAME_RE.fullmatch(username) is None or username in RESERVED_USERNAMES:
        raise InvalidUsernameError("username is not allowed")
    return username


def normalize_email(raw: str | None) -> str | None:
    """Trim; blank becomes `None`; otherwise check length and shape."""
    if raw is None:
        return None
    email = raw.strip()
    if not email:
        return None
    # The shape check's `[^@\s]` admits a NUL, which the text column cannot
    # store; it is not a plausible address either way.
    if "\x00" in email or len(email) > MAX_EMAIL_LENGTH or _EMAIL_RE.fullmatch(email) is None:
        raise InvalidEmailError("email is not valid")
    return email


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
