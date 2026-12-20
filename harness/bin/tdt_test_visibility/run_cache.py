"""Lake-backed reuse for `verify-changed`: cached green nodeids at exact (sha, env fingerprint).

A cached result is evidence the lake already holds, never a new oracle. A selected file is
reusable only when every nodeid pytest currently collects for it (1) has a passing row in a green
run at the clean HEAD sha and the same environment fingerprint, and (2) has no failing or skipped
row in any run at that exact (sha, env). A changed env fingerprint (the fields runner_common's env
probes record: python/pillow/platform/corpus/model/parameters, never the hostname/cwd in extra), a
different sha, a dirty tree, a red/skip, a new nodeid, or a missing lake all rerun.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from harness.core import proc

from .common import canonical

_PASS = ("passed", "pass")
_ENV_FIELDS = (
    "python_version",
    "pillow_version",
    "platform",
    "corpus_present",
    "model_files_present",
    "parameters",
)


@dataclass(frozen=True)
class Plan:
    """The cache decision: `hit` means every collected nodeid is green at this exact key."""

    hit: bool
    files: tuple[str, ...]
    nodeids: int
    sha: str
    fingerprint: str
    reason: str


def _norm(path: str) -> str:
    return str(path or "").replace("\\", "/").removeprefix("./")


def _parameters(value: Any) -> dict[str, Any]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def env_fingerprint(env: Mapping[str, Any]) -> str:
    """Stable digest of the env_snapshots columns that can change a test outcome."""
    payload = {
        "python_version": env.get("python_version"),
        "pillow_version": env.get("pillow_version"),
        "platform": env.get("platform"),
        "corpus_present": env.get("corpus_present"),
        "model_files_present": env.get("model_files_present"),
        "parameters": _parameters(env.get("parameters")),
    }
    return hashlib.sha256(canonical(payload).encode("utf-8")).hexdigest()


def current_env(cwd: Path | None = None) -> dict[str, Any]:
    """The env section build_snapshot would record, without its git probes."""
    from .runner_common import PROBES

    root = Path(cwd) if cwd is not None else Path.cwd()
    env: dict[str, Any] = {}
    for key, probe in PROBES:
        if not key.startswith("env."):
            continue
        name = key.split(".", 1)[1]
        try:
            env[name] = probe(root)
        except Exception:
            env[name] = None
    return env


def head_state(root: Path) -> tuple[str | None, bool]:
    """(HEAD sha, worktree clean) using the same git status --porcelain as the run snapshot."""
    head = proc.run(("git", "rev-parse", "HEAD"), cwd=root, timeout=10)
    if not head.ok:
        return None, False
    sha = str(head.stdout).strip() or None
    status = proc.run(("git", "status", "--porcelain"), cwd=root, timeout=10)
    return (sha, status.ok and not str(status.stdout).strip()) if sha else (None, False)


def _run_env(row: Sequence[Any]) -> dict[str, Any]:
    return {name: row[index] for index, name in enumerate(_ENV_FIELDS, start=2)}


def lookup(conn: Any, sha: str, fingerprint: str, files: Sequence[str]) -> dict[str, set[str]]:
    """Per-file cacheable green nodeids at exact clean sha + env fingerprint.

    Passes come only from green runs; any non-pass outcome (failed/skipped/error/unknown) in any
    run at the same clean sha and env poisons that nodeid, so a red is never cached.
    """
    wanted = tuple(dict.fromkeys(_norm(f) for f in files if f))
    if not wanted:
        return {}
    runs = conn.execute(
        "SELECT r.run_id, r.verdict, e.python_version, e.pillow_version, e.platform,"
        " e.corpus_present, e.model_files_present, e.parameters"
        " FROM runs r JOIN git_snapshots g ON g.run_id = r.run_id"
        " JOIN env_snapshots e ON e.run_id = r.run_id"
        " WHERE g.sha = ? AND g.dirty = false",
        [sha],
    ).fetchall()
    green: set[str] = set()
    all_ids: list[str] = []
    for row in runs:
        if env_fingerprint(_run_env(row)) != fingerprint:
            continue
        run_id = str(row[0])
        all_ids.append(run_id)
        if str(row[1] or "") == "green":
            green.add(run_id)
    if not all_ids:
        return {}
    marks = ", ".join("?" for _ in all_ids)
    file_marks = ", ".join("?" for _ in wanted)
    rows = conn.execute(
        "SELECT run_id, nodeid, replace(coalesce(file, ''), './', ''),"  # noqa: S608 - marks='?, ?'
        " lower(coalesce(outcome, '')) FROM test_results"
        f" WHERE run_id IN ({marks}) AND replace(coalesce(file, ''), './', '')"
        f" IN ({file_marks})",
        [*all_ids, *wanted],
    ).fetchall()
    passes: dict[str, set[str]] = {}
    bad: dict[str, set[str]] = {}
    for run_id, nodeid, file_name, outcome in rows:
        file_key = _norm(str(file_name))
        node = str(nodeid)
        if str(run_id) in green and str(outcome) in _PASS:
            passes.setdefault(file_key, set()).add(node)
        if str(outcome) not in _PASS:
            bad.setdefault(file_key, set()).add(node)
    return {
        file_key: (nodes - bad.get(file_key, set()))
        for file_key, nodes in passes.items()
        if nodes - bad.get(file_key, set())
    }


def collect_nodeids(root: Path, files: Sequence[str]) -> dict[str, set[str]] | None:
    """Current pytest nodeids per selected file, or None when collection fails."""
    if not files:
        return {}
    done = proc.run(
        (
            "uv",
            "run",
            "python",
            "-m",
            "pytest",
            *files,
            "--collect-only",
            "-q",
            "-p",
            "no:randomly",
        ),
        cwd=root,
        timeout=180,
    )
    if not done.ok:
        return None
    wanted = {_norm(f) for f in files}
    grouped: dict[str, set[str]] = {}
    for raw in str(done.stdout).splitlines():
        line = raw.strip()
        if "::" not in line:
            continue
        file_part = _norm(line.split("::", 1)[0])
        if file_part in wanted:
            grouped.setdefault(file_part, set()).add(line)
    return grouped


def check(
    root: Path,
    files: Sequence[str],
    *,
    collect: Callable[[Path, Sequence[str]], dict[str, set[str]] | None] = collect_nodeids,
    head: Callable[[Path], tuple[str | None, bool]] = head_state,
    env: Mapping[str, Any] | None = None,
    conn: Any = None,
) -> Plan:
    """The full decision: exact (nodeid, clean sha, env fingerprint) or a measured rerun."""
    wanted = tuple(dict.fromkeys(_norm(f) for f in files if f))
    sha, clean = head(root)
    if not sha:
        return Plan(False, wanted, 0, "", "", "no git sha")
    current = dict(env) if env is not None else current_env(root)
    fingerprint = env_fingerprint(current)
    if not clean:
        return Plan(False, wanted, 0, sha, fingerprint, "worktree is dirty; sha does not name it")
    own = conn is None
    if conn is None:
        from . import lake

        conn = lake.connect(read_only=True)
    try:
        green = lookup(conn, sha, fingerprint, wanted)
    finally:
        if own and conn is not None:
            conn.close()
    if not wanted or any(not green.get(f) for f in wanted):
        return Plan(False, wanted, 0, sha, fingerprint, "no cached green nodeids at this sha+env")
    collected = collect(root, wanted)
    if not collected:
        return Plan(False, wanted, 0, sha, fingerprint, "pytest collection returned no nodeids")
    total = 0
    for file_name in wanted:
        current_nodes = {_norm(n) for n in (collected.get(file_name) or set())}
        if not current_nodes or not current_nodes <= green.get(file_name, set()):
            return Plan(
                False,
                wanted,
                0,
                sha,
                fingerprint,
                f"not every collected nodeid is cached for {file_name}",
            )
        total += len(current_nodes)
    return Plan(True, wanted, total, sha, fingerprint, "")
