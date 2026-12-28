"""The fixture/hook closure helper: AST attribution of changed fixtures to their tests."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.test_visibility import fixture_closure, fixture_graph  # noqa: E402

TOML = '[tool.tdt.visibility]\npath_roots = ["backend/", ""]\nscan_roots = ["backend"]\n'

CONFTEST = """\
from tests.db_urls import pytest_collection_modifyitems, pytest_runtest_setup
from tests.db_workers import pytest_configure
from tests.fixtures_app import api, client
from tests.fixtures_db import database, session
from tests.fixtures_isolation import autoenv
from tests.fixtures_misc import pin, web
"""

FIXTURES_DB = """\
import pytest


@pytest.fixture()
def database():
    return 1


@pytest.fixture()
def session(database):
    return database


def helper():
    return 2
"""

FIXTURES_APP = """\
import pytest


@pytest.fixture()
def api(database):
    return database


@pytest.fixture()
def client(api):
    return api
"""

FIXTURES_MISC = """\
import pytest


@pytest.fixture()
def pin():
    return 1


@pytest.fixture()
def web():
    return 2
"""

FIXTURES_ISOLATION = """\
import pytest


@pytest.fixture(autouse=True)
def autoenv():
    return None
"""

DB_URLS = """\
def pytest_collection_modifyitems(items):
    return None


def pytest_runtest_setup(item):
    return None
"""

DB_WORKERS = """\
def pytest_configure(config):
    return None
"""

TEST_DB = """\
import pytest


def test_uses_db(database):
    assert database


class TestThing:
    def test_uses_client(self, client):
        assert client


@pytest.fixture()
def local_fx(session):
    return session


def test_local(local_fx):
    assert local_fx
"""

TEST_SESSION = """\
def test_session_only(session):
    assert session
"""

TEST_WEB = """\
def test_web_only(web):
    assert web
"""

TEST_PIN = """\
import pytest

pytestmark = pytest.mark.usefixtures("pin")


def test_pinned():
    assert True


def test_plain():
    assert True
"""

TEST_PURE = """\
def test_pure():
    assert True
