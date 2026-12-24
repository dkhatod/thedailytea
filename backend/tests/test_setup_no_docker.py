"""The documented no-Docker setup path: `--test-db skip` must leave the suite green.

A fresh cloud-DB checkout runs `make setup --test-db skip`; TEST_DATABASE_URL is unset, so
only `slow`-marked database tests may skip. Pure tests (including the settings-only account and
connections rules) must not touch the test database, and an unmarked database dependency must fail
even when CI has a TEST_DATABASE_URL set.

Red-first witness: the three modules below failed with 11 failed + 9 errors before pure settings
were separated from the disposable test database, and the collection guard catches the unmarked
database test while a real database is available.
"""

from __future__ import annotations

import os
import sys
import textwrap
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace

import pytest
from harness.core import proc
from scripts import setup

from app.export_openapi import DEAD_URL
from tests import db_urls
from tests.support import app_settings

REPO = Path(__file__).resolve().parents[2]
WITNESS_FILES = (
    "backend/tests/test_account.py",
    "backend/tests/test_connections_rules.py",
    "backend/tests/test_weather_nul.py",
)


def test_documented_no_docker_pytest_path_is_green_without_test_database(tmp_path: Path) -> None:
    """Run the three witness modules with no TEST_DATABASE_URL and no readable .env."""
    script = textwrap.dedent(
        """
        import pathlib
        import sys

        import pytest
        import tests.db_urls as db_urls

        db_urls.ENV_FILE = pathlib.Path(sys.argv[1])
        raise SystemExit(pytest.main(["-q", "-rs", "--tb=short", *sys.argv[2:]]))
        """
    )
    env = {key: value for key, value in os.environ.items() if key != "TEST_DATABASE_URL"}
    env["PYTHONPATH"] = os.pathsep.join(
        filter(None, (str(REPO / "backend"), env.get("PYTHONPATH")))
    )
    result = proc.run(
        [sys.executable, "-c", script, str(tmp_path / "missing.env"), *WITNESS_FILES],
        cwd=REPO,
        env=env,
        timeout=120,
    )
    combined = result.stdout + result.stderr
    assert result.code == 0, combined
    assert "passed" in combined
    assert (
        "test_weather_nul.py::test_a_weather_label_with_a_nul_is_refused_and_not_stored" in combined
    )
    assert "no TEST_DATABASE_URL" in combined
    assert "failed" not in combined


def test_pure_settings_do_not_ask_for_the_test_database(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail() -> str:
        raise AssertionError("pure settings asked for TEST_DATABASE_URL")

    monkeypatch.setattr("tests.support.db_url", fail)
    settings = app_settings(database_url=DEAD_URL)
    assert settings.database_url.hosts()[0]["host"] == "localhost"
    assert settings.database_url.hosts()[0]["port"] == 1


def _fake_item(
    nodeid: str,
    fixturenames: list[str],
    definitions: Mapping[str, Sequence[object]] | None = None,
    *,
    slow: bool = False,
) -> SimpleNamespace:
    return SimpleNamespace(
        nodeid=nodeid,
        fixturenames=fixturenames,
        _fixtureinfo=SimpleNamespace(name2fixturedefs=definitions or {}),
        get_closest_marker=lambda name: object() if slow and name == "slow" else None,
    )


def test_unmarked_database_fixture_test_is_rejected_even_with_a_test_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql://u:p@localhost:5432/tdt_test")
    chain = {"client": (SimpleNamespace(argnames=("database",)),)}
    wrong = _fake_item("tests/test_x.py::test_db", ["client"], chain)
    allowed = _fake_item("tests/test_y.py::test_slow_db", ["client"], chain, slow=True)
    pure = _fake_item("tests/test_z.py::test_pure", ["tmp_path"])
    assert db_urls.unmarked_database_items([wrong, allowed, pure]) == [wrong]


def _choices(*, test_db: str, test_url: str = "") -> setup.Choices:
    return setup.Choices(
        app_db=setup.APP_DB_CLOUD,
        test_db=test_db,
        test_db_explicit=True,
        local={"user": "u", "password": "p", "db": "d", "port": "5432"},
        cloud_url="",
        direct_url="",
        test_url=test_url,
    )


def test_setup_verify_uses_the_chosen_test_database_not_a_stale_shell_value(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql://stale:stale@localhost:5432/stale")
    monkeypatch.setattr(setup.shutil, "which", lambda name: "/usr/bin/uv")
    calls: list[tuple[list[str], dict[str, object]]] = []

    class Done:
        returncode = 0
        stdout = ""
        stderr = ""

    def run(argv: list[str], **kwargs: object) -> Done:
        calls.append((argv, kwargs))
        return Done()

    monkeypatch.setattr(setup.subprocess, "run", run)

    assert setup.verify(setup.Report(), full=False, choices=_choices(test_db=setup.TEST_DB_SKIP))
    tests_env = next(kwargs["env"] for argv, kwargs in calls if "pytest" in argv)
    assert isinstance(tests_env, dict)
    assert "TEST_DATABASE_URL" not in tests_env
    assert "slow suite skipped" in capsys.readouterr().out

    calls.clear()
    chosen = "postgresql://u:p@db.example/test"
    assert setup.verify(
        setup.Report(), full=False, choices=_choices(test_db=setup.TEST_DB_URL, test_url=chosen)
    )
    tests_env = next(kwargs["env"] for argv, kwargs in calls if "pytest" in argv)
    assert isinstance(tests_env, dict)
    assert tests_env["TEST_DATABASE_URL"] == chosen


def _collect_guard_probe(tmp_path: Path, name: str, source: str) -> proc.Ran:
    (tmp_path / name).write_text(textwrap.dedent(source), encoding="utf-8")
    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(
            filter(None, (str(REPO / "backend"), os.environ.get("PYTHONPATH")))
        ),
        "TEST_DATABASE_URL": "postgresql://u:p@localhost:5432/tdt_test",
    }
    return proc.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "--collect-only",
            "-p",
            "tests.db_urls",
            f"--rootdir={tmp_path}",
            "-o",
            "addopts=",
            str(tmp_path / name),
        ],
        cwd=REPO,
        env=env,
        timeout=60,
    )


def test_collection_guard_emits_a_clean_error_and_allows_the_slow_control(tmp_path: Path) -> None:
    unmarked = _collect_guard_probe(
        tmp_path,
        "test_unmarked.py",
        """
        import pytest

        @pytest.fixture()
        def database():
            raise AssertionError("unused")

        @pytest.fixture()
        def client(database):
            return None

        def test_unmarked_db(client):
            pass
        """,
    )
    combined = unmarked.stdout + unmarked.stderr
    assert unmarked.code == 4, combined
    assert "INTERNALERROR" not in combined
    assert "test_unmarked.py::test_unmarked_db" in combined
    assert "mark them `slow`" in combined

    slow = _collect_guard_probe(
        tmp_path,
        "test_slow.py",
        """
        import pytest

        pytestmark = pytest.mark.slow

        @pytest.fixture()
        def database():
            raise AssertionError("unused")

        @pytest.fixture()
        def client(database):
            return None

        def test_slow_db(client):
            pass
        """,
    )
    assert slow.code == 0, slow.stdout + slow.stderr
    assert "test_slow.py::test_slow_db" in slow.stdout
