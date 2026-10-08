"""Session token generation and hashing (docs/auth-and-api.md §1).

A session token is 256 bits from a CSPRNG, so it is not guessable. That is
why it takes a *fast* hash — SHA-256 — and not Argon2. A work factor exists to
make guessing expensive; here guessing is already infeasible, and paying
Argon2's ~100 ms on every authenticated request would be pure cost. Passwords
are the opposite case, and use Argon2 (§1).

Only the digest is stored (the `sessions.token_hash` column is `BYTEA`).
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

# 32 bytes = 256 bits (§1).
TOKEN_BYTES = 32


def new_session_token() -> tuple[str, bytes]:
    """Return `(raw_token, digest)`.

    The raw token goes to the client cookie and is never stored. The digest
    goes in the `sessions` row. `token_urlsafe` keeps the cookie free of
    characters that need escaping.
    """
    raw = secrets.token_urlsafe(TOKEN_BYTES)
    return raw, hash_token(raw)


def hash_token(raw_token: str) -> bytes:
    """Return the SHA-256 digest of `raw_token`, as stored."""
    return hashlib.sha256(raw_token.encode("utf-8")).digest()


def token_matches(raw_token: str, stored_digest: bytes) -> bool:
    """Constant-time comparison of a presented token against a stored digest.

    `compare_digest` rather than `==`: byte-wise equality short-circuits, and
    the time it takes leaks how much of the digest was correct.
    """
    if not isinstance(raw_token, str) or isinstance(stored_digest, str):
        return False
    return hmac.compare_digest(hash_token(raw_token), as_bytes(stored_digest))


def as_bytes(value: object) -> bytes:
    """Normalize a stored `token_hash` to `bytes`.

    The column is `BYTEA`; psycopg may hand the value back as `bytes` or as a
    `memoryview` depending on the query. Anything else is not a digest, and is
    reported as empty so a comparison against it fails.
    """
    if isinstance(value, memoryview):
        return value.tobytes()
    if isinstance(value, bytes):
        return value
    return b""
