"""Boot configuration profiles, production refusals and database target policy."""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

from app.config import MIN_SECRETS_KEY_BYTES, SecretsKeyTooShort, Settings
from app.config_profiles import ConfigProfile, ConfigRefused, profile_default

VALID_KEY = "k" * MIN_SECRETS_KEY_BYTES
LOCAL_URL = "postgresql://user:pw@localhost:5432/dailytea"
DIRECT_URL = "postgresql://user:pw@db.example.com:5432/dailytea"
POOLER_URL = "postgresql://user:pw@pooler.example.com:6543/dailytea"
ORIGIN = "https://tea.example.com"


def make_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {"database_url": LOCAL_URL, "secrets_key": VALID_KEY}
    return Settings(**{**base, **overrides})


def production_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "database_url": POOLER_URL,
        "database_direct_url": DIRECT_URL,
        "allowed_origins": ORIGIN,
        "environment": "production",
    }
    return Settings(**{**{"secrets_key": VALID_KEY, **base}, **overrides})


def refusal_code(exc: pytest.ExceptionInfo[ConfigRefused]) -> str:
    return exc.value.code


def test_profile_names_cover_the_three_environments() -> None:
    assert [profile.value for profile in ConfigProfile] == [
        "development",
        "test",
        "production",
    ]


def test_telemetry_profile_default_is_on_in_development_and_test_and_off_in_production() -> None:
    development = make_settings(environment="development")
    assert development.telemetry is True
    assert development.telemetry_on is True
    assert make_settings(environment="test").telemetry is True
    production = production_settings()
    assert production.telemetry is False
    assert production.telemetry_on is False


def test_explicit_telemetry_override_wins_over_the_profile() -> None:
    assert production_settings(telemetry=True).telemetry is True
    assert make_settings(telemetry=False).telemetry is False


def test_local_telemetry_env_name_sets_the_master_switch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", LOCAL_URL)
    monkeypatch.setenv("SECRETS_KEY", VALID_KEY)
    monkeypatch.setenv("TDT_LOCAL_TELEMETRY", "false")
    assert Settings(_env_file=None).telemetry is False


@pytest.mark.parametrize(
    ("name", "token", "expected"),
    [
        ("TDT_LOCAL_TELEMETRY", token, expected)
        for expected, tokens in (
            (True, ("true", "True", "TRUE", "1", "on", "ON", "yes", "t", "y")),
            (False, ("false", "False", "FALSE", "0", "off", "OFF", "no", "f", "n")),
        )
        for token in tokens
    ],
)
def test_local_telemetry_switch_accepts_the_shared_truth_table(
    monkeypatch: pytest.MonkeyPatch, name: str, token: str, expected: bool
) -> None:
    monkeypatch.setenv("DATABASE_URL", LOCAL_URL)
    monkeypatch.setenv("SECRETS_KEY", VALID_KEY)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("TDT_LOCAL_TELEMETRY", raising=False)
    monkeypatch.setenv(name, token)
    assert Settings(_env_file=None).telemetry is expected


def test_retired_telemetry_env_name_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", LOCAL_URL)
    monkeypatch.setenv("SECRETS_KEY", VALID_KEY)
    monkeypatch.setenv("TDT_TELEMETRY", "false")
    with pytest.raises(ValidationError, match="unknown environment variable"):
        Settings(_env_file=None)


def _web_telemetry_source() -> str:
    repo_root = Path(__file__).resolve().parents[2]
    return (repo_root / "frontend/src/lib/server/webTelemetry.ts").read_text(encoding="utf-8")


def _ts_tokens(source: str, name: str) -> set[str]:
    match = re.search(rf"{name}\s*=\s*\[([^\]]*)\]", source)
    assert match is not None, f"{name} table missing from webTelemetry.ts"
    return set(re.findall(r"['\"]([^'\"]+)['\"]", match.group(1)))


