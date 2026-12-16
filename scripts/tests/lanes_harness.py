"""One scratch clone and the four helpers every lane test needs: the fixture, not a test.

`repo` builds a real git clone, points `lanes_ledger.ROOT` at it and leaves the ledger in
`<root>/.git/tea-lanes`, exactly as a lane's checkout does. It is not collected as a test
(the name does not start with `test_`) and owns nothing but the wiring the other modules
share.\n"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parent))
sys.path.insert(0, str(SCRIPTS / "tests"))  # the shared fixture, not a package

import lanes  # noqa: E402  # pyrefly: ignore[missing-import]
import lanes_ledger as ledger  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

X = "scripts/x.py"
Y = "scripts/y.py"
SIX = ("a.py", "b.py", "c.py", "d.py", "e.py", "f.py")
#: A process that exists and is not this session: init/launchd, i.e. anyone else's lane.
FOREIGN = 1


def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real git clone wired in as the tool's root, with a ledger git would ignore.

    `--git-common-dir` is asked for real, so the ledger lands in `<root>/.git/tea-lanes`
    exactly as it does in a lane's checkout: shared by every worktree, tracked by nothing.

    The init commit is dated two hours ago on purpose. `--prune` asks git whether anything has
    touched a claimed path inside the window, and without an age every fixture would read as a
    lane that had just been writing -- the init commit touches every path there is.
    """
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "backend" / "tests").mkdir(parents=True)
    (root / X).write_text("")
    (root / Y).write_text("")
    git(root, "init", "-q")
    # Tracked, not merely present: `--check` now asks each worktree's git what it has changed,
    # and an untracked fixture file would read as an unclaimed change in every worktree.
    git(root, "add", "-A")
    two_hours_ago = (dt.datetime.now() - dt.timedelta(hours=2)).isoformat(timespec="seconds")
    aged = {**os.environ, "GIT_AUTHOR_DATE": two_hours_ago, "GIT_COMMITTER_DATE": two_hours_ago}
    done = proc.run(
        ("git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init"),
        cwd=root,
        env=aged,
    )
    assert done.code == 0, done.stderr
    monkeypatch.setattr(ledger, "ROOT", root)
    monkeypatch.delenv("TDTOBS_LANES_DIR", raising=False)
    return root


def git(root: Path, *args: str) -> str:
    done = proc.run(
        ("git", "-c", "user.email=t@t", "-c", "user.name=t", *args),
        cwd=root,
    )
    assert done.code == 0, done.stderr
    return done.stdout


def git_on_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str, *, mode: int = 0o755
) -> Path:
    """Put *our* `git` alone on `PATH`: the test picks the child's exit code and its stdout.

    §47 — an instrument that shells out is untested until the tool is replaced, not merely
    renamed. `body` is the script; `mode=0o644` is *found but cannot be executed*, which is a
    different errno from absent and used to be a different answer (a traceback).
    """
    bin_dir = tmp_path / "shim-bin"
    bin_dir.mkdir(exist_ok=True)
    shim = bin_dir / "git"
    # `/bin/sh` is an absolute shebang on purpose: `PATH` holds nothing else after this.
    shim.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    shim.chmod(mode)
    monkeypatch.setenv("PATH", str(bin_dir))
    return bin_dir


def ledger_dir(root: Path) -> Path:
    return root / ".git" / "tea-lanes"


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    """One command as the shell sees it: exit code, stdout, stderr (argparse writes there)."""
    code = lanes.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def write_claim(
    root: Path,
    lane: str,
    paths: tuple[str, ...],
    *,
    minutes_ago: float = 0.0,
    pid: int | None = None,
    host: str | None = None,
    blobs: dict[str, str] | None = None,
) -> Path:
    """A claim as a lane would have left it, including one left behind by a dead session.

    `blobs=None` writes the row an older tool wrote — names only — because a claim file from
    before content was recorded is still a claim and must read as `content unrecorded`.
    """
    started = dt.datetime.now() - dt.timedelta(minutes=minutes_ago)
    record = {
        "lane": lane,
        "paths": list(paths),
        "started": started.isoformat(timespec="seconds"),
        "host": ledger.HOST if host is None else host,
        "pid": ledger.owner() if pid is None else pid,
        "branch": "lane/example",
    }
    if blobs is not None:
        record["blobs"] = blobs
    ledger_dir(root).mkdir(parents=True, exist_ok=True)
    path = ledger_dir(root) / f"{lane}.json"
    path.write_text(json.dumps(record))
    return path