"""


def _write(root: Path, rel: str, text: str) -> None:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _repo(tmp_path: Path, **extra: str) -> Path:
    root = tmp_path / "repo"
    _write(root, "pyproject.toml", TOML)
    files = {
        "backend/tests/conftest.py": CONFTEST,
        "backend/tests/fixtures_db.py": FIXTURES_DB,
        "backend/tests/fixtures_app.py": FIXTURES_APP,
        "backend/tests/fixtures_misc.py": FIXTURES_MISC,
        "backend/tests/fixtures_isolation.py": FIXTURES_ISOLATION,
        "backend/tests/db_urls.py": DB_URLS,
        "backend/tests/db_workers.py": DB_WORKERS,
        "backend/tests/test_db_alpha.py": TEST_DB,
        "backend/tests/test_session_only.py": TEST_SESSION,
        "backend/tests/test_web_only.py": TEST_WEB,
        "backend/tests/test_usefixtures.py": TEST_PIN,
        "backend/tests/test_plain.py": TEST_PURE,
    }
    for rel, text in (extra or files).items():
        _write(root, rel, text)
    return root


def _line(root: Path, rel: str, needle: str) -> int:
    for number, text in enumerate((root / rel).read_text(encoding="utf-8").splitlines(), 1):
        if needle in text:
            return number
    raise AssertionError(f"{needle!r} not in {rel}")


def test_closure_maps_transitive_local_and_usefixtures_dependencies(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    closure = fixture_closure.build(root)
    assert "backend/tests/conftest.py" in closure.conftests
    assert "backend/tests/fixtures_db.py" in closure.fixture_modules
    assert "autoenv" in closure.fixture_sources
    assert closure.shadows == ()
    assert closure.nodeid_closures["backend/tests/test_db_alpha.py::test_uses_db"] == ("database",)
    assert set(
        closure.nodeid_closures["backend/tests/test_db_alpha.py::TestThing::test_uses_client"]
    ) == {
        "api",
        "client",
        "database",
    }
    assert set(closure.nodeid_closures["backend/tests/test_db_alpha.py::test_local"]) == {
        "database",
        "local_fx",
        "session",
    }
    assert closure.nodeid_closures["backend/tests/test_usefixtures.py::test_pinned"] == ("pin",)
    assert closure.nodeid_closures["backend/tests/test_plain.py::test_pure"] == ()
    assert set(closure.tests_by_fixture["web"]) == {"backend/tests/test_web_only.py::test_web_only"}
    assert set(closure.tests_by_fixture["database"]) >= {
        "backend/tests/test_db_alpha.py::test_uses_db",
        "backend/tests/test_session_only.py::test_session_only",
    }


def test_changed_fixture_body_selects_only_reaching_test_files(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    closure = fixture_closure.build(root)
    web_line = _line(root, "backend/tests/fixtures_misc.py", "return 2")
    decision = closure.decide_path("backend/tests/fixtures_misc.py", [web_line])
    assert decision is not None
    assert decision.fail_closed is False
    assert decision.symbols == ("web",)
    assert decision.tests == ("backend/tests/test_web_only.py",)
    db_line = _line(root, "backend/tests/fixtures_db.py", "def database")
    db_decision = closure.decide_path("backend/tests/fixtures_db.py", [db_line + 1])
    assert db_decision is not None and not db_decision.fail_closed
    assert db_decision.symbols == ("database",)
    assert db_decision.tests == (
        "backend/tests/test_db_alpha.py",
        "backend/tests/test_session_only.py",
    )


def test_changed_conftest_import_selects_fixture_closure(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    closure = fixture_closure.build(root)
    line = _line(root, "backend/tests/conftest.py", "from tests.fixtures_db import")
    decision = closure.decide_path("backend/tests/conftest.py", [line])
    assert decision is not None and not decision.fail_closed
    assert set(decision.symbols) == {"database", "session"}
    assert decision.tests == (
        "backend/tests/test_db_alpha.py",
        "backend/tests/test_session_only.py",
    )


def test_changed_hooks_follow_the_marker_and_worker_policies(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    closure = fixture_closure.build(root)
    marker = closure.decide_path(
        "backend/tests/db_urls.py",
        [_line(root, "backend/tests/db_urls.py", "return None")],
    )
    assert marker is not None and not marker.fail_closed
    assert marker.symbols == ("pytest_collection_modifyitems",)
    assert marker.tests == (
        "backend/tests/test_db_alpha.py",
        "backend/tests/test_session_only.py",
    )
    worker = closure.decide_path(
        "backend/tests/db_workers.py",
        [_line(root, "backend/tests/db_workers.py", "return None")],
    )
    assert worker is not None and not worker.fail_closed
    assert "backend/tests/test_web_only.py" in worker.tests
    assert "backend/tests/test_usefixtures.py" in worker.tests
    assert "backend/tests/test_plain.py" not in worker.tests


def test_autouse_unknown_hook_and_helper_lines_fail_closed_to_the_fanout(
    tmp_path: Path,
) -> None:
    root = _repo(tmp_path)
    closure = fixture_closure.build(root)
    autouse = closure.decide_path(
        "backend/tests/fixtures_isolation.py",
        [_line(root, "backend/tests/fixtures_isolation.py", "return None")],
    )
    assert autouse is not None and autouse.fail_closed
    assert "autouse" in autouse.reason
    assert autouse.selected == autouse.fanout
    assert "backend/tests/test_plain.py" in autouse.fanout
    preview = closure.preview(
        {
            "backend/tests/fixtures_isolation.py": [
                _line(root, "backend/tests/fixtures_isolation.py", "return None")
            ]
        }
    )
    assert preview.fail_closed
    assert set(preview.tests) == set(autouse.fanout)
    helper = closure.decide_path(
        "backend/tests/fixtures_db.py",
        [_line(root, "backend/tests/fixtures_db.py", "return 2")],
    )
    assert helper is not None and helper.fail_closed
    assert "unattributed" in helper.reason
    assert "backend/tests/test_plain.py" in helper.fanout
    root2 = _repo(
        tmp_path / "second",
        **{
            "backend/tests/conftest.py": CONFTEST + "\n\ndef pytest_custom(config):\n    pass\n",
            "backend/tests/fixtures_db.py": FIXTURES_DB,
            "backend/tests/fixtures_app.py": FIXTURES_APP,
            "backend/tests/fixtures_misc.py": FIXTURES_MISC,
            "backend/tests/fixtures_isolation.py": FIXTURES_ISOLATION,
            "backend/tests/db_urls.py": DB_URLS,
            "backend/tests/db_workers.py": DB_WORKERS,
            "backend/tests/test_db_alpha.py": TEST_DB,
            "backend/tests/test_session_only.py": TEST_SESSION,
            "backend/tests/test_web_only.py": TEST_WEB,
            "backend/tests/test_usefixtures.py": TEST_PIN,
            "backend/tests/test_plain.py": TEST_PURE,
        },
    )
    unknown = fixture_closure.build(root2).decide_path(
        "backend/tests/conftest.py",
        [_line(root2, "backend/tests/conftest.py", "def pytest_custom") + 1],
    )
    assert unknown is not None and unknown.fail_closed
    assert "unknown hook" in unknown.reason


def test_a_new_fixture_module_is_discovered_without_a_list(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        **{
            "backend/tests/conftest.py": CONFTEST + "\nfrom tests.fresh_fixtures import fresh\n",
            "backend/tests/fixtures_db.py": FIXTURES_DB,
            "backend/tests/fixtures_app.py": FIXTURES_APP,
            "backend/tests/fixtures_misc.py": FIXTURES_MISC,
            "backend/tests/fixtures_isolation.py": FIXTURES_ISOLATION,
            "backend/tests/db_urls.py": DB_URLS,
            "backend/tests/db_workers.py": DB_WORKERS,
            "backend/tests/fresh_fixtures.py": (
                "import pytest\n\n"
                + "@pytest.fixture()\n"
                + "def fresh():\n"
                + "    return 3\n\n"
                + "def soft_helper():\n"
                + "    return 4\n"
            ),
            "backend/tests/test_fresh.py": "def test_fresh_only(fresh):\n    assert fresh\n",
        },
    )
    closure = fixture_closure.build(root)
    assert "backend/tests/fresh_fixtures.py" in closure.fixture_modules
    assert closure.tests_by_fixture["fresh"] == ("backend/tests/test_fresh.py::test_fresh_only",)
    fresh_line = _line(root, "backend/tests/fresh_fixtures.py", "return 3")
    decision = closure.decide_path("backend/tests/fresh_fixtures.py", [fresh_line])
    assert decision is not None and not decision.fail_closed
    assert decision.tests == ("backend/tests/test_fresh.py",)
    soft = closure.decide_path(
        "backend/tests/fresh_fixtures.py",
        [_line(root, "backend/tests/fresh_fixtures.py", "return 4")],
    )
    assert soft is not None and soft.fail_closed


def test_nested_conftest_shadow_is_detected_and_fails_closed(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        **{
            "backend/tests/conftest.py": CONFTEST,
            "backend/tests/fixtures_db.py": FIXTURES_DB,
            "backend/tests/fixtures_app.py": FIXTURES_APP,
            "backend/tests/fixtures_misc.py": FIXTURES_MISC,
            "backend/tests/fixtures_isolation.py": FIXTURES_ISOLATION,
            "backend/tests/db_urls.py": DB_URLS,
            "backend/tests/db_workers.py": DB_WORKERS,
            "backend/tests/sub/conftest.py": (
                "import pytest\n\n" + "@pytest.fixture()\n" + "def database():\n" + "    return 9\n"
            ),
            "backend/tests/sub/test_sub.py": "def test_sub(database):\n    assert database\n",
        },
    )
    closure = fixture_closure.build(root)
    assert any("sub/conftest.py" in shadow and "database" in shadow for shadow in closure.shadows)
    decision = closure.decide_path(
        "backend/tests/sub/conftest.py",
        [_line(root, "backend/tests/sub/conftest.py", "return 9")],
    )
    assert decision is not None and decision.fail_closed
    assert "shadow" in decision.reason


def test_dynamic_fixture_request_fails_closed_and_preview_reports_decisions(tmp_path: Path) -> None:
    root = _repo(
        tmp_path,
        **{
            "backend/tests/conftest.py": CONFTEST,
            "backend/tests/fixtures_db.py": FIXTURES_DB,
            "backend/tests/fixtures_app.py": FIXTURES_APP,
            "backend/tests/fixtures_misc.py": FIXTURES_MISC,
            "backend/tests/fixtures_isolation.py": FIXTURES_ISOLATION,
            "backend/tests/db_urls.py": DB_URLS,
            "backend/tests/db_workers.py": DB_WORKERS,
            "backend/tests/test_dynamic.py": (
                'def test_dynamic(request):\n    assert request.getfixturevalue("database") == 1\n'
            ),
        },
    )
    closure = fixture_closure.build(root)
    assert closure.dynamic
    decision = closure.decide_path(
        "backend/tests/fixtures_db.py",
        [_line(root, "backend/tests/fixtures_db.py", "return 1")],
    )
    assert decision is not None and decision.fail_closed
    assert "dynamic" in decision.reason
    root2 = _repo(tmp_path / "plain")
    closure2 = fixture_closure.build(root2)
    preview = closure2.preview(
        {
            "backend/tests/fixtures_misc.py": [
                _line(root2, "backend/tests/fixtures_misc.py", "return 2")
            ]
        }
    )
    assert preview.tests == ("backend/tests/test_web_only.py",)
    assert preview.fail_closed == ()
    assert preview.decisions[0].symbols == ("web",)


def test_module_resolution_is_memoized_inside_one_graph(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path)
    calls: dict[str, int] = {}
    original = fixture_graph.module_file_candidates

    def counting(module: str, roots: Any) -> Any:
        calls[module] = calls.get(module, 0) + 1
        return original(module, roots)

    monkeypatch.setattr(fixture_graph, "module_file_candidates", counting)
    closure = fixture_closure.build(root)
    assert closure.tests_by_fixture["database"]
    assert calls
    assert max(calls.values()) == 1, {module: count for module, count in calls.items() if count > 1}
