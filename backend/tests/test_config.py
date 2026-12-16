"""Config tests (§10).

These assert the three rules in app/config.py: fail fast, env-only, never leak.
A settings object is built explicitly rather than through the environment, so
each test states exactly what it depends on.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.config import (
    MIN_SECRETS_KEY_BYTES,
    SecretsKeyTooShort,
    Settings,
    SignupMode,
)

VALID_KEY = "k" * MIN_SECRETS_KEY_BYTES
VALID_URL = "postgresql://user:pw@localhost:5432/dailytea"


def make_settings(**overrides: Any) -> Settings:
    """Build Settings with valid required fields, plus per-test overrides.

    `Any` is deliberate: tests pass deliberately-wrong values (bad URLs, short
    keys, unknown modes) to prove they are rejected. A precise signature would
    make the negative tests untypecheckable.
    """
    base: dict[str, Any] = {"database_url": VALID_URL, "secrets_key": VALID_KEY}
    return Settings(**{**base, **overrides})


# --- Fail fast (§10) --------------------------------------------------------


def test_valid_config_loads() -> None:
    settings = make_settings()
    assert str(settings.database_url).startswith("postgresql://")
    assert settings.signup_mode is SignupMode.OPEN


def test_missing_database_url_raises() -> None:
    """§10 fail-fast: no DATABASE_URL, and the environment is empty here."""
    with pytest.raises(ValidationError):
        Settings(secrets_key=VALID_KEY)  # pyright: ignore[reportCallIssue]


def test_missing_secrets_key_raises() -> None:
    """§10 fail-fast: no SECRETS_KEY, and the environment is empty here."""
    with pytest.raises(ValidationError):
        Settings(database_url=VALID_URL)  # pyright: ignore[reportCallIssue]


def test_short_secrets_key_raises() -> None:
    """A short key is rejected with a plain exception, not a ValidationError.

    Pydantic echoes `input_value` on ValidationError, which would log the key.
    """
    with pytest.raises(SecretsKeyTooShort):
        make_settings(secrets_key="too-short")


def test_secrets_key_at_minimum_length_is_accepted() -> None:
    assert make_settings(secrets_key=VALID_KEY).secrets_key.get_secret_value() == VALID_KEY


@pytest.mark.parametrize("bad_url", ["not-a-url", "mysql://u:p@localhost/db", ""])
def test_invalid_database_url_raises(bad_url: str) -> None:
    with pytest.raises(ValidationError):
        make_settings(database_url=bad_url)


def test_unknown_timezone_raises() -> None:
    with pytest.raises(ValidationError):
        make_settings(timezone="Mars/Olympus_Mons")


def test_unknown_signup_mode_raises() -> None:
    with pytest.raises(ValidationError):
        make_settings(signup_mode="anything-goes")


@pytest.mark.parametrize("field", ["plugins_dir", "models_dir"])
def test_missing_path_raises(field: str) -> None:
    """A configured-but-absent path is an operator error, not a silent skip."""
    with pytest.raises(ValidationError):
        make_settings(**{field: "/nonexistent/plugins/dir"})


def test_existing_plugins_dir_is_accepted(tmp_path: Path) -> None:
    settings = make_settings(plugins_dir=tmp_path)
    assert settings.plugins_dir == tmp_path


def test_env_vars_satisfy_required_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    """Required fields with no defaults are still populated from the environment.

    This is the behaviour that makes `load_settings()` valid, and that static
    checkers cannot see. See the note in app/config.py::load_settings.
    """
    monkeypatch.setenv("DATABASE_URL", VALID_URL)
    monkeypatch.setenv("SECRETS_KEY", VALID_KEY)
    settings = Settings()  # pyright: ignore[reportCallIssue]
    assert str(settings.database_url) == VALID_URL
    assert settings.secrets_key.get_secret_value() == VALID_KEY


def test_extra_environment_variable_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """A typo in a TDT_-prefixed env var must not pass silently.

    `extra="forbid"` only covers constructor arguments: pydantic-settings
    filters the environment to known names *before* validation, so an unknown
    variable is otherwise ignored and the value falls back to its default.
    """
    monkeypatch.setenv("DATABASE_URL", VALID_URL)
    monkeypatch.setenv("SECRETS_KEY", VALID_KEY)
    monkeypatch.setenv("TDT_TYPOED_SETTING_NAME", "x")
    with pytest.raises(ValidationError, match="TDT_TYPOED_SETTING_NAME"):
        Settings()  # pyright: ignore[reportCallIssue]


def test_unrelated_environment_variables_are_ignored(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only the TDT_ namespace is policed; PATH and friends are not ours."""
    monkeypatch.setenv("DATABASE_URL", VALID_URL)
    monkeypatch.setenv("SECRETS_KEY", VALID_KEY)
    monkeypatch.setenv("SOME_UNRELATED_TOOL_VAR", "x")
    assert Settings().environment == "development"  # pyright: ignore[reportCallIssue]


