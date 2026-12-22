"""Typed preference precondition error."""

from __future__ import annotations

from app.core.errors import AppError


class PreconditionFailedError(AppError):
    code = "precondition_failed"
    http_status = 412
