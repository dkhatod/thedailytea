"""Shadow-mode coverage-based test selection (phase 4 step 2).

Implements the /tmp/covspike algorithm against the lake: direct coverage
hits on changed lines, one-hop neighbours (same test file / same desk,
from direct hits only), non-flaky history boost, new/changed test files,
always-core seam-check nodeids, and a >60% safety valve. Selection is
only logged (``selection_runs``); no runner enforces it yet.

Desk derivation: a source file's desk is the spike's ``desk_of`` path
rule. A test's desks are the desks of the sources it covers when coverage
exists, else a filename heuristic on ``test_results.file``
(``test_<desk>_...`` -> ``<desk>``) -- the cold-start fallback is
name-based by necessity and escapes will measure how wrong that is.

Always-core comes from ``harness.toml`` ``[seam_checks]`` via the harness
config loader (``env.load_toml``, the one loader ``seams`` uses through
``env.configure``) rather than ``seams.touched_seams``: that API needs the
global configure/restore dance and classifies per touched path, while
always-core is the whole table, unconditional (spike semantics). A direct
``tomllib`` read is the fallback when the loader cannot run.

Changed ranges come from ``git diff base head`` (``-U0`` hunks); any git
failure fails soft to a file-level list, then to no changes at all.
"""

from __future__ import annotations

import ast
import re
import shlex
import subprocess
import sys
import uuid
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from .coverage_collect import expand_lines

COVERAGE_MAX_AGE = timedelta(days=7)
MAX_FRACTION = 0.6
_FAIL_OUTCOMES = ("failed", "fail", "error")
_PASS_OUTCOMES = ("passed", "pass")
_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


@dataclass
class Selection:
    selected: dict[str, list[str]] = field(default_factory=dict)  # nodeid -> reasons
    mode: str = "coverage"  # coverage | fallback | all (safety valve)
    base: str = ""
    head: str = ""
    changed_files: list[str] = field(default_factory=list)
    changed_ranges: dict[str, list[tuple[int, int]]] = field(default_factory=dict)
    uncovered_changed: list[dict[str, Any]] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)

    def add(self, nodeid: str, reason: str) -> None:
        reasons = self.selected.setdefault(nodeid, [])
        if reason not in reasons:
            reasons.append(reason)

    def nodeids(self) -> list[str]:
        return sorted(self.selected)


def desk_of(path: str) -> str:
    """Source-file desk (spike rule): backend/app/<desk>/..., etc."""
    parts = path.split("/")
    if path.startswith("backend/app/") and len(parts) > 2:
        return parts[2]
    if path.startswith("frontend/src/lib/") and len(parts) > 3:
        return parts[3]
    if path.startswith("frontend/src/routes/") and len(parts) > 3:
        return parts[3]
    if path.startswith("harness/bin/tdt_test_visibility/"):
        return "visibility"
    if path.startswith("harness/"):
        return "harness"
    return parts[0] if parts else ""


def _is_code(path: str) -> bool:
    return path.startswith(
        ("backend/", "frontend/src/", "harness/", "scripts/")
    ) and not path.endswith((".md", ".json", ".txt", ".toml", ".yaml", ".yml"))


def _is_test_file(path: str) -> bool:
    name = Path(path).name
    return (
        (name.startswith("test_") and name.endswith(".py"))
        or name.endswith("_test.py")
        or ".test." in name
        or ".spec." in name
    )


def _test_file_desk(file: str) -> str:
    """Filename desk heuristic for tests with no coverage of their own."""
    parts = file.split("/")
    if "tests" in parts:
        parent = "/".join(parts[: parts.index("tests")])
        if parent.startswith(("backend/app/", "frontend/src/lib/")):
            desk = desk_of(parent + "/x")
            if desk:
                return desk
    if file.startswith("harness/tests/"):
        name = Path(file).name
        if name.startswith("test_visibility_") or name == "test_visibility.py":
            return "visibility"
        return "harness"
    stem = Path(file).name
    for suffix in (".test.", ".spec."):
        stem = stem.split(suffix)[0]
    stem = stem.removesuffix(".py")
    for prefix in ("test_", "tests_"):
        stem = stem.removeprefix(prefix)
    stem = stem.removesuffix("_test")
    stem = stem.removesuffix("_spec")
    tokens = [t for t in re.split(r"[^a-z0-9]+", stem.lower()) if t]
    tokens = [t for t in tokens if t not in ("test", "tests", "spec")]
    return tokens[0] if tokens else ""


