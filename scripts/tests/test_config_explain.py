"""`make config` answers every Settings key: default, type, what it changes, where it lives.

The repo rule is that a setting changes a perceptible outcome, has a good default and takes one
sentence to explain. That rule is only checkable if the table comes from the model itself, not
from a second hand-written list: a key added to `Settings` with no description must show up as
MISSING, never disappear and never get an invented sentence.

So the tests here read sources outside the tool:

- the key count is `Settings.model_fields`, not a number copied into this file;
- the description in a row is the field's own `description`;
- a model that cannot be read exits 2 with `NOT MEASURED`, so a broken import is not an empty table
  that looks green;
- a field with no description lands in the `MISSING` list, proved on a fake model so the path stays
  live when today's model has none.
"""

from __future__ import annotations

import sys
from enum import Enum
from pathlib import Path
from types import SimpleNamespace
from typing import Any, ClassVar, get_args

import pytest
from pydantic import SecretStr, ValidationError
from pydantic_core import PydanticUndefined

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "backend"))

import config_explain  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402

from app.config import Settings  # noqa: E402


def _run(
    *args: str, env: dict[str, str] | None = None, script: Path | None = None
) -> tuple[int, str, str]:
    target = script or REPO / "scripts" / "config_explain.py"
    ran = proc.run([sys.executable, str(target), *args], env=env, timeout=60)
    return ran.code, str(ran.stdout), str(ran.stderr)


def test_table_covers_every_settings_key_from_the_model() -> None:
    rows = config_explain.rows_for(Settings)
    assert len(rows) == len(Settings.model_fields)
    assert {row.key for row in rows} == set(Settings.model_fields)


def test_a_known_key_row_carries_the_fields_own_default_type_and_description() -> None:
    rows = {row.key: row for row in config_explain.rows_for(Settings)}
    row = rows["edition_pages_max"]
    field = Settings.model_fields["edition_pages_max"]
    assert row.default == "100"
    assert row.type == "int"
    assert row.description == field.description
    assert row.source == "backend/app/config_caps.py:edition_pages_max"
    assert row.description and "page ceiling" in row.description


def test_inherited_connection_fields_name_their_own_file() -> None:
    rows = {row.key: row for row in config_explain.rows_for(Settings)}
    assert rows["public_base_url"].source == "backend/app/config_connections.py:public_base_url"


def test_required_fields_say_so_instead_of_showing_undefined() -> None:
    rows = {row.key: row for row in config_explain.rows_for(Settings)}
    assert rows["database_url"].default == "(required)"
    assert rows["secrets_key"].default == "(required)"


def test_a_key_with_no_description_is_listed_missing_not_given_a_sentence() -> None:
    class FakeModel:
        undocumented: str
        model_fields: ClassVar[dict[str, Any]] = {
            "undocumented": SimpleNamespace(
                description=None, default=PydanticUndefined, annotation=str, validation_alias=None
            )
        }

    rows = config_explain.rows_for(FakeModel)
    assert config_explain.missing(rows) == ["undocumented"]
    assert rows[0].description is None
    table = config_explain.render_table(rows)
    assert "MISSING" in table
    assert "undocumented" in table


def test_the_real_missing_list_is_exactly_the_fields_without_a_description() -> None:
    rows = config_explain.rows_for(Settings)
    expected = [
        name
        for name, field in Settings.model_fields.items()
        if not (field.description or "").strip()
    ]
    assert config_explain.missing(rows) == expected
    table = config_explain.render_table(rows)
    for name in expected:
        assert f"{name} (" in table


def test_table_prints_every_column_for_every_key() -> None:
    code, out, err = _run()
    assert code == 0, err
    for key in Settings.model_fields:
        assert key in out
    assert "MISSING" in out
    assert "edition_pages_max" in out
    assert "backend/app/config_caps.py:edition_pages_max" in out


