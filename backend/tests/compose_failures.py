"""Structured compose failures a worker test can raise without an engine (ADR-0088 am.38)."""

from __future__ import annotations

from app.core.errors import AppError


class PageLimitFailure(AppError):
    """The legacy page-limit code the job records; the class itself died with the old engine."""

    code = "edition_page_limit"
    http_status = 422


def expected_job_error(code: str, *, reason: dict[str, object] | None = None) -> dict[str, object]:
    """The typed Job.error a worker records for a failure code."""
    error: dict[str, object] = {"code": code, "category": "internal", "retryable": False}
    if reason is not None:
        error["reason"] = reason
    return error


CURATED_EXHIBIT_REASON: dict[str, object] = {
    "kind": "composer",
    "code": "curated-failed",
    "params": {"stage": "compose", "error": "exhibit_plate_too_tall"},
}