def is_flaky(hist: dict[str, Any]) -> bool:
    """Spike definition: failures and passes under more than one signature."""
    return bool(
        hist.get("fails", 0) > 0
        and hist.get("passes", 0) > 0
        and len(hist.get("signatures") or ()) > 1
    )


def _rows(conn: Any, sql: str, params: Any = ()) -> list[tuple[Any, ...]]:
    """Fail-soft query: a lake predating a table reads as empty, not a crash."""
    try:
        cur = conn.execute(sql, list(params)) if params else conn.execute(sql)
        return [tuple(row) for row in cur.fetchall()]
    except Exception:
        return []


def _run_git(root: Path, args: list[str]) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            ["git", *args],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except Exception:
        return None


def _changed(
    root: Path, base: str, head: str
) -> tuple[list[str], dict[str, list[tuple[int, int]]], str | None, str]:
    """(files, ranges, error, resolved_head); ranges absent = file-level."""
    resolved = head
    rev = _run_git(root, ["rev-parse", head]) if head and not head.startswith("-") else None
    if rev is not None and rev.returncode == 0 and rev.stdout.strip():
        resolved = rev.stdout.strip()
    if not base or not head or base.startswith("-") or head.startswith("-"):
        return [], {}, "invalid ref", resolved
    names = _run_git(root, ["diff", "--name-only", "--no-color", base, head])
    if names is None or names.returncode != 0:
        return [], {}, "git diff failed", resolved
    name_list = [ln.strip() for ln in names.stdout.splitlines() if ln.strip()]
    diff = _run_git(root, ["diff", "--unified=0", "--no-color", base, head])
    if diff is None or diff.returncode != 0:
        return name_list, {}, "git diff failed", resolved
    files: list[str] = []
    ranges: dict[str, list[tuple[int, int]]] = {}
    current = ""
    removed = ""
    for line in diff.stdout.splitlines():
        if line.startswith("--- a/"):
            removed = line[6:]
        elif line.startswith("+++ b/"):
            current = line[6:]
            if current not in files:
                files.append(current)
        elif line.startswith("+++ /dev/null"):
            current = removed
            if current and current not in files:
                files.append(current)
        elif line.startswith("@@ ") and current:
            match = _HUNK_RE.match(line)
            if match:
                lo = int(match.group(1))
                count = int(match.group(2)) if match.group(2) else 1
                hi = lo + count - 1 if count > 0 else lo
                ranges.setdefault(current, []).append((lo, hi))
    for name in name_list:  # binary / rename-only entries have no hunks
        if name not in files:
            files.append(name)
    return files, ranges, None, resolved


def _discover_test_nodeids(root: Path, rel_file: str) -> list[str]:
    """AST-discover test nodeids in a changed python test file (no pytest run)."""
    if not rel_file.endswith(".py"):
        return []
    path = root / rel_file
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, SyntaxError, ValueError):
        return []
    nodeids: list[str] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test_"):
                nodeids.append(f"{rel_file}::{node.name}")
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
                    sub.name.startswith("test_")
                ):
                    nodeids.append(f"{rel_file}::{node.name}::{sub.name}")
    return nodeids


def _module_of(path: str) -> str:
    """Dotted import name for a python file, sys.path roots stripped.

    ``backend/`` and ``harness/bin/`` are the roots tests import from
    (``app.composition.walk``, ``tdt_test_visibility.selector``);
    ``__init__.py`` maps to its package. Non-python files have no module.
    """
    if not path.endswith(".py"):
        return ""
    parts = path[: -len(".py")].split("/")
    if parts[-1] == "__init__":
        parts.pop()
    if parts[:1] == ["backend"] or parts[:1] == ["harness"]:
        parts = parts[1:]
        if parts[:1] == ["bin"]:
            parts = parts[1:]
    return ".".join(part for part in parts if part)


