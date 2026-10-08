"""Repository errors (docs/auth-and-api.md §3).

Another user's resource returns 404, not 403. The repository is where that is
decided: a scoped query that finds nothing raises `NotFoundError`, so the API
layer never has to ask "does this row exist but belong to someone else?".
"""

from __future__ import annotations

from app.core.errors import AppError


class RepositoryError(AppError):
    """Base for repository failures."""

    code = "repository_error"
    http_status = 500


class NotFoundError(RepositoryError):
    """No row, or no row *for this user* — the two are deliberately the same.

    Returning 404 rather than 403 means a caller cannot probe for the existence
    of another user's resources (§3). The distinction is enforced in SQL: the
    scope is in the WHERE clause, so an unowned row is simply not found.
    """

    code = "not_found"
    http_status = 404

    def __init__(self, resource: str = "resource") -> None:
        super().__init__(f"{resource} not found")
        self.resource = resource
