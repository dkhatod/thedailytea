"""Paper creation errors."""

from __future__ import annotations

from app.core.errors import AppError


class PaperCreateError(AppError):
    """A paper could not be created; `code` names why (limit, name)."""

    http_status = 422

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
