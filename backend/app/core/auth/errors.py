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


class InvalidUsernameError(AuthError):
    """The username fails the format rule or is reserved (ADR-0001)."""

    code = "invalid_username"
    http_status = 422


class InvalidEmailError(AuthError):
    """The optional email is not a plausible address."""

    code = "invalid_email"
    http_status = 422


class InvalidTimezoneError(AuthError):
    """The timezone is not an IANA name this host knows."""

    code = "invalid_timezone"
    http_status = 422


class UsernameTakenError(AuthError):
    """Signup collided with an existing username (`users_username_key`).

    The explicit 409 reveals that the name exists. Signup cannot hide that
    without email verification; the trade-off is recorded in the signup ADR.
    """

    code = "username_taken"
    http_status = 409


class EmailTakenError(AuthError):
    """Signup collided with an existing email (`users_email_lower_key`).

    Raised by the repository only. The signup service catches it and creates the
    account without the email, so the API never reports that an email exists.
    """

    code = "email_taken"
    http_status = 409


class SignupClosedError(AuthError):
    """The instance does not accept open signup (mode `invite` or `closed`)."""

    code = "signup_closed"
    http_status = 403


class RateLimitedError(AuthError):
    """Too many attempts from one client in the current window."""

    code = "rate_limited"
    http_status = 429

    def __init__(self, message: str = "too many attempts", *, retry_after: int = 60) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class OriginMismatchError(AuthError):
    """A state-changing request came from an origin we do not accept (§1 CSRF)."""

    code = "origin_mismatch"
    http_status = 403

    def __init__(self, message: str = "request origin is not allowed") -> None:
        super().__init__(message)
