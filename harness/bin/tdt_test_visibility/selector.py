"""Shadow-mode coverage-based test selection (phase 4 step 2).

Implements the /tmp/covspike algorithm against the lake: direct coverage
hits on changed lines, one-hop neighbours (same test file / same desk,
from direct hits only), non-flaky history boost, new/changed test files,
import reachability through the reverse dependency closure (``C <- B <- A``,
``selector_closure.py``), always-core seam-check nodeids, and a >60% safety
valve. Selection is only logged (``selection_runs``); no runner enforces it
yet, and the numbers that qualify it (how much of the graph is built, how
often a recorded selection was wrong) are printed beside it by
``impact_numbers.py``.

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

Changed ranges come from ``git diff base head`` (``-U0`` hunks, read by
``selector_diff.changed``); any git failure fails soft to a file-level
list, then to no changes at all.
"""

from __future__ import annotations

import ast
import re
import shlex
import sys
import uuid
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from .coverage_collect import expand_lines
from .run_completion import latest_complete_coverage_run
from .selector_closure import MAX_TEST_DEPTH, ModuleGraph
from .selector_diff import changed as diff_changed
from .selector_imports import _import_candidates, _module_of

COVERAGE_MAX_AGE = timedelta(days=7)
MAX_FRACTION = 0.6
_FAIL_OUTCOMES = ("failed", "fail", "error")
_PASS_OUTCOMES = ("passed", "pass")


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
    changed_files, changed_ranges, git_error, resolved_head = diff_changed(
        root_path, base_ref, head
    )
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

    # Newest coverage run whose own record says it finished. A killed run is skipped by
    # name, never consumed silently: `run_completion.latest_complete_coverage_run` owns the
    # pick and the one line that says which run and why (`pick.note`, in `stats`).
    pick = latest_complete_coverage_run(conn)
    coverage_run, collected = pick.run_id, _as_naive(pick.collected_at)
    stale = (
        coverage_run is None
        or collected is None
        or (datetime.now(UTC).replace(tzinfo=None) - collected > COVERAGE_MAX_AGE)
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

    # Import channel (both modes, the closure computed once per call): a test
    # binds a changed file at import time, directly or through the modules in
    # between -- the reverse closure C <- B <- A, depth-capped so a deep
    # chain cannot select everything (selector_closure.py). Reasons name the
    # changed module and the depth reached (``import:app.comp.deep.c (depth
    # 3)``) because a reader must be able to judge an impact that went through
    # two modules. Candidates: universe python test files + backend/tests on
    # disk (nodeids discovered for files the lake has not seen). Other test
    # kinds keep their existing channels.
    closure_paths = [path for path in code_files if path.endswith(".py")]
    closure_depth = 0
    closure_files = 0
    closure_cap_hit: list[str] = []
    # The nodeids this channel selected, and the subset the lake had never
    # seen: the valve must not count the second set as existing universe.
    closure_selected: set[str] = set()
    closure_discovered: set[str] = set()
    if closure_paths:
        universe_by_file: dict[str, list[str]] = {}
        for nid in universe:
            universe_by_file.setdefault(file_of.get(nid) or nid.split("::")[0], []).append(nid)
        graph = ModuleGraph(root_path)
        closure = graph.reverse_closure(closure_paths)
        closure_files, closure_cap_hit = len(closure.by_file), closure.cap_hit
        for rel in sorted(_import_candidates(root_path, universe_by_file, _is_test_file)):
            reached = closure.reach(rel)
            if reached is None:
                continue
            target, depth = reached
            closure_depth = max(closure_depth, depth)
            nodeids = universe_by_file.get(rel) or _discover_test_nodeids(root_path, rel)
            for nid in nodeids:
                sel.add(nid, f"import:{_module_of(target) or target} (depth {depth})")
                closure_selected.add(nid)
                if nid not in universe:
                    closure_discovered.add(nid)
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
        # The universe the valve and the printed breadth are measured
        # against: the lake's tests, not that set plus the closure's answer.
        "universe": len(universe) - len(closure_discovered),
        "changed_files": len(changed_files),
        "coverage_run_id": coverage_run,
        "coverage_note": pick.note,
        "coverage_usable": usable,
        "stale_coverage": stale or not usable,
        "safety_valve": False,
        "git_error": git_error,
        # The import closure's own shape, printed beside the selection: the
        # deepest test-to-changed-module depth reached, the nodeids it selected
        # (its breadth against `universe`), how many of those the lake had
        # never run, and any module whose importers fell past the cap
        # (MAX_TEST_DEPTH) and were NOT selected.
        "import_closure_depth": closure_depth,
        "import_closure_files": closure_files,
        "import_closure_nodeids": len(closure_selected - closure_discovered),
        "import_closure_discovered": len(closure_discovered),
        "import_closure_cap_hit": closure_cap_hit,
        "import_closure_max_depth_cap": MAX_TEST_DEPTH,
    }
    if sel.stats["universe"] and len(sel.selected) > MAX_FRACTION * sel.stats["universe"]:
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


