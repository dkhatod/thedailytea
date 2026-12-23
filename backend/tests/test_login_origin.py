"""Origin check and cookie helpers (docs/auth-and-api.md §1). No database."""

from __future__ import annotations

import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import PlainTextResponse
from pydantic import PostgresDsn, SecretStr

from app.api.deps import require_same_origin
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
