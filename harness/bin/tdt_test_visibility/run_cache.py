"""Lake-backed reuse for `verify-changed`: cached green nodeids at exact (sha, env fingerprint).

A cached result is evidence the lake already holds, never a new oracle. A selected file is
reusable only when every nodeid pytest currently collects for it (1) has a passing row in a green
run at the clean HEAD sha and the same environment fingerprint, and (2) has no failing or skipped
row in any run at that exact (sha, env). A changed env fingerprint (the fields runner_common's env
probes record: python/pillow/platform/corpus/model/parameters, never the hostname/cwd in extra), a
different sha, a dirty tree, a red/skip, a new nodeid, or a missing lake all rerun with a reason.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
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
    lag_seconds: int = 0
    pending_receipts: int = 0
    pending_runs: int = 0
    unparsed_lines: int = 0
    warning: str = ""


@dataclass(frozen=True)
class _Evidence:
    clean_runs: int
    matching_runs: int
    green_runs: int
    passes: dict[str, set[str]]
    bad: dict[str, set[str]]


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


def _evidence(conn: Any, sha: str, fingerprint: str, wanted: Sequence[str]) -> _Evidence:
    runs = conn.execute(
        "SELECT r.run_id, r.verdict, e.python_version, e.pillow_version, e.platform,"
        " e.corpus_present, e.model_files_present, e.parameters"
        " FROM runs r JOIN git_snapshots g ON g.run_id = r.run_id"
        " JOIN env_snapshots e ON e.run_id = r.run_id"
        " WHERE g.sha = ? AND g.dirty = false",
        [sha],
    ).fetchall()
    matching = [row for row in runs if env_fingerprint(_run_env(row)) == fingerprint]
    green_ids = {str(row[0]) for row in matching if str(row[1] or "") == "green"}
    if not matching:
        return _Evidence(len(runs), 0, 0, {}, {})
    marks = ", ".join("?" for _ in matching)
    file_marks = ", ".join("?" for _ in wanted)
    rows = conn.execute(
        "SELECT run_id, nodeid, replace(coalesce(file, ''), './', ''),"  # noqa: S608 - marks='?, ?'
        " lower(coalesce(outcome, '')) FROM test_results"
        f" WHERE run_id IN ({marks}) AND replace(coalesce(file, ''), './', '')"
        f" IN ({file_marks})",
        [*(str(row[0]) for row in matching), *wanted],
    ).fetchall()
    passes: dict[str, set[str]] = {}
    bad: dict[str, set[str]] = {}
    for run_id, nodeid, file_name, outcome in rows:
        file_key = _norm(str(file_name))
        node = str(nodeid)
        if str(run_id) in green_ids and str(outcome) in _PASS:
            passes.setdefault(file_key, set()).add(node)
        if str(outcome) not in _PASS:
            bad.setdefault(file_key, set()).add(node)
    return _Evidence(len(runs), len(matching), len(green_ids), passes, bad)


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
    plan = _decide(root, files, collect=collect, head=head, env=env, conn=conn)
    try:
        from . import lake_freshness

        fresh = lake_freshness.measure(conn=conn)
    except Exception:
        return plan
    warning = fresh.warning()
    tagged = replace(
        plan,
        lag_seconds=fresh.lag_seconds,
        pending_receipts=fresh.pending_receipts,
        pending_runs=fresh.pending_runs,
        unparsed_lines=fresh.unparsed_lines,
        warning=warning,
    )
    if plan.hit and fresh.pending_runs > 0:
        return replace(
            tagged,
            hit=False,
            nodeids=0,
            reason=(
                f"lake ingest lag: {fresh.pending_runs} pending run(s) un-ingested; "
                "run observe ingest"
            ),
        )
    return tagged


def _decide(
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
    if not wanted:
        return Plan(False, wanted, 0, "", "", "no selected files")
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

        lake_path = lake.lake_path()
        if not lake_path.is_file():
            return Plan(False, wanted, 0, sha, fingerprint, f"lake missing at {lake_path}")
        conn = lake.connect(read_only=True)
    try:
        evidence = _evidence(conn, sha, fingerprint, wanted)
    finally:
        if own and conn is not None:
            conn.close()
    if evidence.clean_runs == 0:
        return Plan(False, wanted, 0, sha, fingerprint, f"no clean run at sha {sha[:12]}")
    if evidence.matching_runs == 0:
        return Plan(
            False, wanted, 0, sha, fingerprint, f"env fingerprint mismatch at sha {sha[:12]}"
        )
    if evidence.green_runs == 0:
        return Plan(
            False, wanted, 0, sha, fingerprint, "no green run at this sha+env (red or unknown)"
        )
    cacheable: dict[str, set[str]] = {}
    for file_name in wanted:
        nodes = evidence.passes.get(file_name, set()) - evidence.bad.get(file_name, set())
        if nodes:
            cacheable[file_name] = nodes
        elif evidence.bad.get(file_name):
            return Plan(
                False, wanted, 0, sha, fingerprint, "red or skipped nodeid(s) at this sha+env"
            )
        else:
            return Plan(
                False, wanted, 0, sha, fingerprint, f"no cached green nodeids for {file_name}"
            )
    try:
        collected = collect(root, wanted)
    except Exception as exc:
        return Plan(
            False,
            wanted,
            0,
            sha,
            fingerprint,
            f"pytest collection error: {type(exc).__name__}: {exc}",
        )
    if collected is None:
        return Plan(False, wanted, 0, sha, fingerprint, "pytest collection failed")
    if not collected:
        return Plan(False, wanted, 0, sha, fingerprint, "pytest collection returned no nodeids")
    total = 0
    for file_name in wanted:
        current_nodes = {_norm(n) for n in (collected.get(file_name) or set())}
        if not current_nodes:
            return Plan(
                False,
                wanted,
                0,
                sha,
                fingerprint,
                f"pytest collection returned no nodeids for {file_name}",
            )
        missing = sorted(current_nodes - cacheable.get(file_name, set()))
        if missing:
            poisoned = [node for node in missing if node in evidence.bad.get(file_name, set())]
            if poisoned:
                return Plan(
                    False,
                    wanted,
                    0,
                    sha,
                    fingerprint,
                    f"red or skipped nodeid(s) for {file_name}: {', '.join(poisoned[:3])}",
                )
            return Plan(
                False,
                wanted,
                0,
                sha,
                fingerprint,
                f"new or uncached nodeid(s) for {file_name}: {', '.join(missing[:3])}",
            )
        total += len(current_nodes)
    return Plan(True, wanted, total, sha, fingerprint, "")
