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

import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any, ClassVar

from pydantic_core import PydanticUndefined

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "backend"))

import config_explain  # noqa: E402  # pyrefly: ignore[missing-import]

from app.config import Settings  # noqa: E402


def _run(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - our own script, fixed argv, no shell
        [sys.executable, str(REPO / "scripts" / "config_explain.py"), *args],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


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
    assert row.source == "backend/app/config.py:edition_pages_max"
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
    result = _run()
    assert result.returncode == 0, result.stderr
    for key in Settings.model_fields:
        assert key in result.stdout
    assert "MISSING" in result.stdout
    assert "edition_pages_max" in result.stdout
    assert "backend/app/config.py:edition_pages_max" in result.stdout


def test_one_key_prints_env_var_default_type_source_and_sentence() -> None:
    result = _run("--key", "edition_pages_max")
    assert result.returncode == 0, result.stderr
    assert "EDITION_PAGES_MAX" in result.stdout
    assert "TDT_EDITION_PAGES_MAX" in result.stdout
    assert "default: 100" in result.stdout
    assert "type: int" in result.stdout
    assert "source: backend/app/config.py:edition_pages_max" in result.stdout
    assert "page ceiling" in result.stdout


def test_an_unknown_key_exits_one_and_is_not_a_model_failure() -> None:
    result = _run("--key", "not_a_setting")
    assert result.returncode == 1
    assert "no such key" in result.stderr
    assert "NOT MEASURED" not in result.stderr + result.stdout


def test_running_does_not_construct_settings_or_need_credentials() -> None:
    """Importing the class is not starting the app: no DATABASE_URL, SECRETS_KEY, or .env."""
    env = {"PATH": "/usr/bin:/bin", "HOME": str(REPO)}
    result = _run("--key", "secrets_key", env=env)
    assert result.returncode == 0, result.stderr
    assert "default: (required)" in result.stdout
    assert "NOT MEASURED" not in result.stderr


def test_an_unreadable_model_is_not_measured_and_exits_two(tmp_path: Path) -> None:
    """A model that raises on import is a refusal, never an empty table that reads green."""
    script = tmp_path / "scripts" / "config_explain.py"
    script.parent.mkdir(parents=True)
    script.write_text((REPO / "scripts" / "config_explain.py").read_text())
    broken = tmp_path / "backend" / "app"
    broken.mkdir(parents=True)
    (broken / "__init__.py").write_text("")
    (broken / "config.py").write_text('raise RuntimeError("broken settings model")\n')
    result = subprocess.run(  # noqa: S603 - the copied script, fixed argv, no shell
        [sys.executable, str(script)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert "NOT MEASURED" in result.stderr
    assert result.stdout == ""
