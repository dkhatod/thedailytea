"""Structured compose failures a worker test can raise without an engine (ADR-0088 am.38)."""

from __future__ import annotations

from app.core.errors import AppError


class PageLimitFailure(AppError):
    """The legacy page-limit code the job records; the class itself died with the old engine."""

    code = "edition_page_limit"
    http_status = 422