def test_web_telemetry_truth_table_matches_pydantic_and_backend_profiles() -> None:
    source = _web_telemetry_source()
    adapter = TypeAdapter(bool)

    def parsed(token: str) -> bool | None:
        try:
            return adapter.validate_python(token)
        except ValidationError:
            return None

    candidates = ("true", "false", "1", "0", "yes", "no", "on", "off", "t", "f", "y", "n", "")
    assert _ts_tokens(source, "TELEMETRY_TRUE_TOKENS") == {
        token for token in candidates if parsed(token) is True
    }
    assert _ts_tokens(source, "TELEMETRY_FALSE_TOKENS") == {
        token for token in candidates if parsed(token) is False
    }

    block = re.search(r"TELEMETRY_PROFILE_DEFAULTS[^=]*=\s*\{([^}]*)\}", source)
    assert block is not None, "TELEMETRY_PROFILE_DEFAULTS table missing from webTelemetry.ts"
    web_defaults = {
        profile: value == "true"
        for profile, value in re.findall(r"(\w+):\s*(true|false)", block.group(1))
    }
    assert web_defaults == {
        profile.value: profile_default("telemetry", profile) for profile in ConfigProfile
    }


def test_telemetry_true_with_blank_directory_is_refused_in_production() -> None:
    with pytest.raises(ConfigRefused) as caught:
        production_settings(telemetry=True, telemetry_dir="")
    assert refusal_code(caught) == "production_telemetry_dir_missing"


def test_production_requires_at_least_one_allowed_origin() -> None:
    for origins in ("", "   ", ","):
        with pytest.raises(ConfigRefused) as caught:
            production_settings(allowed_origins=origins)
        assert refusal_code(caught) == "production_origins_missing"


def test_invalid_origins_are_refused_in_every_profile() -> None:
    for origins in (
        "tea.example.com",
        "ftp://tea.example.com",
        "https://tea.example.com/path",
        "https://tea.example.com?q=1",
    ):
        with pytest.raises(ConfigRefused) as caught:
            make_settings(allowed_origins=origins)
        assert refusal_code(caught) == "invalid_origin"


def test_allowed_origins_are_normalized_and_listed() -> None:
    settings = make_settings(
        environment="development", allowed_origins=f" {ORIGIN}/ , http://127.0.0.1:5173/ "
    )
    assert settings.allowed_origins == f"{ORIGIN},http://127.0.0.1:5173"
    assert settings.origin_list == frozenset({ORIGIN, "http://127.0.0.1:5173"})


def test_origins_without_an_explicit_environment_do_not_infer_development() -> None:
    with pytest.raises(ConfigRefused) as caught:
        make_settings(allowed_origins=ORIGIN)
    assert refusal_code(caught) == "environment_required"


def test_explicit_development_environment_with_origins_is_accepted() -> None:
    settings = make_settings(environment="development", allowed_origins=ORIGIN)
    assert settings.origin_list == frozenset({ORIGIN})


