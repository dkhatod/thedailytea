"""A fresh `git coworktree add` tree has no `.venv`; the guard must still **run the command**.

`.worktreeinclude` deliberately omits `.venv` (a virtualenv stores absolute paths), and the guard
used to pick `python3` from `PATH` when it found none. On this machine the second `python3` is
`/usr/bin/python3` 3.9, which cannot `import tomllib`, so `harness/core/capacity.py` died on import
before it could plan — and the guard reported the *helper's* death as the child's:

    ModuleNotFoundError: No module named 'tomllib'
    MEMGUARD: child failed: peak 0 MB (sampled every 0.5 s) of cap 2048 MB, 0s, exit 1; command: …

Peak 0 MB, exit 1 and a command that never started: three lanes read that as their own failure and
the habit it taught was `uv run python -c pass` first, to create the venv the guard would not.

So this file runs the real `scripts/memguard.sh` in a throwaway git repo with no `.venv` and a
`PATH` whose `python3` is a 3.9 in behaviour (it raises the same `ModuleNotFoundError`), and asks
the two questions a lane asks:

  1. with `uv` present, does the guard reach for it (which provisions the lock's interpreter) and
     does the command actually run?
  2. with no `uv` at all, does it say *which* interpreter it fell back to and refuse to be silent —
     running the command unqueued rather than dying in the helper?

A shell test, because the behaviour lives in a POSIX shell script: the pick is three `if`s in
`scripts/memguard.sh`, and the only honest witness is the guard's own stderr and its exit code.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from harness.core import proc  # noqa: E402 - after REPO

SKIP = f"{shutil.which('sh')} / {shutil.which('git')}"

#: What 3.9 says, and the whole reason a PATH-fallback to `python3` is a lottery. The fake below
#: prints the last line of the real traceback and exits 1, which is all the guard's error tells it.
NO_TOMLLIB = "ModuleNotFoundError: No module named 'tomllib'"


def throwaway(tmp_path: Path) -> Path:
    """The real guard and the real `harness/` in a fresh git repo that has never seen `uv run`."""
    root = tmp_path / "throwaway"
    root.mkdir()
    (root / "scripts").mkdir()
    shutil.copy2(REPO / "scripts" / "memguard.sh", root / "scripts" / "memguard.sh")
    shutil.copytree(
        REPO / "harness", root / "harness", ignore=shutil.ignore_patterns("__pycache__", "tests")
    )
    git = ("git", "-c", "user.email=t@t", "-c", "user.name=t")
    for argv in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "throwaway")):
        done = proc.run((*git, *argv), cwd=root, timeout=60)
        assert done.code == 0, (argv, done.code, done.stderr[-400:])
    return root


def bin_dir(root: Path, *, with_uv: bool) -> Path:
    """A `PATH` bin whose `python3` is a 3.9 (no `tomllib`) and whose `uv` is the real one's argv.

    The `uv` shim keeps the guard honest about *spelling*: `uv run --quiet python <argv…>` must
    arrive as `<python> <argv…>`, so a guard that typed `uv python` or dropped the `run` fails here
    instead of on a lane's first command.
    """
    path = root / "bin"
    path.mkdir()
    (path / "python3").write_text(
        f'#!/bin/sh\necho "{NO_TOMLLIB}" >&2\nexit 1\n',
        encoding="utf-8",
    )
    (path / "python3").chmod(0o755)
    if with_uv:
        (path / "uv").write_text(
            "#!/bin/sh\n"
            "# `uv run [--quiet] python <argv…>` runs <argv…> in the project's interpreter.\n"
            "while [ $# -gt 0 ]; do\n"
            '  case "$1" in run|--quiet) shift;; python) shift; break;; *) break;; esac\n'
            "done\n"
            'exec "$PYTHON_BIN" "$@"\n',
            encoding="utf-8",
        )
        (path / "uv").chmod(0o755)
    return path


def guard(tmp_path: Path, root: Path, *, with_uv: bool, argv: str = "sh -c 'echo RAN'") -> tuple:
    """Run the real guard over a command that must run; return (proc result, marker, bin dir)."""
    marker = tmp_path / "ran"
    binary = bin_dir(root, with_uv=with_uv)
    env = {
        "PATH": f"{binary}:/usr/bin:/bin:/usr/sbin:/sbin",
        "PYTHON_BIN": sys.executable,
        "MEMGUARD_RECEIPTS": str(tmp_path / "receipts.jsonl"),  # never the real lake
    }
    ran = proc.run(
        ("sh", "scripts/memguard.sh", "512", "60", "sh", "-c", f"echo RAN > {marker}"),
        cwd=root,
        env=env,
        timeout=120,
    )
    return ran, marker


@pytest.mark.skipif(not shutil.which("sh") or not shutil.which("git"), reason=SKIP)
def test_a_venv_less_tree_queues_through_uv_and_the_command_runs(tmp_path: Path) -> None:
    """No `.venv` + `uv` on `PATH` → `uv run python`, and the child is started (exit 0, marker).

    Today the guard picks `python3`, the helper dies on `import tomllib`, and this command never
    runs: `exit 1`, no marker, and a line that blames the child.
    """
    root = throwaway(tmp_path)
    ran, marker = guard(tmp_path, root, with_uv=True)
    assert ran.code == 0, (ran.code, ran.stderr[-900:])
    assert marker.exists(), ran.stderr[-900:]
    assert "uv run python" in ran.stderr, ran.stderr[-900:]


@pytest.mark.skipif(not shutil.which("sh") or not shutil.which("git"), reason=SKIP)
def test_no_uv_no_venv_names_the_fallback_and_runs_the_command_anyway(tmp_path: Path) -> None:
    """No `.venv`, no `uv` → the guard says which `python3` it fell back to and runs unqueued.

    The 3.9 cannot run the helper, and a guard that fails instead of measuring is the one thing it
    may never be. Silent is the other thing: the line has to name the interpreter, because
    `python3` alone is what cost three lanes an evening.
    """
    root = throwaway(tmp_path)
    ran, marker = guard(tmp_path, root, with_uv=False)
    assert ran.code == 0, (ran.code, ran.stderr[-900:])
    assert marker.exists(), ran.stderr[-900:]
    assert "python3" in ran.stderr and "tomllib" in ran.stderr, ran.stderr[-900:]
    assert "without the queue" in ran.stderr, ran.stderr[-900:]
