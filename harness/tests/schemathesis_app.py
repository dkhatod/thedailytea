"""Schemathesis target for the nightly contract fuzz (`.github/workflows/nightly.yml`).

Three separate processes, by design — the spike proved the async engine
binds to the event loop that created it, so a cookie minted in-process
poisons the engine Schemathesis then drives in its own loop:

1. ``provision`` creates a scratch database on the ``TEST_DATABASE_URL``
   server, migrates it to head (reusing ``tests.db_server``), and prints
   its URL for the caller to capture into ``SCHEMATHESIS_DATABASE_URL``.
2. ``mint`` signs up a disposable user through a real ``POST /v1/signup``
   against that database and writes the session cookie to a file.
3. ``schemathesis run --app harness.tests.schemathesis_app:app_wrapper``
   imports this module afresh: ``app_wrapper`` is the real FastAPI app
   on the scratch database behind a cookie-injecting ASGI wrapper.

Usage (repo root)::
    url=$(uv run python -m harness.tests.schemathesis_app provision)
    SCHEMATHESIS_DATABASE_URL=$url uv run python -m harness.tests.schemathesis_app mint
    SCHEMATHESIS_DATABASE_URL=$url uv run schemathesis run ./openapi.json \\
        --app harness.tests.schemathesis_app:app_wrapper ...
"""

from __future__ import annotations

import argparse
import asyncio
import os
import uuid
from collections.abc import Awaitable, Callable, MutableMapping
from http.cookies import SimpleCookie
from pathlib import Path
from typing import Any

import httpx
from pydantic import PostgresDsn, SecretStr
from sqlalchemy.engine import URL, make_url

from app.api.deps import SESSION_COOKIE
from app.config import Settings
from app.db import to_sync_url
from app.main import create_app


def _db_server() -> Any:
    """`backend/tests/db_server.py`, imported lazily and by its plain name.

    Under pytest the top-level `tests` package is `harness/tests`, which
    shadows `backend/tests` in `sys.modules`; the provision/mint/drop CLI
    processes are not pytest, so there `tests.db_server` is the backend
    test-support module (the editable install puts `backend/` on
    `sys.path`). Lazy import keeps this module importable in both worlds:
    the schemathesis `--app` import must never fail on test-support code.
    """
    import importlib

    return importlib.import_module("tests.db_server")


#: Env var carrying the scratch database URL between the three processes.
DATABASE_ENV = "SCHEMATHESIS_DATABASE_URL"
#: Env var naming the database provision creates (pid-suffixed when unset).
NAME_ENV = "SCHEMATHESIS_DB_NAME"
#: Env var naming the file mint writes the cookie header to.
COOKIE_FILE_ENV = "SCHEMATHESIS_COOKIE_FILE"
#: Env var carrying the cookie header directly (unit tests, ad-hoc runs).
COOKIE_ENV = "SCHEMATHESIS_COOKIE"

#: Port-1 dead URL when nothing is configured: building the app needs routes,
#: not a connection (the same trick as `backend/app/export_openapi.py`).
DEAD_URL = "postgresql://user:pass@localhost:1/nodb"

#: The disposable fuzz user signs up once per nightly. Length is the only
#: password rule (§1); this is a scratch-database credential, never a
#: login anyone may use elsewhere.
_MINT_PASSWORD = "schemathesis-nightly-password"  # noqa: S105 - disposable scratch credential

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
AsgiApp = Callable[[Scope, Receive, Send], Awaitable[None]]


def schemathesis_settings(database_url: str) -> Settings:
    """Explicit settings for the fuzz target: no `.env`, no ambient surprises.

    Development environment (missing `Origin` passes the same-origin check,
    cookies need no `Secure`), throttles raised so fuzzed signups/logins
    cannot lock the lane out, and the database stated by the caller.
    """
    return Settings(
        database_url=PostgresDsn(database_url),
        database_direct_url=PostgresDsn(database_url),
        test_database_url=None,
        secrets_key=SecretStr("k" * 32),
        environment="development",
        allowed_origins="",
        signup_attempts_per_hour=1000,
        login_attempts_per_ip_per_hour=1000,
        login_attempts_per_user_per_hour=1000,
    )


class CookieInjector:
    """ASGI wrapper: every HTTP scope carries the minted session cookie.

    Schemathesis generates requests from the OpenAPI document, which
    declares no cookie parameter, so without this the fuzz would only
    ever see 401s. An explicit cookie in the generated request loses to
    the minted one: the fuzzed user is always the minted user.
    """

    def __init__(self, app: AsgiApp, cookie_header: str) -> None:
        self._app = app
        self._cookie_header = cookie_header.encode("latin-1")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") == "http" and self._cookie_header:
            headers = [
                (name, value)
                for name, value in scope.get("headers", [])
                if name.lower() != b"cookie"
            ]
            headers.append((b"cookie", self._cookie_header))
            scope = {**scope, "headers": headers}
        await self._app(scope, receive, send)


