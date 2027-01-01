"""A changed conftest.py gets one pytest clause, never a second helper fanout on the same files."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for path in (str(ROOT), str(Path(__file__).resolve().parent)):
    if path not in sys.path:
        sys.path.insert(0, path)

from scripts import impact  # noqa: E402
from test_impact_base import _committed, _write  # noqa: E402  # pyrefly: ignore[missing-import]


def test_a_conftest_change_reports_one_clause_with_the_same_selection(tmp_path: Path) -> None:
    root = _committed(tmp_path, **{"scripts__tests__conftest.py": "import pytest\n"})
    _write(root, "scripts/tests/conftest.py", "import pytest\n\nX = 1\n")
    found = impact.select(root, "HEAD")
    assert found.fallback == "", found.fallback
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert found.rule == "pytest (conftest covers 1 test file(s) under it)", found.rule


def test_conftest_is_not_counted_as_a_helper_beside_another_helper(tmp_path: Path) -> None:
    root = _committed(
        tmp_path,
        **{
            "scripts__tests__conftest.py": "import pytest\n",
            "scripts__other__tests__test_other.py": "def test_other():\n    assert True\n",
            "scripts__other__tests__helper.py": "VALUE = 1\n",
        },
    )
    _write(root, "scripts/tests/conftest.py", "import pytest\n\nX = 1\n")
    _write(root, "scripts/other/tests/helper.py", "VALUE = 2\n")
    found = impact.select(root, "HEAD")
    assert found.fallback == "", found.fallback
    assert found.tests == (
        "scripts/other/tests/test_other.py",
        "scripts/tests/test_mod.py",
    ), found.tests
    assert found.rule == (
        "pytest (conftest covers 1 test file(s) under it)"
        " + pytest (a test helper in a test directory covers 1 test file(s) there)"
    ), found.rule