def test_explicit_environment_from_env_file_resolves_origins(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for name in ("ENVIRONMENT", "ALLOWED_ORIGINS"):
        monkeypatch.delenv(name, raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"DATABASE_URL={LOCAL_URL}\nSECRETS_KEY={VALID_KEY}\n"
        f"ENVIRONMENT=development\nALLOWED_ORIGINS={ORIGIN}\n",
        encoding="utf-8",
    )
    settings = Settings(_env_file=env_file)
    assert settings.environment == "development"
    assert settings.origin_list == frozenset({ORIGIN})


def test_production_rejects_the_template_secrets_key_without_echoing_it() -> None:
    placeholder = "CHANGE_ME_generate_with_python_secrets_token_urlsafe_48"
    with pytest.raises(ConfigRefused) as caught:
        production_settings(secrets_key=placeholder)
    assert refusal_code(caught) == "secrets_key_placeholder"
    assert placeholder not in str(caught.value)


def test_short_secrets_key_refusal_remains_typed_and_secret_safe() -> None:
    with pytest.raises(SecretsKeyTooShort) as caught:
        make_settings(secrets_key="short-secret-value")
    assert "short-secret-value" not in str(caught.value)


def test_database_direct_url_must_name_the_same_database() -> None:
    with pytest.raises(ConfigRefused) as caught:
        make_settings(database_direct_url="postgresql://user:pw@localhost:5432/other_database")
    assert refusal_code(caught) == "database_url_mismatch"


def test_pooler_and_direct_url_with_the_same_database_are_accepted() -> None:
    settings = production_settings()
    assert str(settings.database_direct_url) == DIRECT_URL


def test_test_database_must_not_alias_the_development_database() -> None:
    with pytest.raises(ConfigRefused) as caught:
        make_settings(
            environment="development",
            test_database_url="postgresql://user:pw@127.0.0.1:5432/dailytea",
        )
    assert refusal_code(caught) == "test_database_aliases_app_database"


def test_disposable_test_database_with_its_own_name_is_accepted() -> None:
    settings = make_settings(
        environment="development",
        test_database_url="postgresql://user:pw@localhost:5432/dailytea_test",
    )
    assert settings.test_database_url is not None


def test_api_host_is_declared_and_read_from_its_tdt_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TDT_API_HOST", "0.0.0.2")
    settings = make_settings()
    assert settings.api_host == "0.0.0.2"
    monkeypatch.delenv("TDT_API_HOST")
    assert make_settings().api_host == "127.0.0.1"


@pytest.mark.parametrize("bad_host", ["", "   ", "http://0.0.0.0", "0.0.0.0/path"])
def test_api_host_rejects_empty_or_url_values(bad_host: str) -> None:
    with pytest.raises((ValidationError, ConfigRefused)):
        make_settings(api_host=bad_host)


def test_main_binds_the_declared_api_host(monkeypatch: pytest.MonkeyPatch) -> None:
    from app import main as main_module

    settings = make_settings(api_host="0.0.0.2")
    fake_app = SimpleNamespace(state=SimpleNamespace(settings=settings))
    called: dict[str, Any] = {}

    def fake_run(app: Any, **kwargs: Any) -> None:
        called["app"] = app
        called.update(kwargs)

    monkeypatch.setattr(main_module, "create_app", lambda: fake_app)
    monkeypatch.setattr(main_module, "uvicorn", SimpleNamespace(run=fake_run))
    main_module.main()
    assert called["host"] == "0.0.0.2"
    assert called["app"] is fake_app


def test_hard_finite_bounds_stay_enforced_when_optional_telemetry_is_off() -> None:
    with pytest.raises(ValidationError):
        production_settings(telemetry=False, max_avatar_bytes=0)
    with pytest.raises(ValidationError):
        production_settings(telemetry=False, max_avatar_bytes=10 * 1024 * 1024 + 1)
    with pytest.raises(ValidationError):
        production_settings(telemetry=False, edition_pages_max=0)


def test_dead_cap_and_retention_settings_are_gone() -> None:
    for name in (
        "max_item_versions_per_edition",
        "max_layout_bytes",
        "max_source_config_bytes",
        "max_sources_per_user",
        "cut_retention_days",
    ):
        assert name not in Settings.model_fields


def test_env_example_is_a_bootable_development_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    for name in list(__import__("os").environ):
        if name.startswith(("TDT_", "DATABASE_", "SECRETS_KEY", "ENVIRONMENT", "ALLOWED_")):
            monkeypatch.delenv(name, raising=False)
    settings = Settings(_env_file=repo_root / ".env.example")
    assert settings.environment == "development"
    assert settings.api_host == "127.0.0.1"


def test_env_file_foreign_tdt_names_for_frontend_and_compose_are_allowed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for name in list(__import__("os").environ):
        if name.startswith(("TDT_", "DATABASE_", "SECRETS_KEY", "ENVIRONMENT")):
            monkeypatch.delenv(name, raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                f"DATABASE_URL={LOCAL_URL}",
                f"SECRETS_KEY={VALID_KEY}",
                "TDT_VAULT_PATH=../harness-local/vault",
                "TDT_VAULT_HOST_PATH=./harness-local/vault",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    settings = Settings(_env_file=env_file)
    assert settings.environment == "development"