def test_one_key_prints_env_var_default_type_source_and_sentence() -> None:
    code, out, err = _run("--key", "edition_pages_max")
    assert code == 0, err
    assert "env: EDITION_PAGES_MAX\n" in out
    assert "TDT_EDITION_PAGES_MAX" not in out, "only the name pydantic really reads is printed"
    assert "default: 100" in out
    assert "type: int" in out
    assert "source: backend/app/config_caps.py:edition_pages_max" in out
    assert "page ceiling" in out


def test_env_names_are_the_alias_choices_plus_the_field_name_only() -> None:
    """An `AliasChoices` field reads its declared names and its own; a bare field reads its own."""
    code, out, err = _run("--key", "telemetry_dir")
    assert code == 0, err
    assert "env: TDT_TELEMETRY_DIR, TELEMETRY_DIR\n" in out
    code, out, err = _run("--key", "secrets_key")
    assert code == 0, err
    assert "env: SECRETS_KEY\n" in out
    assert "TDT_SECRETS_KEY" not in out


def _moved_env_value(key: str, field: Any, tmp_path: Path) -> str:
    """A valid env value for the field that differs from its default."""
    explicit: dict[str, str] = {
        "database_url": "postgresql://moved:p@localhost/db",
        "secrets_key": "y" * 40,
        "database_direct_url": "postgresql://moved:p@localhost:5433/db",
        "test_database_url": "postgresql://u:p@localhost/moved-test",
        "signup_mode": "invite",
        "allowed_origins": "https://tea.example.com",
        "timezone": "Europe/Paris",
        "telemetry": "false",
        "telemetry_dir": str(tmp_path / "performance"),
        "telemetry_kinds": "jobs,http",
        "public_base_url": "https://tea.example.com",
        "spotify_client_id": "moved-spotify-client",
        "spotify_client_secret": "moved-spotify-secret",
        "environment": "test",
        "engine_revision": "moved-engine",
    }
    if key in explicit:
        return explicit[key]
    annotation = field.annotation
    if annotation is int:
        return str(field.default + 1)
    if annotation is bool:
        return "false" if field.default else "true"
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        return str(next(m.value for m in annotation if m != field.default))
    if annotation is Path or Path in get_args(annotation):
        return str(tmp_path)
    if annotation is str:
        return f"moved-{key}"
    raise AssertionError(f"no env value rule for Settings field {key!r} ({annotation!r})")


def _value_of(settings: Settings, key: str) -> Any:
    """Comparable value: secrets unwrapped, paths/URLs/enums as strings, ints as ints."""
    value = getattr(settings, key)
    if isinstance(value, SecretStr):
        return value.get_secret_value()
    if value is None or isinstance(value, int):
        return value
    return str(value)


