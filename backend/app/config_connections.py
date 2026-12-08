"""Instance settings for outside accounts (ADR-0118, ADR-0128).

One job: the public address a provider returns the browser to, and the
instance's Spotify app, as the *environment's* form of them. A typed model mixin
keeps these fields on `Settings`, so they still resolve from the environment.

Whether Connect is offered, and where the provider returns to, are not decided
here: they belong to the object in force, which may come from the database
(`app.services.instance_app`). `origin_only` is the address rule both homes
share.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from pydantic import BaseModel, Field, SecretStr, field_validator


def origin_only(value: str | None) -> str | None:
    """An origin only: http(s), a host, no path (the callback path is added).

    One rule for two homes: the environment (`PUBLIC_BASE_URL`) and the
    instance's stored credentials (ADR-0128) both name the address a provider
    sends the browser back to, and neither may carry a path.
    """
    if value is None or not value.strip():
        return None
    parts = urlsplit(value.strip())
    if parts.scheme not in ("http", "https") or not parts.netloc or parts.path.strip("/"):
        raise ValueError("PUBLIC_BASE_URL must be an address like https://tea.example.com")
    if parts.query or parts.fragment:
        raise ValueError("PUBLIC_BASE_URL must not carry a query or fragment")
    return f"{parts.scheme}://{parts.netloc}"


class ConnectedAccountsConfig(BaseModel):
    """The instance-level configuration needed to offer a Connect flow.

    The environment form of what `instance_secrets` can also hold; the stored
    row wins when it exists (ADR-0128).
    """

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
        return origin_only(value)
