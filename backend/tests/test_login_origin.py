"""Origin check and cookie helpers (docs/auth-and-api.md §1). No database."""

from __future__ import annotations

import httpx
import pytest
from fastapi import FastAPI, Response
from fastapi.responses import PlainTextResponse
from pydantic import PostgresDsn, SecretStr

from app.api.deps import require_same_origin
from app.api.v1.auth import SESSION_COOKIE, clear_session_cookie, set_session_cookie
from app.config import Settings
from app.platform.errors import install_error_handlers


def _settings(**kw: object) -> Settings:
    if kw.get("environment") == "production" and "allowed_origins" not in kw:
        kw["allowed_origins"] = "https://tea.example.com"
    return Settings(
        database_url=PostgresDsn("postgresql+psycopg://u:p@localhost/x"),
        database_direct_url=PostgresDsn("postgresql+psycopg://u:p@localhost:5433/x"),
        secrets_key=SecretStr("k" * 32),
        **kw,  # type: ignore[arg-type]
    )


def _client(settings: Settings) -> httpx.AsyncClient:
    from fastapi import Depends

    app = FastAPI()
    app.state.settings = settings
    install_error_handlers(app)

    @app.post("/x", dependencies=[Depends(require_same_origin)])
    async def post_x() -> PlainTextResponse:
        return PlainTextResponse("ok")

    @app.get("/x", dependencies=[Depends(require_same_origin)])
    async def get_x() -> PlainTextResponse:
        return PlainTextResponse("ok")

    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://api.local")


@pytest.mark.parametrize(
    ("settings", "headers", "status"),
    [
        # Development, no allow list.
        ({}, {}, 200),
        ({}, {"origin": "http://api.local"}, 200),
        ({}, {"origin": "http://evil.example"}, 403),
        ({}, {"origin": "http://evil.example", "x-forwarded-host": "evil.example"}, 200),
        # Allow list, any environment.
        ({"environment": "development", "allowed_origins": "https://tea.example.com/"}, {}, 403),
        (
            {"environment": "development", "allowed_origins": "https://tea.example.com/"},
            {"origin": "https://x.example"},
            403,
        ),
        (
            {"environment": "development", "allowed_origins": "https://tea.example.com/"},
            {"origin": "https://tea.example.com"},
            200,
        ),
        # Not development and no list: fail closed.
        ({"environment": "production"}, {"origin": "http://api.local"}, 403),
        ({"environment": "test"}, {}, 403),
    ],
)
async def test_post_origin_rules(settings: dict, headers: dict, status: int) -> None:
    async with _client(_settings(**settings)) as c:
        r = await c.post("/x", headers=headers)
    assert r.status_code == status
    if status == 403:
        assert r.json()["code"] == "origin_mismatch"


async def test_get_is_never_origin_checked() -> None:
    async with _client(_settings(environment="production")) as c:
        r = await c.get("/x", headers={"origin": "http://evil.example"})
    assert r.status_code == 200


@pytest.mark.parametrize("secure", [True, False])
def test_session_cookie_attributes(secure: bool) -> None:
    settings = _settings(environment="production" if secure else "development")
    response = Response()
    set_session_cookie(response, settings, "tok")
    header = response.headers["set-cookie"]
    assert header.startswith(f"{SESSION_COOKIE}=tok")
    assert "HttpOnly" in header and "SameSite=lax" in header and "Path=/" in header
    assert ("Secure" in header) is secure
    assert "Max-Age=2592000" in header


def test_clear_cookie_matches_set_attributes() -> None:
    response = Response()
    clear_session_cookie(response, _settings(environment="production"))
    header = response.headers["set-cookie"]
    assert "Max-Age=0" in header
    assert "HttpOnly" in header and "SameSite=lax" in header and "Secure" in header
