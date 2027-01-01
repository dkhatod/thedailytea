"""The RFC 9457 problem response contract."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

ProblemCategory = Literal[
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
]


class ProblemFieldError(BaseModel):
    field: str
    code: str
    pointer: str | None


class Problem(BaseModel):
    type: str
    title: str
    status: int
    code: str
    category: ProblemCategory
    detail: str
    request_id: str
    retryable: bool
    errors: list[ProblemFieldError] | None = None
    errors_truncated: bool | None = None
