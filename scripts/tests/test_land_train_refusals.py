"""The train's refusal branches and push argv: each stop exits 1, names the stage, pushes nothing.

`test_land_train.py` owns the happy path and the pre-merge refusals. Here the tip refuses at each
check the train runs before it pushes (per-branch proof, floor check, tip-audit), and the pushed
argv is recorded through the injected runner so a future `--force` (or `-f`) cannot survive green.
The temp git repo, the bare `origin` and the Recorder seams are the fixture's, imported from the
sibling module rather than copied. No test runs the real suite or touches a database.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[2]
for _path in (str(SCRIPTS), str(REPO), str(Path(__file__).resolve().parent)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import test_land_train as lt  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]


class Refusing(lt.Recorder):
    """The fixture Recorder, with one named stage returning a non-zero exit."""

    def __init__(
        self,
        *,
        per_branch_code: int = 0,
        floor_code: int = 0,
        tip_audit_code: int = 0,
    ) -> None:
        super().__init__()
        self.per_branch_code = per_branch_code
        self.floor_code = floor_code
        self.tip_audit_code = tip_audit_code

    def per_branch_cmd(self, tree: Path, base: str) -> int:
        super().per_branch_cmd(tree, base)
        return self.per_branch_code

    def floor_check(self, tree: Path, base: str) -> int:
        super().floor_check(tree, base)
        return self.floor_code

    def tip_audit(self, tree: Path) -> int:
        super().tip_audit(tree)
        return self.tip_audit_code


def _recording_runner(calls: list[tuple[str, ...]]) -> Any:
    """A Runner that records every argv the train issues, then really runs it."""

    def runner(argv: Sequence[str], **kwargs: Any) -> Ran:
        calls.append(tuple(argv))
        return proc.run(argv, **kwargs)

    return runner


def test_a_per_branch_proof_failure_stops_the_train_before_the_tip(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = lt._repo(tmp_path)
    floor = lt._floor(root)
    lt._lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    lt._verdict(root, "lane/a")
    rec = Refusing(per_branch_code=7)
    assert lt._train(root, ["lane/a"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert "STOP at lane/a: per-branch proof exit 7" in out
    assert rec.suite_calls == 0, "a branch that fails its own proof never reaches the tip suite"
    assert lt._remote(root) == floor, "nothing is pushed on a per-branch refusal"


def test_a_floor_check_refusal_stops_before_the_push(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = lt._repo(tmp_path)
    floor = lt._floor(root)
    lt._lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    lt._verdict(root, "lane/a")
    rec = Refusing(floor_code=4)
    assert lt._train(root, ["lane/a"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert "STOP at the tip: floor check exit 4 — nothing pushed" in out
    assert rec.suite_calls == 1
    assert rec.tip_audit_calls == 0, "the floor check refuses before tip-audit runs"
    assert lt._remote(root) == floor


def test_a_tip_audit_refusal_stops_before_the_push(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = lt._repo(tmp_path)
    floor = lt._floor(root)
    lt._lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    lt._verdict(root, "lane/a")
    rec = Refusing(tip_audit_code=5)
    assert lt._train(root, ["lane/a"], rec, tmp_path) == 1
    out = capsys.readouterr().out
    assert "STOP at the tip: tip-audit exit 5 — nothing pushed" in out
    assert rec.floor_calls == [floor]
    assert rec.own_tests_calls == 0, "the pushed-sha checks never run after a tip-audit refusal"
    assert lt._remote(root) == floor


def test_the_push_argv_is_a_plain_fast_forward_push(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = lt._repo(tmp_path)
    lt._lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    lt._verdict(root, "lane/a")
    calls: list[tuple[str, ...]] = []
    rec = lt.Recorder()
    code = lt._train(root, ["lane/a"], rec, tmp_path, run_proc=_recording_runner(calls))
    assert code == 0, capsys.readouterr().out
    pushes = [argv for argv in calls if "push" in argv]
    assert pushes, "the green train pushed"
    for argv in pushes:
        assert "--force" not in argv and "-f" not in argv, f"the train never forces: {argv}"
        assert not any(word.startswith("--force") for word in argv), f"no force spelling: {argv}"
    assert "origin" in pushes[0]
    assert f"HEAD:refs/heads/{lt.TRUNK}" in pushes[0]


def test_a_moved_remote_stops_before_any_push_command(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = lt._repo(tmp_path)
    old = lt._floor(root)
    lt._lane(root, "lane/b", {"b.py": "VALUE = 3\n"})
    lt._verdict(root, "lane/b")
    moved = lt._lane(root, "lane/other", {"c.py": "VALUE = 4\n"})
    lt._git(root, "push", "-q", "origin", f"{moved}:refs/heads/{lt.TRUNK}")
    calls: list[tuple[str, ...]] = []
    rec = lt.Recorder()
    code = lt._train(root, ["lane/b"], rec, tmp_path, base=old, run_proc=_recording_runner(calls))
    assert code == 1
    assert "STOP: the remote origin/land/final5 moved" in capsys.readouterr().out
    assert not [argv for argv in calls if "push" in argv], "the guard stops before any push runs"
    assert lt._remote(root) == moved
