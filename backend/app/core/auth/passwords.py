"""Password hashing and policy (docs/auth-and-api.md §1).

Argon2id via `argon2-cffi` — the reference binding. We write no cryptography.

The hasher is a module-level singleton because `PasswordHasher` is stateless
and building it per call would re-read parameters each time. Parameters come
from the library defaults (time_cost=3, memory_cost=64 MiB, parallelism=4),
which clear the OWASP Argon2id floor. They are encoded into each hash string,
so raising them later does not invalidate stored hashes.
"""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.auth.errors import PasswordPolicyError

# §1: "minimum length 12, no composition rules". The upper bound is not in the
# docs; it exists so that a huge body cannot be turned into a CPU/memory DoS
# against Argon2. 1024 is far above any real passphrase.
MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 1024

_hasher = PasswordHasher()


def validate_password(password: str) -> None:
    """Raise `PasswordPolicyError` unless `password` satisfies §1.

    No composition rules: length is the only requirement. This is the current
    NIST guidance — mandated symbol classes push users toward predictable
    substitutions without adding entropy.
    """
    if not isinstance(password, str):
        raise PasswordPolicyError("password must be a string")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordPolicyError(
            f"password must be at least {MIN_PASSWORD_LENGTH} characters"
        )
    if len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordPolicyError(
            f"password must be at most {MAX_PASSWORD_LENGTH} characters"
        )


def hash_password(password: str) -> str:
    """Return an Argon2id hash string, parameters included."""
    return _hasher.hash(password)


def verify_password(stored_hash: str, password: str) -> bool:
    """Return True when `password` matches `stored_hash`.

    Every failure is `False`, never an exception. A malformed or truncated
    hash in the database is a failed login, not a 500: the alternative turns
    one corrupt row into an unauthenticated crash of the login route.
    """
    if not isinstance(stored_hash, str) or not isinstance(password, str):
        return False
    try:
        return _hasher.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(stored_hash: str) -> bool:
    """True when `stored_hash` used weaker parameters than the current ones.

    Used to upgrade a hash transparently on the next successful login.
    """
    try:
        return _hasher.check_needs_rehash(stored_hash)
    except InvalidHashError:
        return True
