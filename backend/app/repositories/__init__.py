"""Repositories: the only code that runs SQL (docs/ARCHITECTURE.md §5).

Every repository is scoped to one user (`BaseRepository`), so no query can read
another user's rows (docs/data-model.md §8). The scoping invariant is asserted
by `backend/tests/test_repositories.py`.

Services call repositories; the API and worker call services. A repository
never imports `app.api` (enforced by import-linter).
"""

from app.repositories.base import BaseRepository, rowcount
from app.repositories.errors import NotFoundError, RepositoryError
from app.repositories.sessions import SessionRepository, SessionSummary

__all__ = [
    "BaseRepository",
    "NotFoundError",
    "RepositoryError",
    "SessionRepository",
    "SessionSummary",
    "rowcount",
]
