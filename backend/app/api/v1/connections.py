"""Connected account routes (ADR-0111, docs/auth-and-api.md §4).

- `GET /v1/connections/providers` — which providers this instance can connect.
- `GET /v1/connections` — the user's connections (never their tokens).
- `POST /v1/connections/{provider}/start` — begin a sign-in; answers the
  provider page to send the browser to.
- `POST /v1/connections/{provider}/callback` — finish it from the provider's
  redirect. Called by SvelteKit with the user's session cookie.
- `POST /v1/connections/{id}/disconnect` — forget the stored tokens.
"""

from __future__ import annotations

import datetime as dt
import uuid

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_session, get_settings, require_same_origin
from app.config import Settings
from app.core.auth.service import AuthenticatedUser
from app.core.connections import (
    PROVIDERS,
    SPOTIFY,
    ProviderApp,
    ProviderNotConfiguredError,
    ensure_provider,
)
from app.services.connections import (
    Connection,
    complete_sign_in,
    disconnect,
    list_connections,
    start_sign_in,
)

router = APIRouter(prefix="/v1", tags=["connections"], dependencies=[Depends(require_same_origin)])


class ProviderOut(BaseModel):
    provider: str
    # False when the instance has not set the provider's credentials: Connect is not offered.
    configured: bool


class ConnectionOut(BaseModel):
    id: uuid.UUID
    provider: str
    display_name: str
    # connected | needs_reconnect
    status: str
    scopes: list[str]
    connected_at: dt.datetime


class StartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # A path on this site to return to afterwards; anything else becomes /sources.
    return_to: str | None = Field(default=None, max_length=512)


class StartResponse(BaseModel):
    authorize_url: str


class CallbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: str = Field(min_length=1, max_length=256)
    # Absent when the provider reports an error (the user pressed Cancel).
    code: str | None = Field(default=None, max_length=2048)
    error: str | None = Field(default=None, max_length=200)


class CallbackResponse(BaseModel):
    connection: ConnectionOut
    return_to: str


def _out(connection: Connection) -> ConnectionOut:
    return ConnectionOut(
        id=connection.id,
        provider=connection.provider,
        display_name=connection.display_name,
        status=connection.status,
        scopes=connection.scopes,
        connected_at=connection.created_at,
    )


def _app(provider: str, settings: Settings) -> ProviderApp:
    """The instance's app at `provider`, or an error that says Connect is not offered."""
    ensure_provider(provider)
    if provider == SPOTIFY and settings.spotify_configured:
        secret = settings.spotify_client_secret
        return ProviderApp(
            client_id=settings.spotify_client_id or "",
            client_secret=secret.get_secret_value() if secret else "",
            redirect_uri=settings.connection_redirect_uri(provider),
        )
    raise ProviderNotConfiguredError(f"{provider} is not set up on this instance")


@router.get("/connections/providers", response_model=list[ProviderOut])
async def get_providers(
    user: AuthenticatedUser = Depends(current_user),
    settings: Settings = Depends(get_settings),
) -> list[ProviderOut]:
    return [
        ProviderOut(provider=name, configured=name == SPOTIFY and settings.spotify_configured)
        for name in PROVIDERS
    ]


@router.get("/connections", response_model=list[ConnectionOut])
async def get_connections(
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> list[ConnectionOut]:
    return [_out(c) for c in await list_connections(session, user_id=user.id)]


@router.post("/connections/{provider}/start", response_model=StartResponse)
async def post_start(
    provider: str,
    body: StartRequest,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> StartResponse:
    url = await start_sign_in(
        session,
        user_id=user.id,
        provider=provider,
        app=_app(provider, settings),
        secrets_key=settings.secrets_key.get_secret_value(),
        return_to=body.return_to,
    )
    await session.commit()
    return StartResponse(authorize_url=url)


@router.post("/connections/{provider}/callback", response_model=CallbackResponse)
async def post_callback(
    provider: str,
    body: CallbackRequest,
    request: Request,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> CallbackResponse:
    async with request.app.state.provider_http_factory() as http:
        connection, return_to = await complete_sign_in(
            session,
            user_id=user.id,
            provider=provider,
            app=_app(provider, settings),
            secrets_key=settings.secrets_key.get_secret_value(),
            http=http,
            code=body.code,
            state=body.state,
            error=body.error,
        )
    await session.commit()
    return CallbackResponse(connection=_out(connection), return_to=return_to)


@router.post("/connections/{connection_id}/disconnect", response_model=ConnectionOut)
async def post_disconnect(
    connection_id: uuid.UUID,
    user: AuthenticatedUser = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> ConnectionOut:
    connection = await disconnect(session, user_id=user.id, connection_id=connection_id)
    await session.commit()
    return _out(connection)