def _imports_of(root: Path, rel_file: str) -> set[str]:
    """Every absolute module a python test file imports (AST, any nesting).

    ``from package import submodule`` contributes both names. Relative
    imports are skipped: they cannot be resolved without the package.
    """
    try:
        tree = ast.parse((root / rel_file).read_text(encoding="utf-8", errors="ignore"))
    except (OSError, SyntaxError, ValueError):
        return set()
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            mods.add(node.module)
            mods.update(f"{node.module}.{alias.name}" for alias in node.names if alias.name != "*")
    return mods


def _import_hits(imports: set[str], changed_modules: list[str]) -> list[str]:
    """Changed modules an import set binds, by dotted-prefix match.

    Exact, or a submodule prefix either way (changed package via a
    submodule; parent package re-exporting the changed submodule).
    One-component prefixes (``app``) are too broad to count.
    """
    hits: list[str] = []
    for module in changed_modules:
        for imp in imports:
            if (
                imp == module
                or (imp.startswith(module + ".") and module.count(".") >= 1)
                or (module.startswith(imp + ".") and imp.count(".") >= 1)
            ):
                hits.append(module)
                break
    return hits


def _seam_checks_table(root: Path) -> dict[str, Any]:
    """The ``[seam_checks]`` table via the harness config loader, tomllib fallback."""
    bin_dir = Path(__file__).resolve().parents[1]
    try:
        if str(bin_dir) not in sys.path:
            sys.path.insert(0, str(bin_dir))
        import env as harness_env  # flat import, as seams.py does

        cfg = harness_env.load_toml(root)
        checks = cfg.get("seam_checks") if isinstance(cfg, dict) else None
        if isinstance(checks, dict):
            return checks
    except BaseException:  # loader sys.exit(2)s on a malformed config
        checks = None
    try:
        import tomllib

        cfg = tomllib.loads((root / "harness/harness.toml").read_bytes().decode("utf-8"))
        checks = cfg.get("seam_checks")
        return checks if isinstance(checks, dict) else {}
    except Exception:
        return {}


def _core_nodeids(root: Path, universe_by_file: dict[str, list[str]]) -> dict[str, str]:
    core: dict[str, str] = {}
    for prefix, commands in _seam_checks_table(root).items():
        if not isinstance(commands, list):
            continue
        for command in commands:
            if not isinstance(command, str):
                continue
            with suppress(ValueError):
                tokens = shlex.split(command)
                for tok in tokens:
                    if ".py::" in tok:
                        core[tok] = f"core:seam_checks:{prefix}"
                    elif tok.endswith(".py") and "test" in Path(tok).name:
                        reason = f"core:seam_checks:{prefix}"
                        discovered = _discover_test_nodeids(root, tok) or universe_by_file.get(
                            tok, []
                        )
                        for nid in discovered:
                            core[nid] = reason
    return core


def _as_naive(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, str) and value:
        with suppress(ValueError):
            return datetime.fromisoformat(value.replace("Z", "")).replace(tzinfo=None)
    return None


