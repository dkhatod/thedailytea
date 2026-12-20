"""Shared visibility fixtures: real-repo selection setup and run-cache run dirs.

The real-repo fixture `test_visibility_selector*` builds: git, files, commits, lake.
Everything here writes **real** files into a real `git init` repo and commits them,
because the point of the selection is that it reads a checkout, not a dict -- `git diff
base..head` on the fixture is how a test proves the commit it reasoned about exists.
`write_run` writes real observe-format run files and folds them through production
`lake.ingest_run`; `nested_repo` builds a committed git repo under the ignored cache
root and removes it on exit.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager, suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"

if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import lake, selector  # noqa: E402
from tdt_test_visibility.coverage_collect import compress_lines, expand_lines  # noqa: E402

# Shared lake seeding, loaded by path: pytest's importlib mode never puts
# this directory on sys.path (see test_schemathesis_app.py).
_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_result = _seedutil.insert_result
insert_row = _seedutil.insert_row
insert_run = _seedutil.insert_run
seed_conn = _seedutil.seed_conn

WALK = "backend/tests/test_composition_pipeline.py::test_walk_fills_sections"
CONTRACT = "backend/tests/test_composition_pipeline.py::test_contract_shape"
STATE = "backend/tests/test_composition_state.py::test_state_advances"
PLUG = "backend/tests/test_plugins_blocks.py::test_inline_code"
API = "backend/tests/test_api_users.py::test_list_users"
NEW = "backend/tests/test_new_thing.py::test_new_thing_works"

FILES = {
    WALK: "backend/tests/test_composition_pipeline.py",
    CONTRACT: "backend/tests/test_composition_pipeline.py",
    STATE: "backend/tests/test_composition_state.py",
    PLUG: "backend/tests/test_plugins_blocks.py",
    API: "backend/tests/test_api_users.py",
}

COVERAGE: dict[str, dict[str, set[int]]] = {
    WALK: {"backend/app/composition/walk.py": set(range(51, 181))},
    CONTRACT: {"backend/app/composition/walk.py": set(range(200, 241))},
    STATE: {"backend/app/composition/walk_state.py": set(range(10, 91))},
    PLUG: {"backend/app/plugins/blocks.py": set(range(44, 102))},
    API: {"backend/app/api/users.py": set(range(1, 81))},
}


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, timeout=30, check=True
    )
    return proc.stdout.strip()


def _commit(root: Path, message: str) -> str:
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", message)
    return _git(root, "rev-parse", "HEAD")


def _numbered(path: Path, lines: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"line_{n} = {n}\n" for n in range(1, lines + 1)), encoding="utf-8")


def _rewrite_lines(path: Path, lo: int, hi: int) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    for n in range(lo, hi + 1):
        lines[n - 1] = f"changed_{n} = {n}"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _repo(tmp_path: Path) -> tuple[Path, str]:
    """Mini repo with a base commit; scenarios add their own head commit."""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "selector@" + "test.invalid")
    _git(root, "config", "user.name", "Selector Test")
    _numbered(root / "backend/app/composition/walk.py", 320)
    _numbered(root / "backend/app/composition/walk_state.py", 120)
    _numbered(root / "backend/app/plugins/blocks.py", 120)
    _numbered(root / "backend/app/api/users.py", 120)
    (root / "docs").mkdir()
    (root / "docs/decisions.md").write_text("# Decisions\n\nline one\n", encoding="utf-8")
    (root / "harness").mkdir()
    # A checkout declares where its python lives (`[visibility]`); the library holds no product
    # directory in a constant, so the rig says what `harness/harness.toml` says.
    (root / "harness/harness.toml").write_text(
        '[visibility]\npath_roots = ["backend/", ""]\nscan_roots = ["backend"]\n\n'
        "[seam_checks]\n"
        f'"backend/app/composition/" = ["uv run pytest {CONTRACT} -q --durations=10"]\n',
        encoding="utf-8",
    )
    for rel in set(FILES.values()):
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("def placeholder():\n    pass\n", encoding="utf-8")
    return root, _commit(root, "base")


def _head(root: Path, mutate: Any) -> str:
    mutate(root)
    return _commit(root, "head")


def _conn() -> Any:
    return seed_conn()


def _seed_run(
    conn: Any,
    run_id: str,
    started: datetime,
    *,
    verdict: str = "green",
    stage: str = "verify",
) -> None:
    insert_run(
        conn,
        run_id=run_id,
        started_at=started,
        finished_at=started,
        stage=stage,
        exit_code=0 if verdict == "green" else 1,
        verdict=verdict,
        passed=1,
        failed=0 if verdict == "green" else 1,
        skipped=0,
        xfail=0,
        host="test-host",
    )


def _seed_result(
    conn: Any,
    run_id: str,
    nodeid: str,
    outcome: str,
    signature: str | None = None,
) -> None:
    insert_result(
        conn,
        run_id=run_id,
        nodeid=nodeid,
        file=FILES[nodeid],
        line=1,
        outcome=outcome,
        reason_code=None,
        signature=signature,
        setup_ms=1,
        call_ms=1,
        teardown_ms=1,
        total_ms=3,
        attempt=1,
        skip_reason=None,
    )


def _seed_lake(
    conn: Any,
    *,
    coverage: bool = True,
    collected_at: datetime | None = None,
) -> None:
    """Prior history: API fails twice (one signature), STATE is flaky (3f/3p)."""
    base = datetime(2026, 1, 1)
    seq = 0

    def history(nodeid: str, outcome: str, signature: str | None = None) -> None:
        nonlocal seq
        seq += 1
        run_id = f"hist-{seq:03d}"
        _seed_run(conn, run_id, base + timedelta(days=seq))
        _seed_result(conn, run_id, nodeid, outcome, signature)

    for nid in FILES:
        history(nid, "passed")
    history(API, "failed", "sigA")
    history(API, "failed", "sigA")
    for sig in ("sigX", "sigY", "sigX"):
        history(STATE, "failed", sig)
        history(STATE, "passed")
    for sig in ("sigP1", "sigP2"):
        history(PLUG, "failed", sig)
        history(PLUG, "passed")
    if coverage:
        run_id = "cov-nightly"
        _seed_run(conn, run_id, base + timedelta(days=90))
        insert_row(
            conn,
            "coverage_runs",
            run_id=run_id,
            ok=True,
            collected_at=collected_at or datetime.now(UTC).replace(tzinfo=None),
        )
        for nid, per_file in COVERAGE.items():
            for src, lines in per_file.items():
                assert expand_lines(compress_lines(lines)) == lines
                insert_row(
                    conn,
                    "test_coverage",
                    run_id=run_id,
                    nodeid=nid,
                    source_file=src,
                    line_ranges=compress_lines(lines),
                    sha="sha-" + src,
                )


def _select(conn: Any, root: Path, base: str, head: str) -> selector.Selection:
    return selector.select_tests(conn, base, head_sha=head, root=root)


def _snapshot_at(conn: Any, run_id: str, sha: str, *, dirty: bool = False) -> None:
    insert_row(conn, "git_snapshots", run_id=run_id, sha=sha, branch="main", dirty=dirty)


def write_run(
    base: Path,
    run_id: str,
    rows: Sequence[tuple[str, str, str]] = (),
    *,
    sha: str,
    env: Mapping[str, Any],
    verdict: str = "green",
    dirty: bool = False,
) -> Path:
    """Write a real observe-format run dir and fold it through production ingest.

    Refuses unless ``VISIBILITY_HOME`` names the test runs dir, so production ingest
    cannot write a synthetic run into the shared checkout's lake.
    """
    if not os.environ.get("VISIBILITY_HOME"):
        raise RuntimeError(
            "write_run requires VISIBILITY_HOME to name the test runs dir "
            '(e.g. monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs")))'
            " so production lake.ingest_run never writes the shared checkout lake"
        )
    run_dir = base / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    stamp = "2026-01-01T10:00:00.000000Z"
    code = 0 if verdict == "green" else 1
    manifest = {
        "schema": 1,
        "run": run_id,
        "stage": "verify-changed",
        "attempt": 1,
        "git_sha": sha,
        "runner": "pytest",
        "is_pytest": True,
        "started_utc": stamp,
        "runner_versions": {},
    }
    snapshot = {
        "env": {
            "python_version": env["python_version"],
            "pillow_version": env["pillow_version"],
            "platform": env["platform"],
            "corpus_present": env["corpus_present"],
            "model_files_present": env["model_files_present"],
            "parameters": env["parameters"],
            "extra": {"hostname": "test-host", "cwd": str(run_dir)},
        },
        "git": {
            "sha": sha,
            "branch": "test",
            "dirty": dirty,
            "subject": "test",
            "committed_at": None,
        },
    }

    def event(sequence: int, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "ts_utc": stamp,
            "mono_ms": sequence,
            "local_sequence": sequence,
            "kind": kind,
            "run": run_id,
            "stage": "verify-changed",
            "attempt": 1,
            "pid": 1,
            "payload": payload,
        }

    events = [event(1, "run.begin", {"command_shape": "pytest"}), event(2, "stage.begin", {})]
    for index, (nodeid, file_name, outcome) in enumerate(rows, start=3):
        events.append(
            event(
                index,
                "outcome",
                {
                    "nodeid": nodeid,
                    "file": file_name,
                    "outcome": outcome,
                    "reason_code": outcome,
                },
            )
        )
    next_sequence = len(events) + 1
    events.extend(
        [
            event(next_sequence, "stage.end", {"exit": code, "wall_ms": 1}),
            event(
                next_sequence + 1,
                "run.exit",
                {"exit": code, "termination": None, "wall_ms": 1},
            ),
            event(next_sequence + 2, "run.end", {"exit": code}),
        ]
    )
    (run_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (run_dir / "snapshot.json").write_text(json.dumps(snapshot), encoding="utf-8")
    (run_dir / "events.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
    )
    (run_dir / "summary.json").write_text(
        json.dumps({"verdict": verdict, "exit": code}), encoding="utf-8"
    )
    assert lake.ingest_run(run_dir) == run_id
    return run_dir


@contextmanager
def nested_repo(
    files: Mapping[str, str],
    *,
    cache_root: Path | None = None,
) -> Iterator[Path]:
    """A committed git repo under the ignored cache root, removed on exit."""
    root = ROOT / ".cache" if cache_root is None else cache_root
    root.mkdir(parents=True, exist_ok=True)
    repo_dir = Path(tempfile.mkdtemp(prefix="nested-repo-", dir=root))
    try:
        _git(repo_dir, "init", "-q")
        _git(repo_dir, "config", "user.email", "nested@test.invalid")
        _git(repo_dir, "config", "user.name", "Nested Test")
        for rel, text in {
            ".gitignore": ".pytest_cache/\n__pycache__/\n",
            "pytest.ini": "[pytest]\n",
            **files,
        }.items():
            target = repo_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        _commit(repo_dir, "base")
        yield repo_dir
    finally:
        if repo_dir.exists():
            shutil.rmtree(repo_dir)
        with suppress(OSError):
            root.rmdir()
