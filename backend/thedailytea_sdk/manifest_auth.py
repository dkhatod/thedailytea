"""The `[auth]` table of a manifest (docs/plugins.md).

One job: name the outside account a plugin asks the host to sign it in with,
plus optional human metadata for the generic connect surface.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from thedailytea_sdk.errors import ManifestError

_VALID_AUTH_PROVIDERS = ("spotify",)
_KNOWN_AUTH_FIELDS = frozenset({"provider", "label", "benefit", "help"})


@dataclass(frozen=True)
class AuthDeclaration:
    provider: str
    label: str | None = None
    benefit: str | None = None
    help: str | None = None


def _text(auth: Mapping[str, Any], key: str) -> str | None:
    value = auth.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise ManifestError("bad_auth", f"auth.{key} must be non-empty text up to 500 characters")
    if any(ord(char) < 32 for char in value):
        raise ManifestError("bad_auth", f"auth.{key} must be single-line text")
    return value.strip()


def read_auth(raw: Mapping[str, Any]) -> AuthDeclaration | None:
    """The declared auth provider and optional metadata, or `None` for no login."""
    if "auth" not in raw:
        return None
    auth = raw["auth"]
    if not isinstance(auth, dict) or not set(auth) <= _KNOWN_AUTH_FIELDS or "provider" not in auth:
        raise ManifestError(
            "unknown_field", "auth must be a table with provider and optional label/benefit/help"
        )
    provider = auth.get("provider")
    if provider not in _VALID_AUTH_PROVIDERS:
        raise ManifestError(
            "bad_auth", f"auth provider {provider!r} is not one of {_VALID_AUTH_PROVIDERS}"
        )
    return AuthDeclaration(
        provider=provider,
        label=_text(auth, "label"),
        benefit=_text(auth, "benefit"),
        help=_text(auth, "help"),
    )
