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

import os
from enum import StrEnum
from pathlib import Path
from typing import ClassVar, Literal

from dotenv import dotenv_values
from pydantic import AliasChoices, Field, PostgresDsn, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.config_connections import ConnectedAccountsConfig

# Argon2id output is stored as a string; the key length below guards the
# separate SECRETS_KEY, which encrypts source secrets at rest (§6).
MIN_SECRETS_KEY_BYTES = 32


class SecretsKeyTooShort(RuntimeError):
    """Raised when SECRETS_KEY is present but too short to be safe.

    A plain exception rather than a pydantic ValidationError on purpose: pydantic
    appends `input_value=...` to every ValidationError, which would print the
    key to logs and break §13. This type never passes through that formatter.
    """


class SignupMode(StrEnum):
    """§10 signup modes, the first-start default for `instance_settings`."""

    OPEN = "open"
    INVITE = "invite"
    CLOSED = "closed"


class Settings(ConnectedAccountsConfig, BaseSettings):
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

    # Environment variables starting with these prefixes belong to us. Anything
    # else in the environment is not our business (PATH, HOME, ...), so only
    # these are checked for typos.
    ENV_PREFIXES: ClassVar[tuple[str, ...]] = ("TDT_",)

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
            "Disposable Postgres URL for the `slow` suite (§1: real Postgres, "
            "separate test database). Unset means those tests skip. Never the "
            "database you develop against: the tests create and delete users."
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

    performance_dir: str = Field(
        default="",
        validation_alias=AliasChoices("TDT_PERFORMANCE_DIR", "PERFORMANCE_DIR"),
        description="Private directory for API and worker telemetry; empty disables it.",
    )

    # Curated-corpus locations for the dev station (app.curated.dev reads these env vars at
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
    max_avatar_bytes: int = Field(default=2 * 1024 * 1024, ge=1024, le=10 * 1024 * 1024)

    # --- Caps (§10, §8) -----------------------------------------------------
    max_item_versions_per_edition: int = Field(
        default=200,
        ge=1,
        description=(
            "Global per-edition item ceiling, so an edition is always finite "
            "(§8). A section without a cap is still bounded by this."
        ),
    )
    edition_pages_max: int = Field(
        default=100,
        ge=1,
        le=1000,
        description=(
            "Hard page ceiling for one edition (page contract §3): compose "
            "refuses material that would pass it rather than quietly "
            "truncating (ADR-0051). The operator parameter behind "
            "composition.page_bounds.edition_pages_max()."
        ),
    )
    ingest_lead_time_minutes: int = Field(
        default=15,
        ge=0,
        description="How long before compose time ingest jobs are enqueued (§8).",
    )
    max_layout_bytes: int = Field(
        default=64 * 1024,
        ge=1024,
        description="Size cap for uploaded layout JSON (§10).",
    )
    max_source_config_bytes: int = Field(
        default=16 * 1024,
        ge=512,
        description="Size cap for a source's config JSON (§10).",
    )
    max_sources_per_user: int = Field(
        default=200,
        ge=1,
        description="Count cap on sources per user (§10).",
    )
    max_profiles_per_user: int = Field(
        default=20,
        ge=1,
        description="Count cap on papers per user (§10).",
    )

    # --- Retention (§7) -----------------------------------------------------
    cut_retention_days: int = Field(
        default=180,
        ge=1,
        description=(
            "How long cut records are kept, in days: six months. An older "
            "edition keeps its printed items and their reasons but loses its "
            "'Left out' list. A cut record for an article the reader saved is "
            "kept while the save exists, because it is the reader's own record "
            "of why that story was not in the paper that day (§7, §16)."
        ),
    )

    # --- Environment --------------------------------------------------------
    environment: Literal["development", "test", "production"] = Field(
        default="development",
        description=(
            "Controls secure-cookie and debug behaviour (§10). Not a security "
            "boundary on its own: a wrong value must not be treated as safe."
        ),
    )

    # --- Validators ---------------------------------------------------------
    # NOTE: SECRETS_KEY length is checked in `_config()` below, NOT here.
    # A validator would raise ValidationError, and pydantic echoes the offending
    # input on every ValidationError, leaking the key into logs (§13).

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

    @model_validator(mode="after")
    def _validate_secrets_key(self) -> Settings:
        """Reject a short SECRETS_KEY without letting pydantic echo the value.

        Deliberately not a field validator: pydantic attaches
        `input_value=<the key>` to every ValidationError, which would write the
        secret to logs (§13).
        """
        raw = self.secrets_key.get_secret_value()
        length = len(raw.encode())
        if length < MIN_SECRETS_KEY_BYTES:
            hint = "python -c 'import secrets; print(secrets.token_urlsafe(48))'"
            raise SecretsKeyTooShort(
                f"SECRETS_KEY must be at least {MIN_SECRETS_KEY_BYTES} bytes, got {length}. "
                f"Generate one with: {hint}"
            )
        return self

    def _env_file_paths(self) -> list[Path]:
        """Existing `.env` files from `model_config`, normalized to paths.

        `env_file` accepts a name or a sequence of names, so callers must not
        assume a string.
        """
        raw = self.model_config.get("env_file")
        if raw is None:
            return []
        names = [raw] if isinstance(raw, (str, Path)) else list(raw)
        return [Path(name) for name in names if Path(name).is_file()]

    @model_validator(mode="after")
    def _reject_typoed_env_vars(self) -> Settings:
        """Reject unknown `TDT_`-prefixed variables from the environment or `.env`.

        `extra="forbid"` only covers constructor arguments: pydantic-settings
        filters the environment down to known field names *before* validation,
        so a mistyped variable name is silently ignored and the real value falls
        back to its default. §10 requires failing fast on invalid config, so the
        check is done explicitly here.

        Only the `TDT_` prefix is policed, because the bare names (DATABASE_URL,
        SECRETS_KEY, ...) collide with unrelated tooling in a developer's shell.
        The same rule applies to `.env`, which also carries variables for other
        tools (`API_PORT` is read by compose.yaml). Both spellings are accepted
        for a field; only the namespaced form is checked for typos.
        """
        known = {f"TDT_{name.upper()}" for name in type(self).model_fields}
        candidates = set(os.environ)
        # `.env` is filtered to known fields before validation, so its contents
        # are read separately: a TDT_ typo there must be reported the same way.
        for env_file in self._env_file_paths():
            candidates.update(dotenv_values(env_file))
        unknown = sorted(
            key
            for key in candidates
            if key.upper().startswith(self.ENV_PREFIXES) and key.upper() not in known
        )
        if unknown:
            raise ValueError(
                f"unknown environment variable(s): {', '.join(unknown)}. "
                f"Known TDT_-prefixed names: {', '.join(sorted(known))}."
            )
        return self

    @model_validator(mode="after")
    def _resolve_direct_url(self) -> Settings:
        if self.database_direct_url is None:
            # §13: DATABASE_DIRECT_URL defaults to DATABASE_URL.
            object.__setattr__(self, "database_direct_url", self.database_url)
        return self

    @model_validator(mode="after")
    def _warn_if_unpooled_mismatch(self) -> Settings:
        # §13: migrations and the worker need a non-pooled connection. If the
        # two URLs share a host and port there is nowhere else to run them, and
        # an advisory lock is the one thing a transaction pooler cannot do.
        if (
            self.database_direct_url is not None
            and str(self.database_direct_url) == str(self.database_url)
            and self.environment == "production"
        ):
            msg = (
                "DATABASE_URL and DATABASE_DIRECT_URL are identical in production. "
                "If DATABASE_URL points at a transaction-mode pooler, migrations "
                "and the worker cannot run (§13). Set DATABASE_DIRECT_URL explicitly."
            )
            raise ValueError(msg)
        return self

    # --- Derived ------------------------------------------------------------
    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def origin_list(self) -> frozenset[str]:
        """`allowed_origins` as a set, trailing slashes and blanks dropped."""
        parts = (part.strip().rstrip("/") for part in self.allowed_origins.split(","))
        return frozenset(part for part in parts if part)

    @property
    def cookie_secure(self) -> bool:
        """§10: the session cookie is Secure outside local dev."""
        return self.environment != "development"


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
