"""Operator commands that write instance state (ADR-0128).

The instance's connected-account app is a credential, so it is written by an
operator with shell access to the deployment, not by an HTTP route: there is no
admin role in this product yet, and a settings page for a client secret is a
bigger surface than the value is worth.

Run it inside the deployment, where `SECRETS_KEY` already lives:

    uv run python -m app.ops spotify-app set
    uv run python -m app.ops spotify-app show
    uv run python -m app.ops spotify-app clear

In Docker:

    docker compose exec api python -m app.ops spotify-app set

`set` asks for the client secret on the terminal and never takes it as an
argument, so it does not land in a shell history, a process list, or a compose
file. The stored value wins over the environment; `clear` hands the decision
back to the environment.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import sys
from collections.abc import Sequence

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.config import Settings, load_settings
from app.db import create_async_engine_from_settings
from app.services import instance_app


def _session_factory(
    settings: Settings,
) -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    engine = create_async_engine_from_settings(settings)
    return engine, async_sessionmaker(engine, expire_on_commit=False)


def _argparser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.ops", description=__doc__.split("\n")[0])
    app_parser = parser.add_subparsers(dest="command", required=True)
    spotify = app_parser.add_parser(
        "spotify-app", help="the instance's Spotify app: the credentials Connect needs"
    )
    spotify.add_argument(
        "action",
        choices=("set", "show", "clear"),
        help="set: store them; show: what is in force; clear: forget the stored row",
    )
    spotify.add_argument(
        "--client-id",
        default=None,
        help="the Spotify app's client id (not a secret; ask when omitted)",
    )
    spotify.add_argument(
        "--public-base-url",
        default=None,
        help="the address the browser reaches the app on, e.g. http://127.0.0.1:5173",
    )
    spotify.add_argument(
        "--secret-stdin",
        action="store_true",
        help="read the client secret from stdin instead of the terminal prompt",
    )
    admin = app_parser.add_parser(
        "admin", help="who may set instance-wide credentials: grant or revoke the role"
    )
    admin.add_argument("action", choices=("grant", "revoke"))
    admin.add_argument("username", help="the account, as it signs in")
    return parser


def _ask(prompt: str) -> str:
    """A terminal prompt. Called before the event loop starts, never inside it."""
    return input(prompt).strip()


def _read_secret(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().strip()
    return getpass.getpass("Spotify client secret (not echoed): ").strip()


def _collected(args: argparse.Namespace, settings: Settings) -> dict[str, str]:
    """Everything `set` needs, read from the operator before any database work."""
    client_id = (args.client_id or _ask("Spotify client id: ")).strip()
    public_base_url = (
        args.public_base_url
        or settings.public_base_url
        or _ask("Public base URL (e.g. http://127.0.0.1:5173): ")
    ).strip()
    secret = _read_secret(args.secret_stdin)
    if not secret and settings.spotify_client_secret is not None:
        secret = settings.spotify_client_secret.get_secret_value()
    return {
        "client_id": client_id,
        "client_secret": secret,
        "public_base_url": public_base_url,
    }


def _show(app: instance_app.InstanceApp, *, source: str) -> None:
    print(f"source: {source}")
    print(f"client id: {app.client_id or '(unset)'}")
    print(f"client secret: {'set' if app.client_secret else '(unset)'}")
    print(f"public base URL: {app.public_base_url or '(unset)'}")
    print(f"connect offered: {'yes' if app.configured else 'no'}")
    if app.configured:
        print(f"redirect URI for the Spotify app: {app.redirect_uri(instance_app.SPOTIFY)}")


async def _spotify_app(
    args: argparse.Namespace, settings: Settings, collected: dict[str, str]
) -> int:
    engine, factory = _session_factory(settings)
    try:
        async with factory() as session:
            stored = await instance_app.load_stored(session, settings)
            if args.action == "show":
                app = stored if stored is not None else instance_app.from_settings(settings)
                _show(app, source="database" if stored is not None else "environment")
                return 0
            if args.action == "clear":
                removed = await instance_app.clear(session)
                await session.commit()
                print("cleared: the environment decides again" if removed else "nothing stored")
                return 0
            app = await instance_app.save(
                session,
                actor_id=None,
                settings=settings,
                **collected,
            )
            await session.commit()
            print("stored, encrypted with SECRETS_KEY:")
            _show(app, source="database")
            return 0
    finally:
        await engine.dispose()


async def _admin(args: argparse.Namespace, settings: Settings) -> int:
    """Grant or revoke the admin role (§2 roles).

    The first admin has to come from somewhere: a deployment whose readers all
    sign up as `user` cannot open the Connect settings in the app. One command
    from inside the deployment is that door — and the only one, because the role
    is not self-grantable over HTTP.
    """
    from app.core.auth.service import set_role

    engine, factory = _session_factory(settings)
    try:
        async with factory() as session:
            row = await session.execute(
                text("SELECT id, role, disabled_at FROM users WHERE username = :u"),
                {"u": args.username},
            )
            found = row.mappings().first()
            if found is None:
                print(f"no such account: {args.username}")
                return 1
            if found["disabled_at"] is not None:
                print(f"{args.username} is disabled; enable it first")
                return 1
            role = "admin" if args.action == "grant" else "user"
            await set_role(session, user_id=found["id"], role=role)
            await session.commit()
            print(f"{args.username}: role {found['role']} -> {role}")
            if role == "admin":
                print("Sign in again, then set the app on the Spotify card in My Sources.")
            return 0
    finally:
        await engine.dispose()


def main(argv: Sequence[str] | None = None) -> int:
    args = _argparser().parse_args(argv)
    settings = load_settings()
    if args.command == "spotify-app":
        collected = _collected(args, settings) if args.action == "set" else {}
        return asyncio.run(_spotify_app(args, settings, collected))
    if args.command == "admin":
        return asyncio.run(_admin(args, settings))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
