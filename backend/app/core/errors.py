"""The error contract (docs/auth-and-api.md §3).

Every error the API turns into a response carries a stable machine-readable
`code` and the `http_status` it maps to. Layers raise; the API boundary
translates. Keeping both on the error means the mapping cannot drift from the
error that produced it.

This base is deliberately tiny. It exists so an API error handler can catch one
type and read two attributes, whatever layer raised.
"""

from __future__ import annotations

from typing import NotRequired, TypedDict

JOB_ERROR_CATEGORIES: tuple[str, ...] = (
    "validation",
    "auth",
    "forbidden",
    "not_found",
    "conflict",
    "precondition",
    "gone",
    "rate_limit",
    "dependency",
    "internal",
    "cancelled",
    "unavailable",
)


class JobError(TypedDict):
    code: str
    category: str
    retryable: bool
    reason: NotRequired[dict[str, object]]


class AppError(Exception):
    """Base for every error the API turns into a problem+json response."""

    code = "internal_error"
    http_status = 500
