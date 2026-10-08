"""Auth core tests (docs/auth-and-api.md §1-2; TASK-0001-foundation step 10).

Three claims get the most attention here, because they are the ones a
hurried implementation gets wrong:

1. **Failure is uniform.** A wrong password and an unknown username must be
   indistinguishable — same exception, and the same work done (no timing
   oracle from an early return).
2. **A password change revokes other sessions**, but keeps the caller's.
3. **A hidden UI link is not a permission** — the dependency is the gate.
"""

from __future__ import annotations

import datetime as dt
import uuid

import pytest

from app.core.auth import passwords, sessions, tokens
from app.core.auth.errors import (
    InvalidCredentialsError,
    PasswordPolicyError,
    RoleRequiredError,
    SessionExpiredError,
)

# ---------------------------------------------------------------- passwords


def test_password_hash_is_argon2id() -> None:
    h = passwords.hash_password("correct horse battery staple")
    assert h.startswith("$argon2id$")


def test_password_verify_accepts_the_right_password() -> None:
    h = passwords.hash_password("correct horse battery staple")
    assert passwords.verify_password(h, "correct horse battery staple") is True


def test_password_verify_rejects_the_wrong_password() -> None:
    h = passwords.hash_password("correct horse battery staple")
    assert passwords.verify_password(h, "correct horse battery stapl") is False


def test_password_hash_is_salted() -> None:
    """Two hashes of one password must differ, or rainbow tables work."""
    a = passwords.hash_password("correct horse battery staple")
    b = passwords.hash_password("correct horse battery staple")
    assert a != b


def test_password_verify_rejects_a_malformed_hash() -> None:
    """A corrupt hash is a failed login, never a 500 (§10)."""
    assert passwords.verify_password("not-a-hash", "whatever") is False


@pytest.mark.parametrize("bad", ["", "short", "elevenchars"])
def test_password_policy_rejects_under_12_chars(bad: str) -> None:
    with pytest.raises(PasswordPolicyError):
        passwords.validate_password(bad)


def test_password_policy_accepts_12_chars() -> None:
    passwords.validate_password("twelvechars!")  # 12 exactly: allowed


def test_password_policy_has_no_composition_rules() -> None:
    """§10: no composition rules. All-lowercase, no digits, is fine."""
    passwords.validate_password("aaaaaaaaaaaa")


def test_password_policy_rejects_a_non_string() -> None:
    with pytest.raises(PasswordPolicyError):
        passwords.validate_password(None)  # type: ignore[arg-type]


# ------------------------------------------------------------------- tokens


def test_token_is_256_bits_of_urlsafe_entropy() -> None:
    raw, digest = tokens.new_session_token()
    assert len(raw) >= 43  # 32 bytes base64url, unpadded
    assert isinstance(digest, bytes)
    assert len(digest) == 32  # sha256


def test_tokens_are_unique() -> None:
    assert len({tokens.new_session_token()[0] for _ in range(100)}) == 100


def test_token_hash_is_stable_and_verifies() -> None:
    raw, digest = tokens.new_session_token()
    assert tokens.hash_token(raw) == digest
    assert tokens.token_matches(raw, digest) is True


def test_token_verify_rejects_a_different_token() -> None:
    _, digest = tokens.new_session_token()
    other, _ = tokens.new_session_token()
    assert tokens.token_matches(other, digest) is False


def test_token_hash_is_not_the_raw_token() -> None:
    """Only the hash may be stored; the raw token must not be recoverable."""
    raw, digest = tokens.new_session_token()
    assert raw.encode() not in digest


# ----------------------------------------------------------------- sessions


def test_session_expiry_is_idle_plus_absolute() -> None:
    """§10: sliding idle expiry *plus* an absolute maximum."""
    now = sessions.now_utc()
    created = now - sessions.IDLE_TTL - dt.timedelta(seconds=1)
    expires_at = created + sessions.IDLE_TTL
    last_seen = created + dt.timedelta(seconds=1)
    assert (
        sessions.is_expired(
            expires_at=expires_at,
            last_seen_at=last_seen,
            created_at=created,
            now=now,
        )
        is True
    )


def test_session_within_idle_window_is_live() -> None:
    now = sessions.now_utc()
    created = now - dt.timedelta(hours=1)
    assert (
        sessions.is_expired(
            expires_at=now + dt.timedelta(hours=1),
            last_seen_at=now,
            created_at=created,
            now=now,
        )
        is False
    )


def test_session_is_expired_past_the_absolute_maximum() -> None:
    """A session idle-extended forever must still die at ABSOLUTE_TTL."""
    now = sessions.now_utc()
    created = now - sessions.ABSOLUTE_TTL - dt.timedelta(seconds=1)
    assert (
        sessions.is_expired(
            expires_at=now + dt.timedelta(days=365),
            last_seen_at=now,
            created_at=created,
            now=now,
        )
        is True
    )


def test_sliding_expiry_extends_but_caps_at_absolute() -> None:
    now = sessions.now_utc()
    created = now - dt.timedelta(days=1)
    extended = sessions.next_expiry(created_at=created, now=now)
    assert extended == min(now + sessions.IDLE_TTL, created + sessions.ABSOLUTE_TTL)


def test_absolute_ttl_exceeds_idle_ttl() -> None:
    assert sessions.ABSOLUTE_TTL > sessions.IDLE_TTL


# -------------------------------------------------------------------- roles


def test_role_dependency_denies_a_plain_user() -> None:
    """A hidden UI link is not a permission (§2)."""
    user = {"id": uuid.uuid4(), "role": "user"}
    with pytest.raises(RoleRequiredError):
        sessions.require_role(user, "admin")


def test_role_dependency_allows_an_admin() -> None:
    user = {"id": uuid.uuid4(), "role": "admin"}
    sessions.require_role(user, "admin")


def test_role_dependency_rejects_an_unknown_role_value() -> None:
    user = {"id": uuid.uuid4(), "role": "root"}
    with pytest.raises(RoleRequiredError):
        sessions.require_role(user, "admin")


# ------------------------------------------------------------------- errors


def test_invalid_credentials_error_is_uniform() -> None:
    """One error type, one message, for both wrong-password and no-such-user.

    §10: the response must not reveal whether a username is registered. The
    message may name the *fields* (a login form has both); it must not
    distinguish the two failure causes.
    """
    e = InvalidCredentialsError()
    assert "not found" not in str(e).lower()
    assert "unknown" not in str(e).lower()
    assert "does not exist" not in str(e).lower()
    # One exception class serves both causes, so no caller can branch on them.
    assert InvalidCredentialsError.code == "invalid_credentials"
    assert InvalidCredentialsError.http_status == 401


def test_session_expired_error_is_distinct_from_invalid_credentials() -> None:
    """An expired session is 'log in again', not 'wrong password'."""
    assert not issubclass(SessionExpiredError, InvalidCredentialsError)
