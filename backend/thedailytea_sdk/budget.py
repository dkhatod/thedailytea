"""HTTP response header delays: Retry-After and Cache-Control max-age as next-check times.

Pure arithmetic over response headers, shared by the host fetch budget and the SDK full-story
reader. No I/O, no clock of its own: the caller passes `now`.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime


def _lower(headers: Mapping[str, str]) -> dict[str, str]:
    return {str(k).lower(): str(v) for k, v in headers.items()}


def retry_after_delay(headers: Mapping[str, str], now: datetime) -> timedelta | None:
    """`Retry-After` as a delay from `now`: integer seconds or an HTTP-date."""
    value = _lower(headers).get("retry-after", "").strip()
    if not value:
        return None
    if value.isdigit():
        seconds = float(value)
    else:
        try:
            when = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=UTC)
        seconds = (when - now).total_seconds()
    return timedelta(seconds=seconds) if seconds > 0 else None


def max_age_delay(headers: Mapping[str, str]) -> timedelta | None:
    """`Cache-Control: max-age=N` as a delay; `no-store`/`0` states none."""
    control = _lower(headers).get("cache-control", "")
    best: timedelta | None = None
    for part in control.split(","):
        name, _, value = part.strip().partition("=")
        if name.strip().lower() != "max-age":
            continue
        text = value.strip().strip('"')
        if not text.isdigit():
            continue
        age = timedelta(seconds=int(text))
        if age.total_seconds() > 0 and (best is None or age > best):
            best = age
    return best


def next_check_after(headers: Mapping[str, str], now: datetime) -> timedelta | None:
    """The longer of the response's own next-check signals, or `None`."""
    delays = [d for d in (retry_after_delay(headers, now), max_age_delay(headers)) if d is not None]
    return max(delays) if delays else None
