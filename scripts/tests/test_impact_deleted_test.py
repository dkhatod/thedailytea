from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts import impact  # noqa: E402


def _git(root: Path, *args: str) -> str:
    done = proc.run(("git", *args), cwd=root)
    assert done.code == 0, done.stderr
    return done.stdout


def _write(root: Path, rel: str, text: str) -> None:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def test_a_deleted_test_file_with_no_namer_keeps_the_selection_scoped(tmp_path: Path) -> None:
    root = tmp_path
    _git(root, "init", "-q")
    _write(
        root,
        "pyproject.toml",
        '[tool.tdt.visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n',
    )
    _write(root, "scripts/__init__.py", "")
    _write(root, "scripts/mod.py", "VALUE = 1\n")
    _write(
        root,
        "scripts/tests/test_mod.py",
        "from scripts.mod import VALUE\n\n\ndef test_value():\n    assert VALUE == 1\n",
    )
    _write(root, "scripts/tests/test_dead.py", "def test_dead():\n    assert True\n")
    _git(root, "-c", "user.email=t@t", "-c", "user.name=T", "add", "-A")
    _git(root, "-c", "user.email=t@t", "-c", "user.name=T", "commit", "-qm", "base")
    (root / "scripts" / "tests" / "test_dead.py").unlink()
    _write(root, "scripts/mod.py", "VALUE = 2\n")
    found = impact.select(root, "HEAD")
    assert found.removed == ("scripts/tests/test_dead.py",), found.removed
    assert found.tests == ("scripts/tests/test_mod.py",), found.tests
    assert found.fallback == "", found.fallback