def cookie_header_from_file(path: Path) -> str:
    """The cookie header stored by `mint`: `name=value`, or a bare token."""
    text = path.read_text(encoding="utf-8").strip()
    if not text or "=" in text:
        return text
    return f"{SESSION_COOKIE}={text}"


def default_cookie_header() -> str:
    """Minted cookie from the file mint wrote, else the env override, else none."""
    direct = os.environ.get(COOKIE_ENV, "").strip()
    if direct:
        return direct if "=" in direct else f"{SESSION_COOKIE}={direct}"
    file_env = os.environ.get(COOKIE_FILE_ENV)
    if file_env and Path(file_env).is_file():
        return cookie_header_from_file(Path(file_env))
    return ""


def build_app(database_url: str, cookie_header: str) -> CookieInjector:
    """The real app on `database_url`, behind the cookie injector."""
    app = create_app(schemathesis_settings(database_url))
    return CookieInjector(app, cookie_header)


def scratch_database_url() -> str:
    """Where the fuzz app points: the provisioned scratch database if the
    caller captured it, else the configured test database, else dead."""
    configured = os.environ.get(DATABASE_ENV)
    if configured:
        return configured
    try:
        test_url = _db_server().sync_test_url_or_none()
    except ImportError:
        test_url = None
    if test_url is not None:
        return test_url.render_as_string(hide_password=False)
    return DEAD_URL


#: The `--app harness.tests.schemathesis_app:app_wrapper` target. Importing
#: this module connects nothing: the engine is lazy until the first request.
app_wrapper: AsgiApp = build_app(scratch_database_url(), default_cookie_header())


def _server() -> URL:
    server = _db_server().sync_test_url_or_none()
    if server is None:
        raise SystemExit(
            "schemathesis_app: no TEST_DATABASE_URL configured "
            "(set it to the disposable test server, as the nightly job does)"
        )
    return server


def provision() -> str:
    """Create and migrate the scratch database; return its URL.

    Reuses `tests.db_server`'s create/migrate primitives and proves the
    revision that landed before handing the URL over, exactly as the
    xdist worker provisioning does.
    """
    server = _server()
    db_server = _db_server()
    name = os.environ.get(NAME_ENV) or f"tdt_schemathesis_{os.getpid()}"
    db_server.create_database(server, name)
    url = server.set(database=name)
    migrated = db_server.migrate(url, "upgrade", "head")
    if migrated.returncode != 0:
        db_server.drop_database(server, name)
        raise SystemExit(f"schemathesis_app: could not migrate scratch database {name}")
    if db_server.schema_version(url) != db_server.code_head():
        db_server.drop_database(server, name)
        raise SystemExit(f"schemathesis_app: scratch database {name} is not at head")
    return url.render_as_string(hide_password=False)


def drop() -> None:
    """Drop the scratch database named by `SCHEMATHESIS_DATABASE_URL`."""
    raw = os.environ.get(DATABASE_ENV)
    if not raw:
        raise SystemExit(f"schemathesis_app: {DATABASE_ENV} is not set; nothing to drop")
    scratch = make_url(to_sync_url(raw))
    name = scratch.database or ""
    server = _db_server().sync_test_url_or_none()
    if server is None or server.set(database=name) != scratch:
        server = scratch.set(database="postgres")
    _db_server().drop_database(server, name)


async def _mint(database_url: str) -> str:
    """Sign up the fuzz user in this process's own loop; return its cookie header."""
    app = create_app(schemathesis_settings(database_url))
    transport = httpx.ASGITransport(app=app)
    username = f"st{uuid.uuid4().hex[:12]}"
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/v1/signup",
                json={"username": username, "password": _MINT_PASSWORD},
            )
    finally:
        await app.state.engine.dispose()
    if response.status_code != 201:
        raise SystemExit(
            f"schemathesis_app: signup for the fuzz user answered {response.status_code}"
        )
    cookie = SimpleCookie(response.headers.get("set-cookie", ""))
    morsel = cookie.get(SESSION_COOKIE)
    if morsel is None:
        raise SystemExit("schemathesis_app: signup set no session cookie")
    return f"{SESSION_COOKIE}={morsel.value}"


def mint() -> None:
    """Mint the fuzz cookie to `SCHEMATHESIS_COOKIE_FILE` (or the default path)."""
    database_url = os.environ.get(DATABASE_ENV)
    if not database_url:
        raise SystemExit(f"schemathesis_app: {DATABASE_ENV} is not set; run provision first")
    target = Path(os.environ.get(COOKIE_FILE_ENV) or ".cache/schemathesis/cookie.txt")
    cookie_header = asyncio.run(_mint(database_url))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"{cookie_header}\n", encoding="utf-8")
    target.chmod(0o600)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("provision", help="create+migrate the scratch DB; print its URL")
    sub.add_parser("mint", help="sign up the fuzz user; write its session cookie")
    sub.add_parser("drop", help="drop the scratch DB named by SCHEMATHESIS_DATABASE_URL")
    args = parser.parse_args(argv)
    if args.command == "provision":
        # Stdout is this CLI's interface: the nightly step captures it.
        print(provision())
    elif args.command == "mint":
        mint()
    else:
        drop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
