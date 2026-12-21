"""Falsifiers for `friction`: blind, private, write-only intake.

Only synthetic reports in throwaway checkouts; never inspect a real inbox.
"""

from __future__ import annotations

import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import textwrap
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

BIN = Path(__file__).resolve().parents[1] / "bin"
REPO = Path(__file__).resolve().parents[2]
# Appended, never inserted at 0: `harness/bin/harness.py` would shadow the `harness`
# package, and a full-directory run then fails to import `harness.core` (13 Dec).
sys.path.append(str(BIN))

import env  # noqa: E402
import friction  # noqa: E402


@pytest.fixture()
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True)
    monkeypatch.setattr(env, "ROOT", tmp_path)
    return tmp_path


def _common_dir(at: Path) -> Path:
    git_env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE"}
    }
    out = subprocess.run(
        ["git", "-C", str(at), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True,
        text=True,
        check=True,
        env=git_env,
    ).stdout.strip()
    return Path(out)


def _dir(root: Path) -> Path:
    return _common_dir(root) / "tea-friction"


def _records(root: Path) -> list[Path]:
    d = _dir(root)
    return sorted(d.glob("*.json")) if d.exists() else []


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_one_private_file_per_report_and_no_echo(root: Path, capsys: pytest.CaptureFixture) -> None:
    rc = friction.cmd_friction(
        SimpleNamespace(summary="  café broke → lost a minute → pin the encoding\nsecond line  ")
    )
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.out == "" and captured.err == ""  # no echo of the summary, or anything

    records = _records(root)
    assert len(records) == 1
    assert sorted(_dir(root).iterdir()) == records  # no temp files left behind
    uuid.UUID(records[0].stem)  # independent record, named by uuid
    data = _load(records[0])
    assert set(data) == {"ts", "branch", "summary"}
    assert data["summary"] == "café broke → lost a minute → pin the encoding\nsecond line"
    assert data["ts"].endswith("+00:00")
    if sys.platform != "win32":
        assert records[0].stat().st_mode & 0o777 == 0o600
        assert _dir(root).stat().st_mode & 0o777 == 0o700


def test_no_read_list_or_recall_surface() -> None:
    own_public = {
        name
        for name, value in vars(friction).items()
        if callable(value)
        and getattr(value, "__module__", None) == "friction"
        and not name.startswith("_")
    }
    assert own_public == {"cmd_friction"}


@pytest.mark.parametrize(
    "summary,token",
    [
        (None, ""),
        (12345, "12345"),
        (b"secret-bytes-token", "secret-bytes-token"),
        (["list-token"], "list-token"),
        ("", ""),
        ("  \n\t ", ""),
        ("bad\x00do-not-echo-token", "do-not-echo-token"),
    ],
)
def test_invalid_inputs_record_nothing_and_echo_nothing(
    root: Path, capsys: pytest.CaptureFixture, summary: object, token: str
) -> None:
    assert friction.cmd_friction(SimpleNamespace(summary=summary)) == 2
    captured = capsys.readouterr()
    if token:
        assert token not in captured.out + captured.err
    assert _records(root) == []
    assert not _dir(root).exists()


def test_missing_summary_attribute_is_invalid(root: Path) -> None:
    assert friction.cmd_friction(SimpleNamespace()) == 2
    assert _records(root) == []


def test_unwritable_target_fails_without_echo(root: Path, capsys: pytest.CaptureFixture) -> None:
    _dir(root).write_text(
        "not a directory", encoding="utf-8"
    )  # .git exists, tea-friction is a file
    marker = "do-not-echo-on-error"
    assert friction.cmd_friction(SimpleNamespace(summary=f"{marker} → cost → fix")) == 1
    assert marker not in "".join(capsys.readouterr())


def test_unencodable_summary_fails_without_echo(root: Path, capsys: pytest.CaptureFixture) -> None:
    marker = "lone-surrogate-marker"
    assert friction.cmd_friction(SimpleNamespace(summary=f"\udcff {marker} → cost → fix")) == 1
    assert marker not in "".join(capsys.readouterr())
    assert _records(root) == []


_WORKER = textwrap.dedent(
    """
    import sys
    from pathlib import Path
    from types import SimpleNamespace

    sys.path.insert(0, sys.argv[1])
    import env
    env.ROOT = Path(sys.argv[2])
    from friction import cmd_friction

    for i in range(4):
        summary = f"worker-{sys.argv[3]} obstacle → cost → fix-{i}"
        rc = cmd_friction(SimpleNamespace(summary=summary))
        assert rc == 0, rc
    """
)


def test_concurrent_processes_each_get_an_independent_record(root: Path) -> None:
    def run(worker: int) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-c", _WORKER, str(BIN), str(root), str(worker)],
            capture_output=True,
            text=True,
            timeout=120,
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(run, range(8)))
    assert all(r.returncode == 0 for r in results), [r.stderr for r in results]
    assert all(r.stdout == "" and r.stderr == "" for r in results)  # still no echo

    records = _records(root)
    assert len(records) == 32
    assert sorted(_dir(root).iterdir()) == records  # complete files only, no partials/temps
    summaries = {_load(p)["summary"] for p in records}
    assert summaries == {
        f"worker-{w} obstacle → cost → fix-{i}" for w in range(8) for i in range(4)
    }


