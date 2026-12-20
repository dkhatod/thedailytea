"""Prune-on-land: merged lane worktrees go, active/held/unmerged ones stay, failures never undo."""

from __future__ import annotations

import datetime as dt
import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[2]
TESTS = Path(__file__).resolve().parent
for _path in (str(SCRIPTS), str(REPO), str(TESTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import land_train  # noqa: E402  # pyrefly: ignore[missing-import]
import test_land_train as lt  # noqa: E402  # pyrefly: ignore[missing-import]
import worktree_prune  # noqa: E402  # pyrefly: ignore[missing-import]


def test_prune_on_land_removes_merged_lane_worktrees_and_keeps_an_unmerged_lane(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = lt._repo(tmp_path)
    lt._lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    lt._lane(root, "lane/active", {"active.py": "VALUE = 9\n"})
    lt._lane(root, "lane/landed", {"b.py": "VALUE = 3\n"})
    lt._verdict(root, "lane/a")
    lt._verdict(root, "lane/landed")
    merged = tmp_path / "wt-landed"
    active = tmp_path / "wt-active"
    lt._git(root, "worktree", "add", "-q", str(merged), "lane/landed")
    lt._git(root, "worktree", "add", "-q", str(active), "lane/active")
    for path in (merged, active):
        old = os.stat(path).st_mtime - 5 * 3600.0
        os.utime(path, (old, old))
    rec = lt.Recorder()
    assert lt._train(root, ["lane/a", "lane/landed"], rec, tmp_path) == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    tip = lt._remote(root)
    assert not merged.exists(), "a merged clean lane worktree is pruned after land"
    assert active.is_dir(), "an unmerged active lane worktree survives"
    assert "lane/landed" not in lt._git(root, "branch", "--format=%(refname:short)")
    assert "lane/active" in lt._git(root, "branch", "--format=%(refname:short)")
    assert "plan:" in out and "REMOVED " in out and "applied: 1 removed · 0 failed" in out
    assert tip in lt._git(root, "ls-remote", "origin", "refs/heads/land/final5")


def test_prune_failure_or_error_does_not_undo_the_landing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    root = lt._repo(tmp_path)
    lt._lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    lt._verdict(root, "lane/a")
    floor = lt._floor(root)
    monkeypatch.setattr(
        land_train.worktree_prune,
        "prune_after_land",
        lambda root, *, base_ref, cap=20: 1,
    )
    assert lt._train(root, ["lane/a"], lt.Recorder(), tmp_path) == 0
    out = capsys.readouterr().out
    tip = lt._remote(root)
    assert "prune exit 1 — landing stands" in out
    assert tip != floor and lt._try_git(root, "merge-base", "--is-ancestor", "lane/a", tip) == 0

    def explode(root: Path, *, base_ref: str, cap: int = 20) -> int:
        raise RuntimeError("disk full")

    monkeypatch.setattr(land_train.worktree_prune, "prune_after_land", explode)
    lt._lane(root, "lane/b", {"b.py": "VALUE = 3\n"})
    lt._verdict(root, "lane/b")
    assert lt._train(root, ["lane/b"], lt.Recorder(), tmp_path) == 0
    out2 = capsys.readouterr().out
    assert "prune raised RuntimeError: disk full — landing stands" in out2


def test_dry_run_refusal_and_stop_never_call_prune(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    root = lt._repo(tmp_path)
    lt._lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    lt._verdict(root, "lane/a")
    calls: list[str] = []

    def spy(root: Path, *, base_ref: str, cap: int = 20) -> int:
        calls.append(base_ref)
        return 0

    monkeypatch.setattr(land_train.worktree_prune, "prune_after_land", spy)
    assert lt._train(root, ["lane/a"], lt.Recorder(), tmp_path, dry_run=True) == 0
    assert calls == []
    assert lt._train(root, ["lane/a"], lt.Recorder(suite_code=1), tmp_path) == 1
    assert calls == []


def test_held_and_claimed_paths_survive_prune_on_land(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = lt._repo(tmp_path)
    lt._lane(root, "lane/a", {"a.py": "VALUE = 2\n"})
    lt._verdict(root, "lane/a")
    floor = lt._floor(root)
    held = tmp_path / "vis-preview"
    claimed = tmp_path / "wt-claimed"
    lt._git(root, "worktree", "add", "-q", "-b", "lane/held", str(held), floor)
    lt._git(root, "worktree", "add", "-q", "-b", "lane/claimed", str(claimed), floor)
    ledger = root / ".git" / "tea-lanes"
    ledger.mkdir()
    started = (dt.datetime.now() - dt.timedelta(minutes=5)).isoformat(timespec="seconds")
    (ledger / "claim.json").write_text(
        f'{{"lane": "lane/claimed", "paths": ["a.py"], "started": "{started}", '
        f'"pid": {os.getpid()}, "cwd": "{claimed}"}}',
        encoding="utf-8",
    )
    for path in (held, claimed):
        old = os.stat(path).st_mtime - 5 * 3600.0
        os.utime(path, (old, old))
    assert worktree_prune.prune_after_land(root, base_ref=floor, protected_paths=(str(held),)) == 0
    out = capsys.readouterr().out
    assert held.is_dir() and claimed.is_dir()
    assert f"KEEP {held} [lane/held] protected: path" in out
    assert f"KEEP {claimed} [lane/claimed] protected: lane claim" in out
    assert "lane/claimed" in lt._git(root, "branch", "--format=%(refname:short)")