def select_tests(
    conn: Any,
    base_ref: str,
    *,
    head_sha: str | None = None,
    root: str | Path | None = None,
) -> Selection:
    """Spike algorithm over the lake; see module docstring for the shape."""
    root_path = Path(root).resolve() if root else Path(__file__).resolve().parents[3]
    head = head_sha or "HEAD"
    changed_files, changed_ranges, git_error, resolved_head = _changed(root_path, base_ref, head)
    sel = Selection(
        base=base_ref,
        head=resolved_head,
        changed_files=changed_files,
        changed_ranges=changed_ranges,
    )
    code_files = [f for f in changed_files if _is_code(f) and not _is_test_file(f)]
    changed_desks = {desk_of(f) for f in code_files}

    # Universe + per-nodeid file/history from every observed run.
    history: dict[str, dict[str, Any]] = {}
    file_of: dict[str, str] = {}
    for nodeid, file, outcome, signature in _rows(
        conn,
        "SELECT t.nodeid, t.file, lower(coalesce(t.outcome, '')), t.signature"
        " FROM test_results t"
        " LEFT JOIN runs r ON r.run_id = t.run_id"
        " ORDER BY (r.started_at IS NULL), r.started_at DESC, r.run_id DESC",
    ):
        nodeid = str(nodeid)
        if file and nodeid not in file_of:
            file_of[nodeid] = str(file)
        hist = history.setdefault(nodeid, {"fails": 0, "passes": 0, "signatures": set()})
        if outcome in _FAIL_OUTCOMES:
            hist["fails"] += 1
            if signature:
                hist["signatures"].add(str(signature))
        elif outcome in _PASS_OUTCOMES:
            hist["passes"] += 1
    universe: set[str] = set(history)

    # Latest ok pytest coverage run; stale means fallback like cold start.
    # Runner-aware, mirroring lake.coverage_completeness: vitest coverage
    # rows carry test-*file* nodeids (file-level attribution), so consuming
    # a vitest run here would add file paths as selected nodeids and mix
    # granularities. The run filter is the single choke point: both
    # test_coverage queries below key off this run_id, and one run_id is
    # one producer's run. NULL runner is legacy pytest. A pre-runner lake
    # opened read-only has no runner column at all (ensure_schema never
    # ran): retry unfiltered there, where every run is legacy pytest.
    # _rows alone cannot express this — it swallows the missing-column
    # error into the same [] a vitest-only lake legitimately returns.
    coverage_run: str | None = None
    stale = True
    try:
        cov_rows = [
            tuple(row)
            for row in conn.execute(
                "SELECT run_id, collected_at FROM coverage_runs WHERE ok"
                " AND coalesce(runner, 'pytest') = 'pytest'"
                " ORDER BY (collected_at IS NULL), collected_at DESC, run_id DESC LIMIT 1"
            ).fetchall()
        ]
    except Exception:  # pre-runner lake opened read-only (no ensure_schema)
        cov_rows = _rows(
            conn,
            "SELECT run_id, collected_at FROM coverage_runs WHERE ok"
            " ORDER BY (collected_at IS NULL), collected_at DESC, run_id DESC LIMIT 1",
        )
    if cov_rows:
        coverage_run = str(cov_rows[0][0])
        collected = _as_naive(cov_rows[0][1])
        stale = collected is None or (
            datetime.now(UTC).replace(tzinfo=None) - collected > COVERAGE_MAX_AGE
        )

    cov_desks: dict[str, set[str]] = {}
    cov_files: set[str] = set()
    covered_lines: dict[str, set[int]] = {}
    direct: list[str] = []
    direct_srcs: dict[str, list[str]] = {}
    if coverage_run and not stale:
        for nodeid, src in _rows(
            conn,
            "SELECT nodeid, source_file FROM test_coverage WHERE run_id = ?",
            [coverage_run],
        ):
            cov_desks.setdefault(str(nodeid), set()).add(desk_of(str(src)))
            cov_files.add(str(src))
            universe.add(str(nodeid))
        if cov_files:
            # One parameterized query for the run; filter to changed files
            # in Python (nightly coverage rows are a modest, bounded set).
            code_set = set(code_files)
            for nodeid, src, line_ranges in _rows(
                conn,
                "SELECT nodeid, source_file, line_ranges FROM test_coverage WHERE run_id = ?",
                [coverage_run],
            ):
                if str(src) not in code_set:
                    continue
                lines = expand_lines(list(line_ranges or []))
                covered_lines.setdefault(str(src), set()).update(lines)
                changed = changed_ranges.get(str(src))
                if not changed or lines & {ln for lo, hi in changed for ln in range(lo, hi + 1)}:
                    direct.append(str(nodeid))
                    direct_srcs.setdefault(str(nodeid), []).append(str(src))

    def test_desks(nodeid: str) -> set[str]:
        desks = set(cov_desks.get(nodeid) or set())
        file = file_of.get(nodeid) or nodeid.split("::")[0]
        desk = _test_file_desk(file)
        if desk:
            desks.add(desk)
        return desks

    usable = bool(coverage_run and not stale and cov_files)
    if usable:
        sel.mode = "coverage"
        for nid in sorted(set(direct)):
            for src in sorted(set(direct_srcs.get(nid, []))):
                changed = changed_ranges.get(src)
                suffix = ",".join(f"{lo}-{hi}" for lo, hi in changed) if changed else "file-level"
                sel.add(nid, f"direct:{src}:{suffix}")
        direct_desks: set[str] = set()
        for nid in direct:
            direct_desks.update(test_desks(nid))
        direct_files = {n.split("::")[0] for n in direct}
        for nid in sorted(universe):
            if nid in sel.selected:
                continue
            if nid.split("::")[0] in direct_files:
                sel.add(nid, f"neighbour:same-file:{nid.split('::')[0]}")
            elif test_desks(nid) & direct_desks:
                desk = sorted(test_desks(nid) & direct_desks)[0]
                sel.add(nid, f"neighbour:same-desk:{desk}")
        for nid in sorted(history):
            hist = history[nid]
            if hist["fails"] > 0 and not is_flaky(hist) and test_desks(nid) & changed_desks:
                sigs = ",".join(sorted(hist["signatures"]))
                sel.add(nid, f"history:failures={hist['fails']}:signatures={sigs}")
    else:
        sel.mode = "fallback"
        for nid in sorted(universe):
            hit = test_desks(nid) & changed_desks
            if hit:
                sel.add(nid, f"fallback:same-desk:{sorted(hit)[0]}")

    # Import channel (both modes, parsed once per call): an importer binds
    # a changed module at import time, which the filename-desk heuristic
    # (test_walk_progress: "walk" != "composition", the proven escape) and
    # line coverage (changed lines never executed by the importer) miss.
    # Candidates: universe python test files + backend/tests on disk
    # (nodeids discovered for files the lake has not seen). Other test
    # kinds keep their existing channels.
    changed_modules = sorted(module for module in (_module_of(f) for f in code_files) if module)
    if changed_modules:
        universe_by_file: dict[str, list[str]] = {}
        for nid in universe:
            universe_by_file.setdefault(file_of.get(nid) or nid.split("::")[0], []).append(nid)
        candidates = {rel for rel in universe_by_file if rel.endswith(".py") and _is_test_file(rel)}
        tests_root = root_path / "backend" / "tests"
        if tests_root.is_dir():
            candidates.update(
                p.relative_to(root_path).as_posix()
                for p in tests_root.rglob("*.py")
                if _is_test_file(p.name)
            )
        for rel in sorted(candidates):
            hits = _import_hits(_imports_of(root_path, rel), changed_modules)
            if not hits:
                continue
            nodeids = universe_by_file.get(rel) or _discover_test_nodeids(root_path, rel)
            for nid in nodeids:
                for module in hits:
                    sel.add(nid, f"import:{module}")
                universe.add(nid)

    # Uncovered changed ranges, reported explicitly (never silently dropped).
    for src in code_files:
        changed = changed_ranges.get(src)
        if not usable:
            sel.uncovered_changed.append(
                {"file": src, "ranges": [list(r) for r in changed] if changed else []}
            )
        elif changed:
            missing = [
                [lo, hi]
                for lo, hi in changed
                if not (covered_lines.get(src) or set()) & set(range(lo, hi + 1))
            ]
            if missing:
                sel.uncovered_changed.append({"file": src, "ranges": missing})
        elif src not in cov_files:
            sel.uncovered_changed.append({"file": src, "ranges": []})

    # Changed/new test files always run themselves.
    universe_by_file: dict[str, list[str]] = {}
    for nid in universe:
        universe_by_file.setdefault(file_of.get(nid) or nid.split("::")[0], []).append(nid)
    changed_test_nodeids: dict[str, list[str]] = {}
    for f in changed_files:
        if _is_test_file(f):
            found = _discover_test_nodeids(root_path, f) or universe_by_file.get(f, [])
            changed_test_nodeids[f] = found
            for nid in found:
                sel.add(nid, f"new-test:{f}")
                universe.add(nid)

    # Always-core last; it never expands neighbours (spike rule).
    for nid, why in sorted(_core_nodeids(root_path, universe_by_file).items()):
        sel.add(nid, why)
        universe.add(nid)

    sel.stats = {
        "selected": len(sel.selected),
        "universe": len(universe),
        "changed_files": len(changed_files),
        "coverage_run_id": coverage_run,
        "coverage_usable": usable,
        "stale_coverage": stale or not usable,
        "safety_valve": False,
        "git_error": git_error,
    }
    if universe and len(sel.selected) > MAX_FRACTION * len(universe):
        for nid in sorted(universe):
            sel.add(nid, "safety-valve:selection-too-broad")
        sel.mode = "all"
        sel.stats["safety_valve"] = True
        sel.stats["selected"] = len(sel.selected)
    return sel