def test_friction_records_are_git_ignored(root: Path) -> None:
    shutil.copytree(BIN, root / "harness/bin", ignore=shutil.ignore_patterns("__pycache__"))
    result = subprocess.run(
        [sys.executable, "harness/bin/harness.py", "friction", "private obstacle → cost → fix"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    assert result.stdout == result.stderr == b""
    (record,) = _records(root)
    assert _load(record)["summary"] == "private obstacle → cost → fix"
    assert not (root / "harness-local" / "friction").exists()  # never stored in the worktree
    status = subprocess.run(
        ["git", "status", "--porcelain", "--", "harness-local"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    assert status.stdout == ""


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def _init_repo(path: Path) -> Path:
    path.mkdir(parents=True)
    _git(path, "init", "-q")
    (path / "README.md").write_text("synthetic\n", encoding="utf-8")
    _git(path, "add", "README.md")
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.invalid",
            "commit",
            "-q",
            "-m",
            "init",
        ],
        cwd=path,
        check=True,
        capture_output=True,
    )
    return path


_WORKER_SINGLE = textwrap.dedent(
    """
    import sys
    from pathlib import Path
    from types import SimpleNamespace

    sys.path.insert(0, sys.argv[1])
    import env
    env.ROOT = Path(sys.argv[2])
    from friction import cmd_friction

    raise SystemExit(cmd_friction(SimpleNamespace(summary=sys.argv[3])))
    """
)


def _deliver(at: Path, summary: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-c", _WORKER_SINGLE, str(BIN), str(at), summary],
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_report_survives_linked_worktree_removal(tmp_path: Path) -> None:
    main = _init_repo(tmp_path / "main")
    linked = tmp_path / "linked"
    _git(main, "worktree", "add", "-q", "--detach", str(linked))
    result = _deliver(linked, "synthetic-survives → cost → fix")
    assert result.returncode == 0 and result.stdout == "" and result.stderr == ""
    assert _common_dir(linked) == _common_dir(main)  # one shared store for all worktrees
    (record,) = _records(main)
    assert _load(record)["summary"] == "synthetic-survives → cost → fix"
    assert not (linked / "harness-local" / "friction").exists()
    if sys.platform != "win32":
        assert record.stat().st_mode & 0o777 == 0o600
        assert record.parent.stat().st_mode & 0o777 == 0o700
    _git(main, "worktree", "remove", "--force", str(linked))
    assert not linked.exists()
    assert _records(main) == [record]
    assert _load(record)["summary"] == "synthetic-survives → cost → fix"


def test_separate_clones_do_not_contaminate_each_other(tmp_path: Path) -> None:
    clone_a = _init_repo(tmp_path / "clone-a")
    clone_b = _init_repo(tmp_path / "clone-b")
    assert _common_dir(clone_a) != _common_dir(clone_b)
    assert _deliver(clone_a, "synthetic-clone-a → cost → fix").returncode == 0
    assert _deliver(clone_b, "synthetic-clone-b → cost → fix").returncode == 0
    assert [_load(p)["summary"] for p in _records(clone_a)] == ["synthetic-clone-a → cost → fix"]
    assert [_load(p)["summary"] for p in _records(clone_b)] == ["synthetic-clone-b → cost → fix"]


def test_outside_git_fails_closed_and_stores_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    monkeypatch.setattr(env, "ROOT", plain)
    marker = "synthetic-outside-git"
    assert friction.cmd_friction(SimpleNamespace(summary=f"{marker} → cost → fix")) == 1
    assert marker not in "".join(capsys.readouterr())
    assert list(plain.rglob("*.json")) == []
    assert not (plain / "harness-local").exists()


def test_git_environment_cannot_redirect_report_to_another_repo(
    root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    other = _init_repo(tmp_path / "other")
    monkeypatch.setenv("GIT_DIR", str(_common_dir(other)))
    monkeypatch.setenv("GIT_COMMON_DIR", str(_common_dir(other)))
    monkeypatch.setenv("GIT_WORK_TREE", str(other))
    monkeypatch.chdir(other)
    marker = "synthetic-not-redirected"
    assert friction.cmd_friction(SimpleNamespace(summary=f"{marker} → cost → fix")) == 0
    assert marker not in "".join(capsys.readouterr())
    assert [_load(p)["summary"] for p in _records(root)] == [f"{marker} → cost → fix"]
    assert _records(other) == []
    assert not _dir(other).exists()


# --- the record a lane's observation becomes ---------------------------------
# `make friction OBS='obstacle → cost → smallest fix'` is the one command a brief
# carries; these prove what it writes, what it refuses, and what it never copies
# out of the reporter's machine.


def _branch(at: Path) -> str:
    return subprocess.run(
        ["git", "-C", str(at), "symbolic-ref", "--short", "-q", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def test_a_well_formed_record_is_readable_back_with_the_branch(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TDT_CANARY_ENVIRONMENT_DUMP", "canary-value-not-for-a-record")
    summary = "  setup paths disagree → lost a test run → link both to the tested command  "
    assert friction.cmd_friction(SimpleNamespace(summary=summary)) == 0
    (record,) = _records(root)
    raw = record.read_text(encoding="utf-8")
    data = _load(record)
    assert set(data) == {"ts", "branch", "summary"}  # no environment dump, ever
    assert data["summary"] == summary.strip()
    assert data["branch"] == _branch(root)  # the clone's branch, not the caller's cwd
    assert data["ts"].endswith("+00:00")
    assert "canary-value-not-for-a-record" not in raw


def test_a_summary_without_the_obstacle_cost_fix_shape_is_rejected(
    root: Path, capsys: pytest.CaptureFixture
) -> None:
    marker = "tests-are-slow-and-unowned"
    assert friction.cmd_friction(SimpleNamespace(summary=f"the suite is slow {marker}")) == 2
    err = capsys.readouterr().err
    assert "obstacle → cost → smallest fix" in err  # names the shape, so the next try works
    assert marker not in err
    assert _records(root) == []


@pytest.mark.parametrize("summary", [" → ", "obstacle →  ", "→ the fix"])
def test_an_arrow_with_no_words_on_one_side_is_rejected(
    root: Path, capsys: pytest.CaptureFixture, summary: str
) -> None:
    assert friction.cmd_friction(SimpleNamespace(summary=summary)) == 2
    assert "obstacle → cost → smallest fix" in capsys.readouterr().err
    assert _records(root) == []


def test_a_secret_and_a_home_path_are_redacted_before_storage(root: Path) -> None:
    leaked = "SECRETS_KEY=sk-test-0123456789abcdef"
    # Assembled from parts: the repository's pre-push scrub reads a literal home path as an
    # identifier, and a fixture for that shape is not one.
    home = "/".join(["", "Users", "synthetic-user", "Documents", "tea"])
    summary = f"{leaked} printed at {home} → lost a run → redact"
    assert friction.cmd_friction(SimpleNamespace(summary=summary)) == 0
    (record,) = _records(root)
    stored = json.dumps(_load(record), ensure_ascii=False)
    assert "sk-test-0123456789abcdef" not in stored  # the token never lands on disk
    assert "synthetic-user" not in stored  # nor the absolute home path
    assert "SECRETS_KEY=[redacted]" in stored
    assert "~/Documents/tea" in stored
    assert "→ lost a run → redact" in stored  # the fix the maintainer needs survives


# --- the alias: `make friction` runs the one command, with no path ------------


def _make_repo(tmp_path: Path) -> Path:
    """A throwaway checkout with the real Makefile and harness, so the shipped recipe runs."""
    repo = _init_repo(tmp_path / "make-repo")
    shutil.copy2(REPO / "Makefile", repo / "Makefile")
    shutil.copytree(BIN, repo / "harness/bin", ignore=shutil.ignore_patterns("__pycache__"))
    return repo


def _make(repo: Path, *args: str) -> subprocess.CompletedProcess:
    """Run `make` with a `uv` shim that drops `run` and execs this interpreter.

    The shipped recipe says `uv run harness/bin/harness.py friction "$(OBS)"`; the shim
    keeps that line verbatim while the fixture needs no project environment or network.
    """
    shim_dir = repo / ".shim"
    shim_dir.mkdir()
    uv = shim_dir / "uv"
    uv.write_text(f'#!/bin/sh\nshift\nexec "{sys.executable}" "$@"\n', encoding="utf-8")
    uv.chmod(0o755)
    path = os.pathsep.join([str(shim_dir), os.environ.get("PATH", "")])
    return subprocess.run(
        ["make", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        env={**os.environ, "PATH": path},
        timeout=120,
    )


@pytest.mark.skipif(sys.platform == "win32", reason="the recipe is one POSIX shell line")
def test_make_friction_files_one_well_formed_record(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path)
    summary = "no brief names the inbox → complaints stay in chat → alias it as one command"
    result = _make(repo, "friction", f"OBS={summary}")
    assert result.returncode == 0, result.stderr
    # The command answers "did that land?" without echoing the summary: a lane that sees
    # no output cannot tell an append from a no-op and files the same thing twice.
    assert "inbox:" in result.stdout and "1 record(s)" in result.stdout, result.stdout
    assert summary not in result.stdout + result.stderr  # silent, like the command it wraps
    (record,) = _records(repo)
    data = _load(record)
    assert data["summary"] == summary
    assert data["branch"] == _branch(repo)
    assert data["ts"].endswith("+00:00")


@pytest.mark.skipif(sys.platform == "win32", reason="the recipe is one POSIX shell line")
@pytest.mark.parametrize("args", [["OBS=tests are slow"], []])
def test_make_friction_rejects_an_unshaped_or_empty_observation(
    tmp_path: Path, args: list[str]
) -> None:
    repo = _make_repo(tmp_path)
    result = _make(repo, "friction", *args)
    assert result.returncode != 0
    assert "obstacle → cost → smallest fix" in result.stderr
    assert "tests are slow" not in result.stdout  # never echo the observation
    assert _records(repo) == []
