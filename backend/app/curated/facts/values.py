"""Reading a plugin's JSON without trusting it.

A payload is `dict[str, Any]` stored as JSONB: any key may be absent, `null`, or
the wrong kind, and a plugin that drifts must produce a missing fact, never a
crash inside the builder or a fact that is not there. Every read goes through one
of these, so "what does a payload state" has one answer.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def mapping(value: object) -> Mapping[str, Any]:
    """A JSON object as a mapping, or an empty one."""
    return value if isinstance(value, Mapping) else {}


def text(value: object) -> str | None:
    """A non-empty string, or `None`: a payload's whitespace is not a value."""
    if isinstance(value, str) and value.strip():
        return value
    return None


def integer(value: object) -> int | None:
    """A whole number, or `None`. `True` is not a number here."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def positive(value: object) -> int | None:
    """A whole number above zero, or `None`."""
    number = integer(value)
    return number if number is not None and number > 0 else None