def record_selection(conn: Any, selection: Selection, pr: str | int) -> str:
    """Persist one shadow selection; returns its generated run_id."""
    from . import lake as lake_mod

    lake_mod.ensure_schema(conn)
    created = datetime.now(UTC).replace(tzinfo=None)
    run_id = f"sel-{created.strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:8]}"
    nodeids = selection.nodeids()
    reasons = [";".join(selection.selected[nid]) for nid in nodeids]
    conn.execute(
        "INSERT INTO selection_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            run_id,
            str(pr),
            selection.base or None,
            selection.head or None,
            nodeids,
            reasons,
            list(selection.changed_files),
            selection.mode,
            None,
            None,
            created,
        ],
    )
    return run_id


def compute_escapes(conn: Any, selection_run_id: str) -> dict[str, Any]:
    """Score later-run failures against a recorded selection (spike metric).

    Later = runs started after the selection was recorded. A failure pair
    (nodeid, signature) escapes unless its nodeid was selected, the nodeid
    is flaky on prior history, or the signature was seen before the
    selection. ``rate`` is escaped pairs over all not-selected failure
    pairs. Results are persisted back onto the selection row.
    """
    rows = _rows(
        conn,
        "SELECT pr, selected_nodeids, created_at FROM selection_runs"
        " WHERE run_id = ? ORDER BY created_at DESC",
        [selection_run_id],
    )
    if not rows:
        raise ValueError(f"unknown selection run: {selection_run_id}")
    pr, selected_raw, created_raw = rows[0]
    selected = {str(n) for n in (selected_raw or [])}
    created = _as_naive(created_raw)

    prior: dict[str, dict[str, Any]] = {}
    if created is not None:
        for nodeid, outcome, signature in _rows(
            conn,
            "SELECT t.nodeid, lower(coalesce(t.outcome, '')), t.signature"
            " FROM test_results t JOIN runs r ON r.run_id = t.run_id"
            " WHERE r.started_at <= ?",
            [created],
        ):
            hist = prior.setdefault(str(nodeid), {"fails": 0, "passes": 0, "signatures": set()})
            if outcome in _FAIL_OUTCOMES:
                hist["fails"] += 1
                if signature:
                    hist["signatures"].add(str(signature))
            elif outcome in _PASS_OUTCOMES:
                hist["passes"] += 1

    later_sql = (
        "SELECT t.nodeid, t.signature FROM test_results t"
        " JOIN runs r ON r.run_id = t.run_id"
        " WHERE lower(coalesce(t.outcome, '')) IN ('failed', 'fail', 'error')"
    )
    pairs: set[tuple[str, str]] = set()
    params: list[Any] = []
    if created is not None:
        later_sql += " AND r.started_at > ?"
        params.append(created)
    for nodeid, signature in _rows(conn, later_sql, params):
        pairs.add((str(nodeid), str(signature or "")))

    escaped_pairs: set[tuple[str, str]] = set()
    excused = 0
    in_selected = 0
    not_selected = 0
    for nodeid, signature in pairs:
        if nodeid in selected:
            in_selected += 1
            continue
        not_selected += 1
        hist = prior.get(nodeid, {})
        if is_flaky(hist) or (signature and signature in hist.get("signatures", set())):
            excused += 1
        else:
            escaped_pairs.add((nodeid, signature))
    escaped_nodeids = sorted({n for n, _s in escaped_pairs})
    escaped_signatures = sorted({s for _n, s in escaped_pairs if s})
    result: dict[str, Any] = {
        "run_id": selection_run_id,
        "pr": str(pr),
        "escaped": len(escaped_pairs),
        "excused": excused,
        "failures": not_selected,
        "failures_total": len(pairs),
        "failures_in_selected": in_selected,
        "rate": (len(escaped_pairs) / not_selected) if not_selected else 0.0,
        "escaped_nodeids": escaped_nodeids,
        "escaped_signatures": escaped_signatures,
    }
    conn.execute(
        "UPDATE selection_runs SET escaped_nodeids = ?, escaped_signatures = ?"
        " WHERE run_id = ? AND pr = ?",
        [escaped_nodeids, escaped_signatures, selection_run_id, str(pr)],
    )
    return result
