"""The `[auth]` table of a manifest (docs/plugins.md).

One job: name the outside account a plugin asks the host to sign it in with.
The parser owns the rest of the manifest; this validator returns one typed
provider name or raises the shared `ManifestError`.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.plugins.errors import ManifestError

# Outside accounts a plugin may ask the host for a token from (docs/plugins.md).
_VALID_AUTH_PROVIDERS = ("spotify",)


def read_auth_provider(raw: Mapping[str, Any]) -> str | None:
    """The declared provider, or `None` when the plugin needs no login."""
    if "auth" not in raw:
        return None
    auth = raw["auth"]
    provider = auth.get("provider") if isinstance(auth, dict) else None
    if not isinstance(auth, dict) or set(auth) != {"provider"}:
        raise ManifestError("unknown_field", "auth must be a table with only 'provider'")
    if provider not in _VALID_AUTH_PROVIDERS:
        raise ManifestError(
            "bad_auth", f"auth provider {provider!r} is not one of {_VALID_AUTH_PROVIDERS}"
        )
    return provider
