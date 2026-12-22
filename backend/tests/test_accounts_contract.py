"""Clean-v1 accounts/access contract and operational guard settings, no database."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from app.config import Settings
from app.export_openapi import DEAD_URL
from app.main import create_app
from app.platform.errors import REGISTRY


def _settings(**overrides: Any) -> Settings:
    return Settings(
        database_url=DEAD_URL,
        database_direct_url="postgresql://user:pass@localhost:2/nodb",
        secrets_key="k" * 32,
        **overrides,
    )


def _spec() -> dict[str, Any]:
    return create_app(_settings()).openapi()


def test_clean_account_paths_replace_me_and_keep_no_alias() -> None:
    paths = set(_spec()["paths"])
    assert {
        "/v1/account",
        "/v1/account/avatar",
        "/v1/account/password",
        "/v1/account/appearance",
        "/v1/account/weather",
        "/v1/notebook/prefs",
    } <= paths
    assert not [path for path in paths if path == "/v1/me" or path.startswith("/v1/me/")]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/v1/me"),
        ("PATCH", "/v1/me"),
        ("GET", "/v1/me/avatar"),
        ("PUT", "/v1/me/avatar"),
        ("DELETE", "/v1/me/avatar"),
        ("POST", "/v1/me/password"),
        ("GET", "/v1/me/appearance"),
        ("PUT", "/v1/me/appearance"),
        ("GET", "/v1/me/weather"),
        ("PUT", "/v1/me/weather"),
    ],
)
async def test_old_me_paths_answer_404_problem(method: str, path: str) -> None:
    app = create_app(_settings())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.request(method, path, headers={"X-Request-ID": "old-me"})
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.headers["x-request-id"] == "old-me"
    assert response.headers["cache-control"] == "private, no-store"
    body = response.json()
    assert body["code"] == "not_found"
    assert body["category"] == "not_found"
    assert body["request_id"] == "old-me"
    assert body["retryable"] is False


async def test_new_account_route_requires_auth_with_problem_headers() -> None:
    app = create_app(_settings())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/v1/account", headers={"X-Request-ID": "acct-401"})
    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.headers["www-authenticate"] == 'Cookie realm="thedailytea"'
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["x-request-id"] == "acct-401"
    body = response.json()
    assert body["code"] == "session_revoked"
    assert body["category"] == "auth"
    assert body["request_id"] == "acct-401"
    assert body["retryable"] is False


@pytest.mark.parametrize(
    ("path", "schema"),
    [
        ("/v1/account/appearance", "AppearancePrefsResponse"),
        ("/v1/account/weather", "WeatherPrefsResponse"),
        ("/v1/notebook/prefs", "NotebookPrefsResponse"),
    ],
)
def test_preference_contract_uses_etag_preconditions_without_write_tokens(
    path: str, schema: str
) -> None:
    spec = _spec()
    assert set(spec["paths"][path]) == {"get", "put"}
    put = spec["paths"][path]["put"]
    headers = {
        param["name"].lower(): param
        for param in put.get("parameters", [])
        if param["in"] == "header"
    }
    assert {"if-match", "if-none-match"} <= set(headers)
    assert headers["if-match"]["required"] is False
    assert headers["if-none-match"]["required"] is False
    assert "412" in put["responses"]
    assert "403" in put["responses"]
    assert set(put["responses"]["412"]["content"]) == {"application/problem+json"}
    response = spec["components"]["schemas"][schema]
    assert "write_token" not in response["properties"]
    assert {"user_id", "saved", "preferences"} <= set(response["required"])
    assert "write_token" not in spec["components"]["schemas"]["SignupResponse"]["properties"]


def test_precondition_error_code_is_registered() -> None:
    spec = REGISTRY.spec_for("precondition_failed")
    assert (spec.status, spec.category.value, spec.retryable) == (412, "precondition", False)
    assert not {
        "weather_session_mismatch",
        "appearance_session_mismatch",
        "appearance_already_saved",
    } & set(REGISTRY.codes())


def test_account_and_signup_schemas_have_no_email() -> None:
    schemas = _spec()["components"]["schemas"]
    assert "email" not in schemas["SignupRequest"]["properties"]
    assert "email" not in schemas["AccountResponse"]["properties"]
    assert "email" not in schemas["LoginResponse"]["properties"]


def test_auth_guards_default_off_outside_production_and_on_in_production() -> None:
    assert _settings().auth_throttles_on is False
    assert _settings(environment="test").auth_throttles_on is False
    assert (
        _settings(
            environment="production", allowed_origins="https://tea.example.com"
        ).auth_throttles_on
        is True
    )


def test_auth_guard_explicit_override_and_per_operation() -> None:
    assert _settings(guards_enabled=True).auth_throttles_on is True
    assert (
        _settings(
            environment="production",
            allowed_origins="https://tea.example.com",
            guards_enabled=False,
        ).auth_throttles_on
        is False
    )
    assert _settings(guards_enabled=False, auth_throttles_enabled=True).auth_throttles_on is True
    assert _settings(guards_enabled=True, auth_throttles_enabled=False).auth_throttles_on is False


def test_guard_environment_names_are_typed_tdt_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", DEAD_URL)
    monkeypatch.setenv("SECRETS_KEY", "k" * 32)
    monkeypatch.setenv("TDT_GUARDS_ENABLED", "true")
    settings = Settings(_env_file=None)
    assert settings.guards_enabled is True
    assert settings.auth_throttles_on is True
    monkeypatch.setenv("TDT_AUTH_THROTTLES_ENABLED", "false")
    overridden = Settings(_env_file=None)
    assert overridden.guards_enabled is True
    assert overridden.auth_throttles_enabled is False
    assert overridden.auth_throttles_on is False
