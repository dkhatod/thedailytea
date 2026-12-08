"""The instance's outside-account app: stored encrypted, or from the environment.

ADR-0118 put the Spotify app's client id and secret in the environment, so an
operator kept a password in a host file and rebuilt a container to rotate it.
ADR-0128 gives those values a home in the database: one encrypted row in
`instance_secrets`, keyed by the same `SECRETS_KEY` and the same Fernet helpers
that protect a source's secrets (`app.core.source_secrets`).

Resolution order is one rule, applied everywhere:

1. **The stored row**, when the instance has one. It is what the operator last
   chose, and the ops command writes it.
2. **The environment**, when there is no row. A deployment that injects secrets
   at boot (a platform secret store) keeps working, and a database restored
   from another instance does not resurrect credentials it never had.

A row that will not decrypt is an error (`SecretsUnreadableError`), never a
quiet fall back to the environment: a changed `SECRETS_KEY` must be seen, not
silently downgraded to weaker configuration.

Nothing here logs. `InstanceApp.__repr__` omits the secret, so a traceback or a
debug print cannot leak it.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.config_connections import origin_only
from app.core.connections import SPOTIFY, ProviderApp
from app.core.errors import AppError
from app.core.source_secrets import decrypt_secrets, encrypt_secrets
from app.repositories import instance_secrets

#: The one object this module stores: the instance's connected-account app.
SECRET_NAME = "connected_accounts"  # noqa: S105 - a row name, not a password

_FIELD_CLIENT_ID = "client_id"
_FIELD_CLIENT_SECRET = "client_secret"  # noqa: S105 - a field name, not a password
_FIELD_BASE_URL = "public_base_url"


class InvalidInstanceAppError(AppError):
    """The values cannot be an instance app: a missing part, or a bad address."""

    code = "invalid_instance_app"
    http_status = 422

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


@dataclass(frozen=True)
class InstanceApp:
    """The instance's registered app at a provider, and where sign-in returns to.

    Empty fields mean "not set up": `configured` is the single test the routes
    and the worker both use, so they cannot disagree about whether Connect is
    offered.
    """

    client_id: str = ""
    client_secret: str = ""
    public_base_url: str = ""

    @property
    def configured(self) -> bool:
        return bool(self.client_id and self.client_secret and self.public_base_url)

    def redirect_uri(self, provider: str) -> str:
        """Must match, character for character, an address on the provider's app."""
        return f"{self.public_base_url.rstrip('/')}/connect/{provider}/callback"

    def apps(self) -> dict[str, ProviderApp]:
        """The provider apps this instance offers. Empty when it offers none."""
        if not self.configured:
            return {}
        return {
            SPOTIFY: ProviderApp(
                client_id=self.client_id,
                client_secret=self.client_secret,
                redirect_uri=self.redirect_uri(SPOTIFY),
            )
        }

    def __repr__(self) -> str:  # never print the secret, even by accident
        return (
            f"InstanceApp(client_id={self.client_id!r},"
            f" public_base_url={self.public_base_url!r},"
            f" secret={'set' if self.client_secret else 'unset'})"
        )


def masked_client_id(client_id: str) -> str | None:
    """Enough of an id to recognise it, never enough to use it.

    A client id is an identifier rather than a password, but the whole value is
    still the instance's to give: a card shows four characters either side.
    """
    if not client_id:
        return None
    if len(client_id) <= 6:
        return "•" * len(client_id)
    return f"{client_id[:4]}…{client_id[-4:]}"


def from_settings(settings: Settings) -> InstanceApp:
    """The environment's values, as an app. Unset parts stay empty."""
    secret = settings.spotify_client_secret
    return InstanceApp(
        client_id=(settings.spotify_client_id or "").strip(),
        client_secret=secret.get_secret_value().strip() if secret else "",
        public_base_url=(settings.public_base_url or "").strip(),
    )


def _from_values(values: dict[str, str]) -> InstanceApp:
    """The stored shape, validated. A stored row is trusted only after this."""
    return InstanceApp(
        client_id=values.get(_FIELD_CLIENT_ID, "").strip(),
        client_secret=values.get(_FIELD_CLIENT_SECRET, "").strip(),
        public_base_url=values.get(_FIELD_BASE_URL, "").strip(),
    )


async def load_stored(session: AsyncSession, settings: Settings) -> InstanceApp | None:
    """The stored app, or `None` when the instance has no row.

    The caller that shows the operator what is in force needs to know which home
    answered; `load` is the same read with the environment as the fallback.
    """
    token = await instance_secrets.get_secret(session, SECRET_NAME)
    if token is None:
        return None
    return _from_values(decrypt_secrets(token, key=settings.secrets_key.get_secret_value()))


async def load(session: AsyncSession, settings: Settings) -> InstanceApp:
    """The app in force: the stored row if there is one, else the environment.

    Read on every request that needs it. One indexed row is cheaper than a
    cached value that disagrees with the database after a rotation.
    """
    stored = await load_stored(session, settings)
    return stored if stored is not None else from_settings(settings)


async def save(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID | None,
    client_id: str,
    client_secret: str,
    public_base_url: str,
    settings: Settings,
) -> InstanceApp:
    """Store the app, encrypted. The caller commits.

    Every part is required: a row that cannot offer Connect is not worth
    storing, and a half-written app is the failure this validation prevents.
    """
    app = InstanceApp(
        client_id=client_id.strip(),
        client_secret=client_secret.strip(),
        public_base_url=_checked_base_url(public_base_url),
    )
    if not app.client_id or not app.client_secret:
        raise InvalidInstanceAppError("the client id and client secret are both required")
    payload = encrypt_secrets(
        {
            _FIELD_CLIENT_ID: app.client_id,
            _FIELD_CLIENT_SECRET: app.client_secret,
            _FIELD_BASE_URL: app.public_base_url,
        },
        key=settings.secrets_key.get_secret_value(),
    )
    assert payload is not None  # noqa: S101 - all three fields are non-empty here
    await instance_secrets.put_secret(
        session, name=SECRET_NAME, payload=payload, updated_by=actor_id
    )
    return app


async def clear(session: AsyncSession) -> bool:
    """Forget the stored app; the environment, if set, is in force again."""
    return await instance_secrets.delete_secret(session, SECRET_NAME)


def _checked_base_url(value: str) -> str:
    try:
        base = origin_only(value)
    except ValueError as e:
        raise InvalidInstanceAppError(str(e)) from e
    if base is None:
        raise InvalidInstanceAppError("the public base URL is required")
    return base


async def load_provider_apps(
    session_factory: async_sessionmaker[AsyncSession], settings: Settings
) -> dict[str, ProviderApp]:
    """The provider apps in force, for a caller that holds a session factory.

    The worker's token step needs a mapping before each job; this reads the row
    one time per call so a rotation lands on the next job instead of the next
    deploy (ADR-0128).
    """
    async with session_factory() as session:
        return (await load(session, settings)).apps()
