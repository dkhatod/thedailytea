"""E2 depth-3 witness: a selected owner test at the cap catches a broken value."""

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


def _chain(tmp_path: Path, edges: int) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "e2@test.invalid")
    _git(root, "config", "user.name", "E2 Test")
    _write(root, "Makefile", "selftest:\n\t@echo ok\n")
    _write(root, "scripts/__init__.py", "")
    _write(root, "scripts/tests/__init__.py", "")
    files: dict[str, str] = {}
    hops = [f"scripts/c{index}.py" for index in range(1, edges)]
    tail, name = "scripts.mod", "VALUE"
    for hop in reversed(hops):
        local = "V" + hop.removeprefix("scripts/c").removesuffix(".py")
        files[hop] = f"from {tail} import {name}\n\n{local} = {name}\n"
        tail, name = hop.removesuffix(".py").replace("/", "."), local
    files["scripts/tests/test_deep.py"] = (
        f"from {tail} import {name}\n\n\ndef test_deep() -> None:\n    assert {name}\n"
    )
    for rel, text in files.items():
        _write(root, rel, text)
    _write(
        root,
        "pyproject.toml",
        '[tool.tdt.visibility]\npath_roots = ["scripts/", ""]\nscan_roots = ["scripts"]\n',
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    _write(root, "scripts/mod.py", "VALUE = 0\n")
    return root


def test_a_chain_within_the_cap_selects_the_test_that_catches_a_broken_value(
    tmp_path: Path,
) -> None:
    """E2 narrowing: depth 3 selects the owner test, and breaking its value reddens it."""
    root = _chain(tmp_path, impact.selector_closure.MAX_TEST_DEPTH)
    found = impact.select(root, "HEAD")
    assert found.tests == ("scripts/tests/test_deep.py",), found.tests
    assert found.cap_hit == (), found.cap_hit
    done = proc.run(
        (sys.executable, "-m", "pytest", "scripts/tests/test_deep.py", "-q"),
        cwd=root,
        timeout=60,
    )
    assert done.code == 1, done.stdout + done.stderr
    assert "assert 0" in done.stdout, done.stdout
