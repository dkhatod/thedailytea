"""Session lifetime, expiry rules, and the role gate (docs/auth-and-api.md §1-2).

Two clocks, on purpose:

- **idle** — a session dies after `IDLE_TTL` of no use.
- **absolute** — a session dies `ABSOLUTE_TTL` after creation, however active.

The second is what makes the first safe. Sliding expiry alone means a session
that is used daily never ends, so a stolen cookie is valid forever. The cap
bounds that.

The expiry rule lives here as pure functions over timestamps, not as a query,
so it is testable without a database and cannot drift between the places that
enforce it.
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any, Protocol

from app.core.auth.errors import RoleRequiredError

# §1 does not name durations; these are the conventional pair. Idle is short
# enough that an abandoned browser session ends, long enough not to log a
# daily reader out mid-edition. Absolute bounds a stolen cookie at 30 days.
IDLE_TTL = dt.timedelta(days=7)
ABSOLUTE_TTL = dt.timedelta(days=30)

VALID_ROLES = ("user", "admin")


class UserRecord(Protocol):
    """The fields the role gate and session code read from a user.

    A Protocol rather than a concrete model: the API layer passes whatever
    row it loaded, and this module stays free of SQLAlchemy.
    """

    id: uuid.UUID
    role: str


def now_utc() -> dt.datetime:
    """Single clock source, so tests can reason about expiry."""
    return dt.datetime.now(dt.UTC)


def is_expired(
    *,
    expires_at: dt.datetime,
    last_seen_at: dt.datetime,
    created_at: dt.datetime,
    now: dt.datetime,
) -> bool:
    """True when the session must be refused.

    Both clocks are checked. `expires_at` is maintained by the sliding rule;
    `created_at + ABSOLUTE_TTL` is derived, so it cannot be extended by a bug
    that keeps pushing `expires_at` forward.
    """
    if now >= expires_at:
        return True
    return now >= created_at + ABSOLUTE_TTL


def next_expiry(*, created_at: dt.datetime, now: dt.datetime) -> dt.datetime:
    """The `expires_at` to store after activity at `now`.

    Sliding, but clamped to the absolute maximum: an active session's stored
    expiry never moves past the point where `is_expired` would refuse it
    anyway. Without the clamp the stored value would quietly lie.
    """
    return min(now + IDLE_TTL, created_at + ABSOLUTE_TTL)


def require_role(user: UserRecord | dict[str, Any], role: str) -> None:
    """Raise `RoleRequiredError` unless `user` has `role`.

    §2: "A hidden UI link is not a permission — the dependency is the gate."
    Hiding an admin link in the browser is presentation. This function is the
    check that actually refuses the request.

    Fails closed: any role value that is not exactly the required one is
    refused, including values outside `VALID_ROLES`.
    """
    actual = user.get("role") if isinstance(user, dict) else getattr(user, "role", None)
    if actual not in VALID_ROLES or actual != role:
        raise RoleRequiredError(f"requires role {role!r}")
