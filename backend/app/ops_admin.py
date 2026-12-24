from __future__ import annotations

import argparse
import sys
from collections.abc import Callable

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.config import Settings

SessionFactory = Callable[[Settings], tuple[AsyncEngine, async_sessionmaker[AsyncSession]]]


async def admin_command(
    args: argparse.Namespace, settings: Settings, session_factory: SessionFactory
) -> int:
    from app.core.auth.service import set_role

    engine, factory = session_factory(settings)
    try:
        async with factory() as session:
            row = await session.execute(
                text("SELECT id, role, disabled_at FROM users WHERE username = :u"),
                {"u": args.username},
            )
            found = row.mappings().first()
            if found is None:
                sys.stdout.write(f"no such account: {args.username}\n")
                return 1
            if found["disabled_at"] is not None:
                sys.stdout.write(f"{args.username} is disabled; enable it first\n")
                return 1
            role = "admin" if args.action == "grant" else "user"
            await set_role(session, user_id=found["id"], role=role)
            await session.commit()
            sys.stdout.write(f"{args.username}: role {found['role']} -> {role}\n")
            if role == "admin":
                sys.stdout.write(
                    "Sign in again, then set the app on the Spotify card in My Sources.\n"
                )
            return 0
    finally:
        await engine.dispose()