def _clean_runs_at(conn: Any, sha: str | None, *, with_tests: bool) -> list[str]:
    """Trusted observed runs whose clean git snapshot measured exactly ``sha``.

    A run at another sha, or on a dirty tree, is not a truth run for a
    selection recorded at ``sha``: its failures are not attributable to that
    tree. ``with_tests`` excludes receipt/crashed runs that measured no tests.
    """
    if not sha:
        return []
    sql = (
        "SELECT r.run_id FROM runs r JOIN git_snapshots g ON g.run_id = r.run_id"
        " WHERE g.sha = ? AND g.dirty = false AND r.verdict IN ('green', 'red')"
    )
    if with_tests:
        sql += " AND EXISTS (SELECT 1 FROM test_results t WHERE t.run_id = r.run_id)"
    sql += " ORDER BY r.started_at DESC, r.run_id DESC"
    return [str(row[0]) for row in _rows(conn, sql, [sha])]


def compute_escapes(conn: Any, selection_run_id: str, *, persist: bool = True) -> dict[str, Any]:
    """Score a recorded selection against the truth run at its sha.

    A truth run is a trusted observed run whose clean git snapshot is the
    selection's ``head_sha`` -- another sha's run never counts. A failure pair
    (nodeid, signature) in the truth run escapes unless its nodeid was selected,
    the nodeid was already failing at the ``base_sha`` (pre-existing), the nodeid
    is flaky on prior history, or the signature was seen before the selection.
    ``judged`` is False when no truth run exists at the selection's sha: zero
    not-selected pairs then mean "not measured", never "zero escapes".
    ``selected_in_run`` / ``selected_passed`` are the over-selection: selected
    nodeids the truth run contained, and how many of those passed. ``rate`` is
    escaped pairs over all not-selected failure pairs (the denominator includes
    excused and pre-existing pairs). ``persist`` writes the score back onto the
    selection row only when judged; an unjudged row stays NULL.
    """
    rows = _rows(
        conn,
        "SELECT pr, selected_nodeids, created_at, base_sha, head_sha FROM selection_runs"
        " WHERE run_id = ? ORDER BY created_at DESC",
        [selection_run_id],
    )
    if not rows:
        raise ValueError(f"unknown selection run: {selection_run_id}")
    pr, selected_raw, created_raw, base_sha, head_sha = rows[0]
    selected = {str(n) for n in (selected_raw or [])}
    created = _as_naive(created_raw)

    truth_ids = _clean_runs_at(conn, head_sha, with_tests=True)
    outcomes: dict[str, set[str]] = {}
    pairs: set[tuple[str, str]] = set()
    if truth_ids:
        marks = ", ".join("?" for _ in truth_ids)
        for nodeid, signature, outcome in _rows(
            conn,
            "SELECT t.nodeid, t.signature, lower(coalesce(t.outcome, ''))"  # noqa: S608 - marks='?, ?'
            " FROM test_results t JOIN runs r ON r.run_id = t.run_id"
            f" WHERE r.run_id IN ({marks})",
            truth_ids,
        ):
            node = str(nodeid)
            outcomes.setdefault(node, set()).add(str(outcome))
            if outcome in _FAIL_OUTCOMES:
                pairs.add((node, str(signature or "")))

    prior: dict[str, dict[str, Any]] = {}
    if created is not None:
        hist_sql = (
            "SELECT t.nodeid, lower(coalesce(t.outcome, '')), t.signature"
            " FROM test_results t JOIN runs r ON r.run_id = t.run_id"
            " WHERE r.started_at <= ?"
        )
        hist_params: list[Any] = [created]
        if truth_ids:
            # A truth run recorded before the selection row (CI records the
            # selection after the observed runs) is the evidence being scored,
            # never "history" that excuses its own failures.
            marks = ", ".join("?" for _ in truth_ids)
            hist_sql += f" AND r.run_id NOT IN ({marks})"
            hist_params += truth_ids
        for nodeid, outcome, signature in _rows(conn, hist_sql, hist_params):
            hist = prior.setdefault(str(nodeid), {"fails": 0, "passes": 0, "signatures": set()})
            if outcome in _FAIL_OUTCOMES:
                hist["fails"] += 1
                if signature:
                    hist["signatures"].add(str(signature))
            elif outcome in _PASS_OUTCOMES:
                hist["passes"] += 1

    base_failures: set[str] = set()
    base_ids = _clean_runs_at(conn, base_sha, with_tests=False)
    if base_ids:
        marks = ", ".join("?" for _ in base_ids)
        for (nodeid,) in _rows(
            conn,
            "SELECT DISTINCT t.nodeid FROM test_results t JOIN runs r ON r.run_id = t.run_id"  # noqa: S608 - marks='?, ?'
            f" WHERE r.run_id IN ({marks})"
            " AND lower(coalesce(t.outcome, '')) IN ('failed', 'fail', 'error')",
            base_ids,
        ):
            base_failures.add(str(nodeid))

    passed_outcomes = set(_PASS_OUTCOMES)
    selected_in_run = sum(1 for n in selected if n in outcomes)
    selected_passed = sum(1 for n in selected if outcomes.get(n) and outcomes[n] <= passed_outcomes)

    escaped_pairs: set[tuple[str, str]] = set()
    excused = 0
    pre_existing = 0
    in_selected = 0
    not_selected = 0
    for nodeid, signature in pairs:
        if nodeid in selected:
            in_selected += 1
            continue
        not_selected += 1
        hist = prior.get(nodeid, {})
        if nodeid in base_failures:
            pre_existing += 1
        elif is_flaky(hist) or (signature and signature in hist.get("signatures", set())):
            excused += 1
        else:
            escaped_pairs.add((nodeid, signature))
    escaped_nodeids = sorted({n for n, _s in escaped_pairs})
    escaped_signatures = sorted({s for _n, s in escaped_pairs if s})
    judged = bool(truth_ids)
    result: dict[str, Any] = {
        "run_id": selection_run_id,
        "pr": str(pr),
        "judged": judged,
        "truth_runs": len(truth_ids),
        "escaped": len(escaped_pairs),
        "excused": excused,
        "pre_existing": pre_existing,
        "failures": not_selected,
        "failures_total": len(pairs),
        "failures_in_selected": in_selected,
        "selected_in_run": selected_in_run,
        "selected_passed": selected_passed,
        "rate": (len(escaped_pairs) / not_selected) if not_selected else 0.0,
        "escaped_nodeids": escaped_nodeids,
        "escaped_signatures": escaped_signatures,
    }
    if persist and judged:
        conn.execute(
            "UPDATE selection_runs SET escaped_nodeids = ?, escaped_signatures = ?"
            " WHERE run_id = ? AND pr = ?",
            [escaped_nodeids, escaped_signatures, selection_run_id, str(pr)],
        )
    return result
