"""Auth core (docs/auth-and-api.md §1-2).

Password hashing, session tokens, session lifetime, and the role gate.

This package is deliberately free of SQLAlchemy and of FastAPI. The rules it
owns — how a password is hashed, when a session is expired, who may act — are
pure functions over values, so they hold wherever they are called from and are
testable without a database. The repository layer loads rows; the API layer
maps errors to statuses.
"""

from __future__ import annotations
