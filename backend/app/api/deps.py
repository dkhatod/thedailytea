"""Request dependencies shared by routers."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
from collections.abc import AsyncIterator
from urllib.parse import urlsplit

from fastapi import Cookie, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.auth.errors import AuthError, OriginMismatchError, SessionRevokedError
from app.core.auth.service import AuthenticatedUser, verify_session

SESSION_COOKIE = "tdt_session"


def session_write_token(request: Request, domain: bytes) -> str:
    """Bind a write token to the verified session and its preference domain."""
    cookie = request.cookies[SESSION_COOKIE]
    key = request.app.state.settings.secrets_key.get_secret_value().encode("utf-8")
    return hmac.new(key, domain + b"\0" + cookie.encode("utf-8"), hashlib.sha256).hexdigest()


def _schedule_touch(request: Request, user: AuthenticatedUser) -> None:
    """Run the session touch after the request is verified, off the request path.

    The task gets its own connection from the pool, so it never holds the
    request's session open; the app keeps it alive until it finishes.
    Suppressed entirely when the touch is still within its cooldown.
    """
    if user.session_id is None or user.created_at is None:
        return
    if not request.app.state.session_toucher.due(user.session_id):
        return
    task = asyncio.create_task(
        request.app.state.session_toucher.touch(
            request.app.state.session_factory,
            session_id=user.session_id,
            created_at=user.created_at,
        )
    )
    tasks: set[asyncio.Task] = request.app.state.background_tasks
    tasks.add(task)
    task.add_done_callback(tasks.discard)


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
    request: Request,
    session: AsyncSession = Depends(get_session),
    token: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> AuthenticatedUser:
    """The user behind the `tdt_session` cookie, or 401.

    Every authenticated route depends on this. The idle-expiry touch runs as
    a fire-and-forget background task (own connection, per-session cooldown),
    so the request path pays only for the auth lookup — that `UPDATE` +
    `commit` used to sit here and cost a cloud round-trip per request
    (TASK-DK0064). Shared with TASK-DK0003's edition routes: one dependency,
    not two.
    """
    if not token:
        raise SessionRevokedError("not signed in")
    user = await verify_session(session, token)
    _schedule_touch(request, user)
    return user