def test_dotenv_keys_for_other_tools_are_ignored(tmp_path: Path) -> None:
    """`extra="forbid"` must not reject `.env` keys that belong to other tools.

    `.env` is shared: compose.yaml interpolates `API_PORT` from it. Before
    `dotenv_filtering="only_existing"`, any such key raised `extra_forbidden`,
    so a documented local setup could not build the settings object at all.
    """
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"DATABASE_URL={VALID_URL}\nSECRETS_KEY={VALID_KEY}\nAPI_PORT=8100\n",
        encoding="utf-8",
    )
    settings = Settings(_env_file=env_file)  # pyright: ignore[reportCallIssue]
    assert str(settings.database_url) == VALID_URL


def test_typoed_dotenv_key_is_rejected(tmp_path: Path) -> None:
    """A `TDT_` typo in `.env` is still caught.

    The dotenv source ignores unknown keys now, so this check cannot rely on
    `extra="forbid"`; `_reject_typoed_env_vars` reads the file itself.
    """
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"DATABASE_URL={VALID_URL}\nSECRETS_KEY={VALID_KEY}\nTDT_TYPOED=x\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="TDT_TYPOED"):
        Settings(_env_file=env_file)  # pyright: ignore[reportCallIssue]


def test_env_file_accepts_a_sequence(tmp_path: Path) -> None:
    """`env_file` may be a sequence; the typo scan must handle both shapes."""
    first = tmp_path / ".env"
    first.write_text(f"DATABASE_URL={VALID_URL}\nSECRETS_KEY={VALID_KEY}\n", encoding="utf-8")
    second = tmp_path / ".env.local"
    second.write_text("API_PORT=8100\n", encoding="utf-8")
    settings = Settings(_env_file=(first, second))  # pyright: ignore[reportCallIssue]
    assert str(settings.database_url) == VALID_URL


# --- Caps and defaults (§8, §10) -------------------------------------------


def test_per_edition_ceiling_defaults_to_200() -> None:
    """§8: an edition is always finite."""
    assert make_settings().max_item_versions_per_edition == 200


def test_edition_pages_max_defaults_to_100() -> None:
    """The page ceiling parameter: default 100, operator-settable, always positive."""
    assert make_settings().edition_pages_max == 100
    assert make_settings(edition_pages_max=7).edition_pages_max == 7


def test_lead_time_defaults_to_15_minutes() -> None:
    assert make_settings().ingest_lead_time_minutes == 15


def test_cut_retention_defaults_to_six_months() -> None:
    """§7 / §16: cut records are retained six months (ADR-0033)."""
    assert make_settings().cut_retention_days == 180


@pytest.mark.parametrize(
    "field",
    [
        "max_item_versions_per_edition",
        "edition_pages_max",
        "max_layout_bytes",
        "max_source_config_bytes",
        "max_sources_per_user",
        "max_profiles_per_user",
        "cut_retention_days",
    ],
)
def test_caps_reject_non_positive_values(field: str) -> None:
    with pytest.raises(ValidationError):
        make_settings(**{field: 0})


# --- DATABASE_DIRECT_URL (§13) ---------------------------------------------


def test_direct_url_defaults_to_database_url() -> None:
    settings = make_settings()
    assert settings.database_direct_url is not None
    assert str(settings.database_direct_url) == str(settings.database_url)


