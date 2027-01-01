"""Typed, secret-safe validation for SECRETS_KEY."""

from __future__ import annotations

from app.config_profiles import ConfigRefused

MIN_SECRETS_KEY_BYTES = 32
PLACEHOLDER_PREFIXES = ("change_me", "changeme", "replace_me", "your-secret")


class SecretsKeyTooShort(ConfigRefused):
    """SECRETS_KEY is present but shorter than the minimum safe length."""

    def __init__(self, message: str) -> None:
        super().__init__("secrets_key_too_short", message)


class SecretsKeyPlaceholder(ConfigRefused):
    """SECRETS_KEY still carries the template placeholder value."""

    def __init__(self) -> None:
        super().__init__(
            "secrets_key_placeholder",
            "SECRETS_KEY is still the template placeholder; generate a real key before production",
        )


def validate_secrets_key(raw: str, *, production: bool) -> None:
    length = len(raw.encode())
    if length < MIN_SECRETS_KEY_BYTES:
        hint = "python -c 'import secrets; print(secrets.token_urlsafe(48))'"
        raise SecretsKeyTooShort(
            f"SECRETS_KEY must be at least {MIN_SECRETS_KEY_BYTES} bytes, got {length}. "
            f"Generate one with: {hint}"
        )
    stripped = raw.strip().casefold()
    if production and any(stripped.startswith(prefix) for prefix in PLACEHOLDER_PREFIXES):
        raise SecretsKeyPlaceholder()
