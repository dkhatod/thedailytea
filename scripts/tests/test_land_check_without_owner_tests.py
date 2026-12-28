"""land-check --without-owner-tests drops only the owner-tests stage for the CI checks job."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
for entry in (str(SCRIPTS), str(HERE)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]
from test_land_check import _repo  # noqa: E402  # pyrefly: ignore[missing-import]


def _run_checks(tmp_path: Path, *, include_owner: bool) -> tuple[int, list[str]]:
    root = _repo(tmp_path)
    sha = land_check.head_sha(root)
    calls: list[str] = []

    def fake(argv, *, cwd=None, env=None, timeout=None):
        words = tuple(str(a) for a in argv)
        calls.append(" ".join(words))
        if words[0] == "git":
            if words[1:4] == ("rev-parse", "--verify", "--quiet"):
                return Ran(0, sha + "\n", "", words)
            if words[1:3] == ("status", "--porcelain"):
                return Ran(0, "", "", words)
            if words[1:3] == ("diff", "--name-only"):
                return Ran(0, "", "", words)
            return proc.run(words, cwd=cwd, timeout=timeout)
        return Ran(0, "ok\n", "", words)

    code = land_check.run_checks(
        sha, root=root, run=fake, include_corpus=False, include_owner_tests=include_owner
    )
    return code, calls


def test_without_owner_tests_skips_only_verify_changed_stage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with_code, with_owner = _run_checks(tmp_path / "a", include_owner=True)
    capsys.readouterr()
    without_code, without = _run_checks(tmp_path / "b", include_owner=False)
    out = capsys.readouterr().out
    assert with_code == 0 and without_code == 0
    assert any("scripts/verify_changed.py" in call for call in with_owner)
    assert not any("scripts/verify_changed.py" in call for call in without)
    assert any("check_sizes.py" in call for call in without)
    assert "obligation owner-tests · UNKNOWN · owner tests run by CI" in out
    assert "land-check: red" not in out


def test_ci_floor_delegates_static_owned_pins_only_for_non_pr_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    code, calls = _run_checks(tmp_path / "dispatch", include_owner=False)
    assert code == 0
    pins = [call for call in calls if "rederive.py" in call]
    assert pins and all("--skip-static-owned" in call for call in pins)

    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    code, calls = _run_checks(tmp_path / "pull", include_owner=False)
    assert code == 0
    assert not any("--skip-static-owned" in call for call in calls if "rederive.py" in call)

    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    code, calls = _run_checks(tmp_path / "full", include_owner=True)
    assert code == 0
    assert not any("--skip-static-owned" in call for call in calls if "rederive.py" in call)
