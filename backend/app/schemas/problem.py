"""The RFC 9457 problem response contract."""

from __future__ import annotations

from pydantic import BaseModel


class ProblemFieldError(BaseModel):
    field: str
    code: str


class Problem(BaseModel):
    type: str
    title: str
    status: int
    code: str
    detail: str
    errors: list[ProblemFieldError] | None = None
