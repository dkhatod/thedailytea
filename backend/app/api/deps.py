"""Request dependencies shared by routers."""

from __future__ import annotations

from collections.abc import AsyncIterator
from urllib.parse import urlsplit

from fastapi import Cookie, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.auth.errors import AuthError, OriginMismatchError, SessionRevokedError
from app.core.auth.service import AuthenticatedUser, verify_session

SESSION_COOKIE = "tdt_session"


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """One session per request. Routes commit explicitly; leaving uncommitted
    work behind rolls it back when the session closes."""
    async with request.app.state.session_factory() as session:
        yield session


def client_address(request: Request) -> str:
    """The caller's address, for throttling.

    FastAPI is internal-only (AGENTS.md), so the one caller is the SvelteKit
    proxy, which appends the real address to `X-Forwarded-For`. The last entry
    is the one our own proxy wrote; earlier ones are client-supplied.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        last = forwarded.split(",")[-1].strip()
        if last:
            return last
    return request.client.host if request.client else "unknown"


_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


async def require_user(
    session: AsyncSession = Depends(get_session),
    token: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> AuthenticatedUser:
    """The caller behind the session cookie; 401 when absent or invalid.

    Shared by every authenticated router: it is the one place a request becomes
    a user, so no route can invent its own idea of who is asking.
    """
    if token is None:
        raise AuthError("authentication required")
    return await verify_session(session, token)


def require_same_origin(request: Request) -> None:
    """Refuse a state-changing request from an origin we do not accept (§1 CSRF).

    This backs up `SameSite=Lax` and the SvelteKit check. Rules:

    - With `ALLOWED_ORIGINS` set, `Origin` must be in the list.
    - Without it, only development is open: a missing `Origin` passes, and a
      present one must match the host the browser used. Anywhere else the
      request fails closed, so an operator who forgets the setting gets a 403
      and not a silent hole.
    """
    if request.method in _SAFE_METHODS:
        return
    settings = get_settings(request)
    origin = request.headers.get("origin")
    allowed = settings.origin_list
    if allowed:
        if origin is None or origin.rstrip("/") not in allowed:
            raise OriginMismatchError()
        return
    if settings.environment != "development":
        raise OriginMismatchError()
    if origin is None:
        return
    host = request.headers.get("x-forwarded-host") or request.headers.get("host")
    if urlsplit(origin).netloc != host:
        raise OriginMismatchError()


async def current_user(
    session: AsyncSession = Depends(get_session),
    token: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> AuthenticatedUser:
    """The user behind the `tdt_session` cookie, or 401.

    Every authenticated route depends on this. `verify_session` slides the
    idle expiry, so the touch is committed here, before the route's own work.
    Shared with TASK-DK0003's edition routes: one dependency, not two.
    """
    if not token:
        raise SessionRevokedError("not signed in")
    user = await verify_session(session, token)
    await session.commit()
    return user
