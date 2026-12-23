"""Session cookie attributes and clearing (docs/auth-and-api.md §1). No database."""

from __future__ import annotations

import pytest
from fastapi import Response
from pydantic import PostgresDsn, SecretStr

from app.api.v1.auth import SESSION_COOKIE, clear_session_cookie, set_session_cookie
from app.config import Settings
from app.config_profiles import ConfigProfile


def _settings(environment: ConfigProfile) -> Settings:
    return Settings(
        environment=environment,
        allowed_origins=(
            "https://tea.example.com" if environment is ConfigProfile.PRODUCTION else ""
        ),
        database_url=PostgresDsn("postgresql+psycopg://u:p@localhost/x"),
        database_direct_url=PostgresDsn("postgresql+psycopg://u:p@localhost:5433/x"),
        secrets_key=SecretStr("k" * 32),
    )


@pytest.mark.parametrize("secure", [True, False])
def test_session_cookie_attributes(secure: bool) -> None:
    settings = _settings(ConfigProfile.PRODUCTION if secure else ConfigProfile.DEVELOPMENT)
    response = Response()
    set_session_cookie(response, settings, "tok")
    header = response.headers["set-cookie"]
    assert header.startswith(f"{SESSION_COOKIE}=tok")
    assert "HttpOnly" in header and "SameSite=lax" in header and "Path=/" in header
    assert ("Secure" in header) is secure
    assert "Max-Age=2592000" in header


def test_clear_cookie_matches_set_attributes() -> None:
    response = Response()
    clear_session_cookie(response, _settings(ConfigProfile.PRODUCTION))
    header = response.headers["set-cookie"]
    assert "Max-Age=0" in header
    assert "HttpOnly" in header and "SameSite=lax" in header and "Secure" in header
