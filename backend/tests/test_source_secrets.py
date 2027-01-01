"""Source secrets at rest (docs/plugins.md). Pure; no database."""

from __future__ import annotations

import pytest

from app.core.source_secrets import SecretsUnreadableError, decrypt_secrets, encrypt_secrets

KEY = "k" * 48


def test_round_trip() -> None:
    token = encrypt_secrets({"token": "s3cret", "password": "pw"}, key=KEY)
    assert token is not None
    assert decrypt_secrets(token, key=KEY) == {"token": "s3cret", "password": "pw"}


def test_ciphertext_does_not_contain_the_plaintext() -> None:
    token = encrypt_secrets({"token": "s3cret-value"}, key=KEY)
    assert token is not None
    assert b"s3cret-value" not in token and b"token" not in token


def test_nothing_to_store_is_none_and_reads_back_empty() -> None:
    assert encrypt_secrets({}, key=KEY) is None
    assert decrypt_secrets(None, key=KEY) == {}


def test_a_different_key_cannot_read_them() -> None:
    token = encrypt_secrets({"token": "s3cret"}, key=KEY)
    with pytest.raises(SecretsUnreadableError):
        decrypt_secrets(token, key="x" * 48)


def test_damaged_ciphertext_is_unreadable() -> None:
    with pytest.raises(SecretsUnreadableError):
        decrypt_secrets(b"not a fernet token", key=KEY)