def test_explicit_direct_url_is_kept() -> None:
    direct = "postgresql://user:pw@db.example.com:5432/dailytea"
    assert str(make_settings(database_direct_url=direct).database_direct_url) == direct


def test_identical_urls_rejected_in_production() -> None:
    """§13: a transaction pooler cannot run migrations or the worker."""
    with pytest.raises(ValidationError):
        make_settings(environment="production")


def test_separate_direct_url_allowed_in_production() -> None:
    settings = make_settings(
        environment="production",
        database_url="postgresql://u:p@pooler.example.com:6543/dailytea",
        database_direct_url="postgresql://u:p@db.example.com:5432/dailytea",
    )
    assert settings.is_production


# --- Never leak (§13) -------------------------------------------------------


def test_secrets_key_is_not_exposed_by_repr() -> None:
    """§13: secrets are never logged. repr() must not include the key."""
    settings = make_settings()
    leaked = ["repr", "str", "model_dump", "model_dump_json"]
    rendered = " ".join(
        [
            repr(settings),
            str(settings),
            str(settings.model_dump()),
            settings.model_dump_json(),
        ]
    )
    assert VALID_KEY not in rendered, f"SECRETS_KEY leaked through {leaked}"


def test_secrets_key_requires_explicit_extraction() -> None:
    """A SecretStr must not behave like a plain string."""
    key = make_settings().secrets_key
    assert key.get_secret_value() == VALID_KEY
    with pytest.raises(AttributeError):
        key.upper()  # type: ignore[attr-defined]


def test_invalid_secrets_key_error_does_not_echo_the_value() -> None:
    """A short-key error must not print the key (§13).

    This is the reason the check is not a pydantic validator: pydantic appends
    `input_value='...'` to every ValidationError.
    """
    secret = "s3cret-but-short"  # 16 bytes, under the 32-byte minimum
    with pytest.raises(SecretsKeyTooShort) as exc:
        make_settings(secrets_key=secret)
    assert secret not in str(exc.value)
    assert "16" in str(exc.value), "the error should still report the actual length"


def test_secrets_key_is_measured_in_bytes_not_characters() -> None:
    """A multi-byte key must satisfy the length rule by its byte length."""
    # 20 characters, but 40 bytes in UTF-8: long enough.
    multibyte = "\u00e9" * 20
    assert len(multibyte) < MIN_SECRETS_KEY_BYTES < len(multibyte.encode())
    assert make_settings(secrets_key=multibyte).secrets_key.get_secret_value() == multibyte


# --- Cookie policy (§10) ----------------------------------------------------


def test_cookie_is_not_secure_in_development() -> None:
    assert make_settings(environment="development").cookie_secure is False


@pytest.mark.parametrize("environment", ["production", "test"])
def test_cookie_is_secure_outside_development(environment: str) -> None:
    """§10: Secure outside local dev."""
    settings = make_settings(
        environment=environment,
        database_direct_url="postgresql://u:p@db.example.com:5432/dailytea",
    )
    assert settings.cookie_secure is (environment != "development")


@pytest.mark.parametrize("environment", ["staging", "prod", ""])
def test_unknown_environment_raises(environment: str) -> None:
    with pytest.raises(ValidationError):
        make_settings(environment=environment)


def test_corpus_parameters_are_known_env_vars(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """TDT_CORPUS_DIR et al. are declared fields, not unknown-env typos.

    The curated dev constants read these names directly; without fields the
    typo guard rejects every Settings construction that inherits them
    (DB fixtures under an absent-corpus lane hit exactly this).
    """
    monkeypatch.setenv("TDT_CORPUS_DIR", str(tmp_path / "absent-corpus"))
    monkeypatch.setenv("TDT_REFETCHED_CORPUS", str(tmp_path / "absent-refetched"))
    monkeypatch.setenv("TDT_MEASURED_CORPUS", str(tmp_path / "absent-measured"))
    settings = make_settings()
    assert settings.corpus_dir == tmp_path / "absent-corpus"
    assert settings.refetched_corpus == tmp_path / "absent-refetched"
    assert settings.measured_corpus == tmp_path / "absent-measured"
