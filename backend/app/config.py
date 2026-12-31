"""Instance configuration (§10). One typed settings object, from environment only.

Three rules this module must hold:

1. **Fail fast.** §10: invalid or missing values stop startup; a misconfigured
   instance must not boot halfway and fail later on a request.
2. **Env-only.** §10: "Secrets, paths and database URLs are env-only and never
   editable from the web." Nothing here is writable through the API.
3. **Never leak.** §13: secrets are never logged. `SECRETS_KEY` has no repr and
   raises if it is pulled out as a plain string.

Import `settings` for the resolved configuration, or call `Settings()` in tests.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from pydantic import AliasChoices, Field, PostgresDsn, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.config_backup import BackupConfig
from app.config_caps import CapsConfig
from app.config_connections import ConnectedAccountsConfig
from app.config_credit import CreditConfig
from app.config_env import EnvNamespaceConfig
from app.config_policy import ConfigPolicy
from app.config_profiles import ConfigProfile
from app.config_schedule import SchedulerConfig
from app.config_secrets import MIN_SECRETS_KEY_BYTES as MIN_SECRETS_KEY_BYTES
from app.config_secrets import SecretsKeyTooShort as SecretsKeyTooShort
from app.config_telemetry import TelemetryConfig

__all__ = [
    "MIN_SECRETS_KEY_BYTES",
    "SecretsKeyTooShort",
    "Settings",
    "SignupMode",
    "load_settings",
]


class SignupMode(StrEnum):
    """§10 signup modes, the first-start default for `instance_settings`."""

    OPEN = "open"
    INVITE = "invite"
    CLOSED = "closed"


class Settings(
    BackupConfig,
    CapsConfig,
    ConfigPolicy,
    ConnectedAccountsConfig,
    CreditConfig,
    TelemetryConfig,
    EnvNamespaceConfig,
    SchedulerConfig,
    BaseSettings,
):
    """Resolved instance configuration.

    Field names map to upper-case environment variables (`DATABASE_URL`,
    `SECRETS_KEY`, ...). See `.env.example` for the documented surface.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",
        case_sensitive=False,
        # `.env` is shared with other tools: compose reads API_PORT from it.
        # Without this, `extra="forbid"` would reject every such key and a
        # documented local setup could not boot. Known fields still load, env
        # vars keep their own filtering, and `_reject_typoed_env_vars` still
        # catches `TDT_` typos in the file.
        dotenv_filtering="only_existing",
        # Invalid values raise here, at construction, rather than at use.
        validate_default=True,
        # A model round-trips its own dump; an env alias (`TDT_...`) is not a field name.
        validate_by_name=True,
    )

    # --- Required -----------------------------------------------------------
    database_url: PostgresDsn = Field(
        description="Postgres URL the API and worker connect to. May be a pooled URL.",
    )
    secrets_key: SecretStr = Field(
        description=(
            "Key used to encrypt source secrets at rest (§6). "
            "Losing it makes stored source secrets unrecoverable."
        ),
    )

    # --- Optional with sensible defaults ------------------------------------
    database_direct_url: PostgresDsn | None = Field(
        default=None,
        description=(
            "Direct or session-mode Postgres URL. Migrations and the worker use "
            "it because transaction-mode poolers do not support advisory locks "
            "or session-level SET (§13). Defaults to DATABASE_URL."
        ),
    )
    test_database_url: PostgresDsn | None = Field(
        default=None,
        description=(
            "Disposable Postgres URL for the `slow` suite (real Postgres, separate "
            "test database). Unset skips only `slow`-marked tests; unmarked DB tests "
            "fail honestly; never your dev database — tests create and delete users."
        ),
    )
    signup_mode: SignupMode = Field(
        default=SignupMode.OPEN,
        description="First-start default for instance_settings.signup_mode (§10).",
    )
    signup_attempts_per_hour: int = Field(
        default=10,
        ge=1,
        description=(
            "Signup attempts allowed per client address per hour (§1 throttling). "
            "Failed attempts count, so guessing usernames is bounded too."
        ),
    )
    login_attempts_per_ip_per_hour: int = Field(
        default=30,
        ge=1,
        description="Login attempts allowed per client address per hour (§1 throttling).",
    )
    login_attempts_per_user_per_hour: int = Field(
        default=10,
        ge=1,
        description=(
            "Login attempts allowed per username per hour, known or not (§1 throttling). "
            "Bounds a guess spread over many addresses."
        ),
    )
    allowed_origins: str = Field(
        default="",
        description=(
            "Comma-separated browser origins allowed to make state-changing requests "
            "(§1 CSRF), for example https://tea.example.com. Empty in development "
            "means the request host."
        ),
    )
    timezone: str = Field(
        default="UTC",
        description="Instance default timezone, used when a user has not set one.",
    )
    engine_revision: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description=(
            "Fixed composition engine build revision recorded in a stored ReplayRecipe; "
            "unset leaves recipe-level replay typed unavailable (engine_revision_unrecorded)."
        ),
    )
    musicbrainz_user_agent: str = Field(
        default="TheDailyTea/1.0 (https://github.com/dkhatod/thedailytea)",
        min_length=1,
        max_length=300,
        description=(
            "Contact User-Agent sent to MusicBrainz for manual artist follow import; "
            "must identify this application and a contact."
        ),
    )

    # --- Operator-provided paths (§6, §12) ----------------------------------
    plugins_dir: Path | None = Field(
        default=None,
        description=(
            "Directory of drop-in plugins. Unset in hosted deployments: only "
            "built-in plugins load (§6 trust model)."
        ),
    )
    models_dir: Path | None = Field(
        default=None,
        description="Directory of self-hosted decision models (§12). Post-MVP.",
    )

    # Curated-corpus locations for the dev station (app.curated.probes reads these env vars at
    # import): declared so the TDT_ names are configuration, and a lane can point them at an
    # absent directory (the CI world).
    corpus_dir: Path | None = Field(
        default=None,
        validation_alias=AliasChoices("TDT_CORPUS_DIR"),
        description="TDT_CORPUS_DIR override.",
    )
    refetched_corpus: Path | None = Field(
        default=None,
        validation_alias=AliasChoices("TDT_REFETCHED_CORPUS"),
        description="TDT_REFETCHED_CORPUS override.",
    )
    measured_corpus: Path | None = Field(
        default=None,
        validation_alias=AliasChoices("TDT_MEASURED_CORPUS"),
        description="TDT_MEASURED_CORPUS override.",
    )

    avatars_dir: Path = Field(
        default=Path("data/avatars"),
        description="Private local avatar directory. Persist this directory across API restarts.",
    )
    data_dir: Path | None = Field(
        default=None,
        validation_alias=AliasChoices("TDT_DATA_DIR"),
        description=(
            "Application data root for derived stores (default: XDG data home / dailytea); "
            "TDT_DATA_DIR is read directly from the process environment by "
            "services/derived_root.py, never the process cwd. Declared for .env parity."
        ),
    )
    derived_picture_dir: Path | None = Field(
        default=None,
        description=(
            "Explicit derived picture-facts store root override, read directly from the process "
            "environment (DERIVED_PICTURE_DIR) by services/derived_root.py; unset anchors to the "
            "application data root (TDT_DATA_DIR or XDG data home / dailytea / derived-pictures). "
            "Declared here for .env.example parity."
        ),
    )
    max_avatar_bytes: int = Field(default=2 * 1024 * 1024, ge=1024, le=10 * 1024 * 1024)

    # --- Environment --------------------------------------------------------
    environment: ConfigProfile = Field(
        default=ConfigProfile.DEVELOPMENT,
        description=(
            "Controls secure-cookie, profile defaults and production refusals. "
            "Not a security boundary on its own: a wrong value must not be treated as safe."
        ),
    )

    @field_validator("timezone")
    @classmethod
    def _timezone_is_known(cls, value: str) -> str:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"unknown timezone: {value!r}") from exc
        return value

    @field_validator("plugins_dir", "models_dir", mode="after")
    @classmethod
    def _path_exists_when_set(cls, value: Path | None) -> Path | None:
        # A configured-but-missing path is an operator error, not a silent skip.
        if value is not None and not value.is_dir():
            raise ValueError(f"directory does not exist: {value}")
        return value

    @property
    def is_production(self) -> bool:
        return self.environment is ConfigProfile.PRODUCTION

    @property
    def origin_list(self) -> frozenset[str]:
        return frozenset(part for part in self.allowed_origins.split(",") if part)

    @property
    def cookie_secure(self) -> bool:
        """§10: the session cookie is Secure outside local dev."""
        return self.environment is not ConfigProfile.DEVELOPMENT


def load_settings() -> Settings:
    """Build settings from the environment. Raises on invalid configuration.

    The required fields have no defaults by design (§10 fail-fast), but
    static checkers cannot see that pydantic-settings populates them from the
    environment, so the call is reported as missing arguments. The suppression
    is intentionally line-scoped and paired with tests that prove the runtime
    behaviour: `test_env_vars_satisfy_required_fields` asserts a populated
    environment constructs, and `test_missing_secrets_key_raises` asserts an
    empty one fails.
    """
    return Settings()  # pyright: ignore[reportCallIssue]
