"""Route-local 404 errors for pictures and cutouts: one shape, never a 403."""

from __future__ import annotations

from app.core.errors import AppError


class PictureNotFound(AppError):
    """No such picture *for this reader*: the same 404 an unknown item gets (AGENTS.md)."""

    code = "not_found"
    http_status = 404


class CutoutNotFound(AppError):
    """No such cut-out *for this reader*: the same 404, and never a 403 (ADR-0125)."""

    code = "not_found"
    http_status = 404