def test_the_printed_env_names_are_the_ones_settings_reads(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Honour the claim against every field of the real model.

    For each field, every env name `config_explain._env_names` prints sets the field from its
    env var, and an unprinted `TDT_<FIELD>` does not. A field the helper gives no env name is
    skipped by the helper's own rule.
    """
    required = {
        "DATABASE_URL": "postgresql://u:p@localhost/db",
        "SECRETS_KEY": "x" * 32,
        "ENVIRONMENT": "development",
    }

    def restore(name: str) -> None:
        if name in required:
            monkeypatch.setenv(name, required[name])
        else:
            monkeypatch.delenv(name, raising=False)

    for key, field in Settings.model_fields.items():
        for name in set(config_explain._env_names(key, field)) | {f"TDT_{key.upper()}"}:
            monkeypatch.delenv(name, raising=False)
    for name, value in required.items():
        monkeypatch.setenv(name, value)
    baseline = Settings(_env_file=None)

    checked = 0
    skipped: list[str] = []
    for key, field in Settings.model_fields.items():
        printed = config_explain._env_names(key, field)
        if not printed:
            skipped.append(key)
            continue
        checked += 1
        moved = _moved_env_value(key, field, tmp_path)
        companion = {"CREDIT_OPTOUT_ACKNOWLEDGED": "true"} if key == "credit_display" else {}
        expected = (
            not field.default
            if field.annotation is bool
            else field.default + 1
            if field.annotation is int
            else moved
        )
        for env_name in printed:
            monkeypatch.setenv(env_name, moved)
            for name, value in companion.items():
                monkeypatch.setenv(name, value)
            try:
                settings = Settings(_env_file=None)
            finally:
                restore(env_name)
                for name in companion:
                    restore(name)
            assert _value_of(settings, key) == expected, (
                f"{key}: printed env name {env_name} did not set the field to {expected!r}"
            )
            assert _value_of(settings, key) != _value_of(baseline, key), (
                f"{key}: printed env name {env_name} did not move the field off its baseline"
            )
        unprinted = f"TDT_{key.upper()}"
        if unprinted not in printed:
            monkeypatch.setenv(unprinted, moved)
            try:
                try:
                    ignored = Settings(_env_file=None)
                except ValidationError:
                    assert unprinted not in Settings.tdt_env_names()
                else:
                    assert _value_of(ignored, key) == _value_of(baseline, key), (
                        f"{key}: unprinted {unprinted} changed the field"
                    )
            finally:
                restore(unprinted)
    assert checked + len(skipped) == len(Settings.model_fields)
    assert checked > 0


def test_an_unknown_key_exits_one_and_is_not_a_model_failure() -> None:
    code, out, err = _run("--key", "not_a_setting")
    assert code == 1
    assert "no such key" in err
    assert "NOT MEASURED" not in err + out


def test_running_does_not_construct_settings_or_need_credentials() -> None:
    """Importing the class is not starting the app: no DATABASE_URL, SECRETS_KEY, or .env."""
    env = {"PATH": "/usr/bin:/bin", "HOME": str(REPO)}
    code, out, err = _run("--key", "secrets_key", env=env)
    assert code == 0, err
    assert "default: (required)" in out
    assert "NOT MEASURED" not in err


def test_profile_view_shows_the_effective_profile_default() -> None:
    dev_code, dev_out, dev_err = _run("--profile", "development", "--key", "telemetry")
    assert dev_code == 0, dev_err
    assert "profile: development" in dev_out
    assert "default: True" in dev_out

    prod_code, prod_out, prod_err = _run("--profile", "production", "--key", "telemetry")
    assert prod_code == 0, prod_err
    assert "profile: production" in prod_out
    assert "default: False" in prod_out


def test_an_unknown_profile_exits_two_as_not_measured() -> None:
    code, out, err = _run("--profile", "staging")
    assert code == 2
    assert "NOT MEASURED" in err
    assert out == ""


def test_env_example_parity_check_accepts_the_repository_template() -> None:
    code, out, err = _run("--check-env-example")
    assert code == 0, out + err
    assert "env example" in out.lower()


def test_env_example_parity_check_reports_a_dead_key_and_a_missing_field(
    tmp_path: Path,
) -> None:
    template = tmp_path / ".env.example"
    template.write_text("DATABASE_URL=postgresql://u:p@localhost/db\nDEAD_SETTING=1\n")
    code, out, err = _run("--check-env-example", str(template))
    assert code == 1
    problem = out + err
    assert "DEAD_SETTING" in problem
    assert "SECRETS_KEY" in problem


def test_an_unreadable_model_is_not_measured_and_exits_two(tmp_path: Path) -> None:
    """A model that raises on import is a refusal, never an empty table that reads green."""
    script = tmp_path / "scripts" / "config_explain.py"
    script.parent.mkdir(parents=True)
    script.write_text((REPO / "scripts" / "config_explain.py").read_text())
    broken = tmp_path / "backend" / "app"
    broken.mkdir(parents=True)
    (broken / "__init__.py").write_text("")
    (broken / "config.py").write_text('raise RuntimeError("broken settings model")\n')
    code, out, err = _run(script=script)
    assert code == 2
    assert "NOT MEASURED" in err
    assert out == ""
