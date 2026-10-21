"""Source secrets at rest (docs/plugins.md §4, docs/adr/0014).

A source's secret fields are one JSON object, encrypted with Fernet
(AES-128-CBC + HMAC-SHA256, from `cryptography`; we write no cryptography)
into `sources.secrets_encrypted`. The key comes from `SECRETS_KEY`, which is
at least 32 random bytes (`app.config`); SHA-256 turns it into the 32 bytes
Fernet takes.

Nothing here logs. A value leaves this module only to be stored encrypted, or
to be handed to the plugin that declared it.
"""

from __future__ import annotations

import base64
import hashlib
import json

from cryptography.fernet import Fernet, InvalidToken

from app.core.errors import AppError


class SecretsUnreadableError(AppError):
    """Stored secrets do not decrypt: `SECRETS_KEY` changed or the row is damaged."""

    code = "secrets_unreadable"
    http_status = 500

    def __init__(self) -> None:
        super().__init__("stored secrets cannot be read")


def _fernet(key: str) -> Fernet:
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(key.encode()).digest()))


def encrypt_secrets(values: dict[str, str], *, key: str) -> bytes | None:
    """The encrypted form of `values`; `None` when there is nothing to store."""
    if not values:
        return None
    return _fernet(key).encrypt(json.dumps(values, sort_keys=True).encode())


def decrypt_secrets(token: bytes | None, *, key: str) -> dict[str, str]:
    """The stored secrets; `{}` when none are stored."""
    if token is None:
        return {}
    try:
        values = json.loads(_fernet(key).decrypt(bytes(token)))
    except (InvalidToken, ValueError) as e:
        raise SecretsUnreadableError() from e
    if not isinstance(values, dict):
        raise SecretsUnreadableError()
    return {str(k): str(v) for k, v in values.items()}
