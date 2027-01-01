"""Cross-field configuration policy: profiles, origins, DB targets and API bind."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

from pydantic import AliasChoices, BaseModel, Field, field_validator, model_validator

from app.config_profiles import ConfigProfile, ConfigRefused, profile_default
from app.config_secrets import validate_secrets_key
from app.db_targets import TargetRefused, parse_database_url, same_database


def _normalized_origins(raw: str) -> tuple[str, ...]:
    origins: list[str] = []
    for index, part in enumerate(piece.strip() for piece in raw.split(",")):
        if not part:
            continue
        if any(char.isspace() for char in part):
            raise ConfigRefused("invalid_origin", f"ALLOWED_ORIGINS entry {index + 1} is invalid")
        parsed = urlsplit(part)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.netloc
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
        ):
            raise ConfigRefused("invalid_origin", f"ALLOWED_ORIGINS entry {index + 1} is invalid")
        origins.append(f"{parsed.scheme}://{parsed.netloc}")
    return tuple(origins)


class ConfigPolicy(BaseModel):
    """Fields and cross-field rules shared by every Settings construction."""

    api_host: str = Field(
        default="127.0.0.1",
        validation_alias=AliasChoices("TDT_API_HOST"),
        description=(
            "Address the API process binds to; loopback by default, 0.0.0.0 inside a container."
        ),
    )

    @field_validator("api_host")
    @classmethod
    def _api_host_is_a_bind_address(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or "://" in cleaned or "/" in cleaned or any(c.isspace() for c in cleaned):
            raise ConfigRefused("invalid_api_host", "TDT_API_HOST must be a host or IP address")
        return cleaned

    @model_validator(mode="after")
    def _validate_policy(self: Any) -> Any:
        self._resolve_and_validate_database_targets()
        self._apply_profile_defaults()
        self._validate_origins()
        self._validate_secrets()
        return self

    def _apply_profile_defaults(self: Any) -> None:
        if "telemetry" not in self.model_fields_set:
            default = profile_default("telemetry", self.environment)
            if default is not None:
                object.__setattr__(self, "telemetry", default)
        if (
            self.environment == ConfigProfile.PRODUCTION
            and self.telemetry
            and not str(self.telemetry_dir).strip()
        ):
            raise ConfigRefused(
                "production_telemetry_dir_missing",
                "TDT_TELEMETRY_DIR must be non-empty when local telemetry is enabled in production",
            )

    def _validate_origins(self: Any) -> None:
        origins = _normalized_origins(self.allowed_origins)
        if origins and "environment" not in self.model_fields_set:
            raise ConfigRefused(
                "environment_required",
                "ENVIRONMENT must be set explicitly when ALLOWED_ORIGINS is configured",
            )
        if self.environment == ConfigProfile.PRODUCTION and not origins:
            raise ConfigRefused(
                "production_origins_missing",
                "ALLOWED_ORIGINS must name at least one origin when ENVIRONMENT=production",
            )
        object.__setattr__(self, "allowed_origins", ",".join(origins))

    def _validate_secrets(self: Any) -> None:
        validate_secrets_key(
            self.secrets_key.get_secret_value(),
            production=self.environment == ConfigProfile.PRODUCTION,
        )

    def _resolve_and_validate_database_targets(self: Any) -> None:
        if self.database_direct_url is None:
            object.__setattr__(self, "database_direct_url", self.database_url)
        try:
            app_identity = parse_database_url(str(self.database_url))
            direct_identity = parse_database_url(str(self.database_direct_url))
            test_identity = (
                parse_database_url(str(self.test_database_url))
                if self.test_database_url is not None
                else None
            )
        except TargetRefused as exc:
            raise ConfigRefused("database_url_invalid", str(exc)) from exc
        if app_identity.database != direct_identity.database:
            raise ConfigRefused(
                "database_url_mismatch",
                "DATABASE_URL and DATABASE_DIRECT_URL must name the same database",
            )
        if (
            test_identity is not None
            and same_database(app_identity, test_identity)
            and self.environment in (ConfigProfile.DEVELOPMENT, ConfigProfile.PRODUCTION)
        ):
            raise ConfigRefused(
                "test_database_aliases_app_database",
                "TEST_DATABASE_URL must name a disposable database, not the app database",
            )
        if (
            str(self.database_direct_url) == str(self.database_url)
            and self.environment == ConfigProfile.PRODUCTION
        ):
            raise ValueError(
                "DATABASE_URL and DATABASE_DIRECT_URL are identical in production. "
                "If DATABASE_URL points at a transaction-mode pooler, migrations "
                "and the worker cannot run. Set DATABASE_DIRECT_URL explicitly."
            )
