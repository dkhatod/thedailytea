"""Auth errors (docs/auth-and-api.md §1-2).

Each error carries a stable `code`. Callers map them to HTTP statuses; the
messages stay generic so a failure response cannot leak whether a username
exists (§1: "failure responses are uniform").
"""

from __future__ import annotations

from app.core.errors import AppError


class AuthError(AppError):
    """Base for every auth failure. `code` is stable and machine-readable."""

    code = "auth_error"
    http_status = 401


class InvalidCredentialsError(AuthError):
    """Wrong password, or a username that does not exist.

    Deliberately one exception for both cases: the caller cannot accidentally
    distinguish them, and the message names neither (§1).
    """

    code = "invalid_credentials"
    http_status = 401

    def __init__(self, message: str = "invalid username or password") -> None:
        super().__init__(message)


class SessionExpiredError(AuthError):
    """The session is past its idle window or its absolute maximum.

    Distinct from `InvalidCredentialsError`: the client should prompt a fresh
    login rather than re-submit the same credentials.
    """

    code = "session_expired"
    http_status = 401


class SessionRevokedError(AuthError):
    """The session row is gone: revoked, or its user's password changed."""

    code = "session_revoked"
    http_status = 401


class PasswordPolicyError(AuthError):
    """The candidate password fails policy (§1: min length 12, no composition)."""

    code = "password_policy"
    http_status = 422


class RoleRequiredError(AuthError):
    """The caller is authenticated but lacks the role a route requires (§2).

    404 rather than 403 for a `user` reaching another user's resource is a
    repository concern (§3); this error is the role gate only.
    """

    code = "role_required"
    http_status = 403


class LastAdminError(AuthError):
    """The change would leave the instance with no enabled admin (§2).

    An instance with no admin cannot be administered through the web at all,
    so this is refused rather than warned about.
    """

    code = "last_admin"
    http_status = 409
