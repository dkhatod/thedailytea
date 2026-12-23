"""Seam impact receipts, against synthetic repositories.

The db-redesign slices changed seams (editor kwargs, providers shape, starter
gallery, fetch trigger) without updating the tests that consume them, and the
19 failures surfaced weeks later in CI. A receipt makes that visible at slice
time: given a base, it names the touched seams (per `harness.toml`), the
changed files, and the test files likely affected -- each candidate with the
reference that matched, so a human can judge it. The receipt is advisory
(exit 0); it runs no tests and proves nothing.

Each test builds a fixture repo with a copy of the real harness config and
drives the real `scripts/seam_impact.py` CLI through subprocess, with `--root`
pointed at the fixture -- the same pattern as `test_gate_git.py`.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "seam_impact.py"
SEAM = "backend/app/plugins/foo.py"


def _git(repo: Path, *args: str) -> str:
    r = subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return r.stdout.strip()


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), *args],
        cwd=repo,
        capture_output=True,
        text=True,
    )


def _make_repo(tmp_path: Path) -> tuple[Path, str]:
    (tmp_path / "harness").mkdir()
    shutil.copytree(
        REPO / "harness" / "bin",
        tmp_path / "harness" / "bin",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copy(REPO / "harness" / "harness.toml", tmp_path / "harness")
    seam = tmp_path / SEAM
    seam.parent.mkdir(parents=True)
    seam.write_text("def plugin_entry() -> str:\n    return 'one'\n")
    consumer = tmp_path / "backend" / "tests" / "test_foo_consumers.py"
    consumer.parent.mkdir(parents=True)
    consumer.write_text(
        "from app.plugins.foo import plugin_entry\n\n\n"
        "def test_entry() -> None:\n    assert plugin_entry() == 'one'\n"
    )
    unrelated = tmp_path / "backend" / "tests" / "test_unrelated.py"
    unrelated.write_text("def test_plain() -> None:\n    assert 1 + 1 == 2\n")
    (tmp_path / "pyproject.toml").write_text("[tool.tdt.seam_checks]\n")
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "base")
    return tmp_path, _git(tmp_path, "rev-parse", "HEAD")


def _touch_seam(repo: Path) -> None:
    (repo / SEAM).write_text("def plugin_entry() -> str:\n    return 'two'\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "seam change")


def test_receipt_names_touched_seam_and_candidate_test(tmp_path: Path) -> None:
    repo, _base = _make_repo(tmp_path)
    _touch_seam(repo)
    r = _run(repo)
    assert r.returncode == 0, r.stderr
    # The touched seam, with its harness.toml domain and doc tier.
    assert SEAM in r.stdout
    assert "plugins" in r.stdout
    assert "gated" in r.stdout
    # The candidate affected test, with the reference that matched it.
    assert "backend/tests/test_foo_consumers.py" in r.stdout
    assert "app.plugins.foo" in r.stdout
    # A test that references nothing the change touched is not a candidate.
    assert "test_unrelated.py" not in r.stdout
    # Changed files are listed, and the receipt is honest about its limits.
    assert "## Changed files" in r.stdout
    assert "not run" in r.stdout.lower()


def test_receipt_with_no_seam_touch_exits_zero(tmp_path: Path) -> None:
    repo, _base = _make_repo(tmp_path)
    (repo / "README.md").write_text("fixture, edited\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "docs only")
    r = _run(repo)
    assert r.returncode == 0, r.stderr
    assert "no touched seams" in r.stdout.lower()
    assert "README.md" in r.stdout
    assert "test_foo_consumers.py" not in r.stdout


def test_unresolvable_base_exits_two_with_message(tmp_path: Path) -> None:
    repo, _base = _make_repo(tmp_path)
    _touch_seam(repo)
    r = _run(repo, "--base", "no-such-ref-at-all")
    assert r.returncode == 2
    assert "no-such-ref-at-all" in r.stderr
