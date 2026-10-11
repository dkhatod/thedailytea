"""Request dependencies shared by routers."""

from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings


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
