"""Instance settings for outside accounts (ADR-0118).

One job: the public address a provider returns the browser to, and the
instance's Spotify app. A typed model mixin keeps these fields on `Settings`,
so they still resolve from the environment, while the rules that govern them
live together here.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from pydantic import BaseModel, Field, SecretStr, field_validator


class ConnectedAccountsConfig(BaseModel):
    """The instance-level configuration needed to offer a Connect flow."""

    # --- Connected accounts (ADR-0118, docs/connect-spotify.md) -------------
    public_base_url: str | None = Field(
        default=None,
        description=(
            "The address users reach the app on, for example https://tea.example.com, "
            "or http://127.0.0.1:5173 in development. A provider's sign-in sends the "
            "browser back to this address plus /connect/<provider>/callback."
        ),
    )
    spotify_client_id: str | None = Field(
        default=None,
        description=(
            "Client ID of the instance's Spotify app. With the secret and "
            "PUBLIC_BASE_URL set, users can Connect Spotify; unset, it is not offered."
        ),
    )
    spotify_client_secret: SecretStr | None = Field(
        default=None,
        description="Client secret of the instance's Spotify app. A password: never log it.",
    )

    @field_validator("public_base_url")
    @classmethod
    def _public_base_url_is_an_origin(cls, value: str | None) -> str | None:
        """An origin only: http(s), a host, no path (the callback path is added)."""
        if value is None or not value.strip():
            return None
        parts = urlsplit(value.strip())
        if parts.scheme not in ("http", "https") or not parts.netloc or parts.path.strip("/"):
            raise ValueError("PUBLIC_BASE_URL must be an address like https://tea.example.com")
        if parts.query or parts.fragment:
            raise ValueError("PUBLIC_BASE_URL must not carry a query or fragment")
        return f"{parts.scheme}://{parts.netloc}"

    @property
    def spotify_configured(self) -> bool:
        """Whether users can Connect Spotify: the app's credentials and our address are set."""
        return bool(
            self.spotify_client_id
            and self.spotify_client_secret
            and self.spotify_client_secret.get_secret_value()
            and self.public_base_url
        )

    def connection_redirect_uri(self, provider: str) -> str:
        """Where a provider sends the browser back to after sign-in.

        Must match, character for character, an address registered on the
        provider's app (docs/connect-spotify.md).
        """
        base = (self.public_base_url or "").rstrip("/")
        return f"{base}/connect/{provider}/callback"
