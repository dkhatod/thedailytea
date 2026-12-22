"""Resolved test app settings; reusable without importing row helpers."""

from __future__ import annotations

from typing import Literal

from pydantic import PostgresDsn, SecretStr

from app.config import Settings
from tests.connection_settings import connection_settings
from tests.db_server import db_url


def app_settings(
    *,
    signup_attempts_per_hour: int = 1000,
    login_attempts_per_ip_per_hour: int = 1000,
    login_attempts_per_user_per_hour: int = 1000,
    environment: Literal["development", "test", "production"] = "development",
    allowed_origins: str = "",
    connections: bool = False,
) -> Settings:
    """Settings for database tests, built explicitly rather than from `.env`.

    Throttle limits are high so tests do not trip them; throttle tests pass a low value.
    """
    return Settings(
        signup_attempts_per_hour=signup_attempts_per_hour,
        login_attempts_per_ip_per_hour=login_attempts_per_ip_per_hour,
        login_attempts_per_user_per_hour=login_attempts_per_user_per_hour,
        environment=environment,
        guards_enabled=True,
        allowed_origins=allowed_origins,
        database_url=PostgresDsn(db_url()),
        database_direct_url=PostgresDsn(db_url()),
        secrets_key=SecretStr("k" * 32),
        **connection_settings(connections),
        telemetry=False,
    )
