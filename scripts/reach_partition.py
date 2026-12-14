"""The reach partition: every python test file, once, in selected / excluded / unknown.

Split from `scripts/reach.py` so the procedure stays thin and each file has one responsibility
(``reach.py`` prints, ``reach_lake.py`` measures a past change, this module decides reach). It
borrows the selector's own primitives -- ``selector._is_code``/``_test_file_desk``, and
``selector_imports._import_hits``/``_imports_of``/``_module_of`` -- so the report answers from the
same evidence the selection used, never from a second implementation of it.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from tdt_test_visibility import selector  # noqa: E402 - sys.path set by the caller
from tdt_test_visibility.selector_imports import (  # noqa: E402 - same caller-set path
    _import_hits,
    _imports_of,
    _module_of,
)


class Unmeasurable(Exception):
    """Nothing was measured, so there is no report to believe."""


CHANNELS: tuple[tuple[str, str], ...] = (
    ("import", "does the file import a changed module (or one that imports it)?"),
    ("desk", "is the file's desk, or a same-desk neighbour's, one the change touches?"),
    ("coverage", "does the file execute a changed line, in a usable coverage run?"),
    ("history", "does the file have a non-flaky prior failure on a changed desk?"),
)


GLOBAL_INPUTS: tuple[dict[str, str], ...] = (
    {
        "input": "pyproject.toml",
        "scope": "*",
        "why": "pytest config, markers, timeouts and the dependency set every test imports",
        "would_select": "every python test nodeid the config collects (all 642 files)",
        "prove_safe": "change one pytest option (e.g. a marker) and confirm a test that only fails "
        "under it is still selected; and that a .toml-only diff never prints a short list",
    },
    {
        "input": "conftest.py",
        "scope": "*",
        "why": "root conftest: fixtures, plugins, collect hooks and sys.path inserts reach "
        "every test",
        "would_select": "every python test nodeid in the repository (all 642 files)",
        "prove_safe": "break one root fixture (raise) and confirm every test file that uses it "
        "lands in selected; a one-line import there must not leave 57 nodeids",
    },
    {
        "input": "backend/tests/conftest.py",
        "scope": "backend/tests/*",
        "why": "backend fixtures (db reset, seeded corpus, client) reach every backend test",
        "would_select": "every nodeid under backend/tests (561 files)",
        "prove_safe": "change a backend fixture's return value and confirm the excluded set under "
        "backend/tests is empty; then run the excluded ones at that commit",
    },
)


@dataclass
class Entry:
    """One test file's verdict, and the evidence behind it."""

    path: str
    status: str  # selected | excluded | unknown
    reasons: list[str] = field(default_factory=list)
    strength: str = ""  # excluded only: proved | heuristic
    detail: dict[str, Any] = field(default_factory=dict)

    def as_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"path": self.path, "status": self.status}
        if self.reasons:
            out["reasons"] = self.reasons
        if self.strength:
            out["strength"] = self.strength
        if self.status == "excluded":
            out["reason"] = self.reasons[0] if self.reasons else ""
        out["detail"] = self.detail
        return out


@dataclass
class Reach:
    entries: dict[str, Entry]
    basis: dict[str, Any]
    problems: list[str] = field(default_factory=list)

    def counts(self) -> dict[str, Any]:
        by_status: dict[str, int] = {"selected": 0, "excluded": 0, "unknown": 0}
        strength = {"proved": 0, "heuristic": 0}
        unknown_by_reason: dict[str, int] = {}
        for entry in self.entries.values():
            by_status[entry.status] += 1
            if entry.status == "excluded":
                strength[entry.strength] += 1
            elif entry.status == "unknown":
                key = entry.reasons[0] if entry.reasons else "unstated"
                unknown_by_reason[key] = unknown_by_reason.get(key, 0) + 1
        return {
            **by_status,
            "total": len(self.entries),
            **strength,
            "unknown_by_reason": unknown_by_reason,
        }

    def as_json(self) -> dict[str, Any]:
        return {
            "basis": self.basis,
            "counts": self.counts(),
            "files": [e.as_json() for e in sorted(self.entries.values(), key=lambda e: e.path)],
            "problems": self.problems,
        }


def _proc():
    """`harness.core.proc`, loaded by path.

    `import harness` is unreliable here: `harness/bin/harness.py` is a script with the package's
    name, and any caller that put `harness/bin` on `sys.path` first turns the package import into
    "'harness' is not a package" (13 Dec). Loading by path removes the ordering dependency until
    the package move lands. One runner for every script: the shrink-only ratchet in
    harness/tests/test_primitive_duplication.py catches a raw `subprocess.run`, and it caught this.
    """
    import importlib.util as ilu

    name = "harness_core_proc_reach"
    if name not in sys.modules:
        path = REPO / "harness" / "core" / "proc.py"
        spec = ilu.spec_from_file_location(name, path)
        if spec is None or spec.loader is None:  # a missing primitive is a bug, not a value
            raise ImportError(f"cannot load {path}")
        module = ilu.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


def _git(root: Path, *args: str) -> tuple[int, str]:
    try:
        done = _proc().run(("git", *args), cwd=root, timeout=20)
    except OSError:
        return 1, ""
    return done.code, done.stdout


def disk_test_files(root: Path) -> tuple[list[str], list[str], set[str]]:
    """(python test files, other test files, untracked) from git itself."""
    code, out = _git(root, "ls-files", "--cached", "--others", "--exclude-standard")
    if code != 0:
        raise Unmeasurable(f"unmeasurable: git ls-files failed under {root}")
    code, others = _git(root, "ls-files", "--others", "--exclude-standard")
    untracked = (
        {line.strip() for line in others.splitlines() if line.strip()} if code == 0 else set()
    )
    python: list[str] = []
    other: list[str] = []
    for line in out.splitlines():
        rel = line.strip()
        if not rel or not selector._is_test_file(rel):
            continue
        (python if rel.endswith(".py") else other).append(rel)
    return sorted(python), sorted(other), untracked


def _lake_files(conn: Any) -> set[str]:
    """Every test file any recorded run has ever executed: the evidence set, fail-soft."""
    try:
        rows = conn.execute(
            "SELECT DISTINCT file FROM test_results WHERE file IS NOT NULL"
        ).fetchall()
    except Exception:
        return set()
    return {str(row[0]) for row in rows}


def _import_census(root: Path, test_files: list[str]) -> tuple[dict[str, set[str]], dict[str, str]]:
    """Imports of every test file, module -> file, and a cache for the intermediate hop."""
    cache: dict[str, set[str]] = {rel: _imports_of(root, rel) for rel in test_files}
    modules: dict[str, str] = {}
    code, out = _git(root, "ls-files", "--cached", "--others", "--exclude-standard", "--", "*.py")
    if code == 0:
        for line in out.splitlines():
            module = _module_of(line.strip())
            if module:
                modules.setdefault(module, line.strip())
    return cache, modules


def _reach_reason(
    root: Path,
    rel: str,
    imports: dict[str, set[str]],
    modules: dict[str, str],
    changed_modules: list[str],
) -> str:
    """Why this file reaches the change, by static evidence; "" when it does not.

    Three ways, in decreasing strength: a changed module imported directly, one intermediate
    import away, or a **bare** module name that the selector's mapper cannot resolve. The third
    exists because `scripts/tests/test_static_delta.py` says `import static_delta` (a sys.path
    insert, not a dotted package), so `scripts/static_delta.py` -- module `scripts.static_delta` --
    looks unrelated and the file reads as safely excluded. A false `excluded` is the worst answer
    this tool can give, so an unresolved bare name lands the file in `unknown` instead, and the
    reason says it was a bare name, not the selector's own channel.

    `imports` is a cache, not only the test files: a common module is imported by hundreds of
    tests, and re-parsing it once per importer turned a 1.5 s report into 8 s.
    """
    if _import_hits(imports.get(rel, set()), changed_modules):
        return "reachable:import-depth=1"
    for module in imports.get(rel, set()):
        intermediate = modules.get(module)
        if not intermediate:
            continue
        if intermediate not in imports:
            imports[intermediate] = _imports_of(root, intermediate)
        if _import_hits(imports[intermediate], changed_modules):
            return "reachable:import-depth=2"
    bare = {
        module.rsplit(".", 1)[-1] for module in changed_modules if module.startswith("scripts.")
    }
    for name in sorted(imports.get(rel, set()) & bare):
        return f"reachable:bare-import={name}"
    return ""


def _scope_matches(scope: str, rel: str) -> bool:
    if scope == "*":
        return True
    return rel.startswith(scope.rstrip("*")) if scope.endswith("*") else rel == scope


def completeness(entries: dict[str, Entry], test_files: list[str]) -> list[str]:
    """The guard: selected + excluded + unknown must be every test file, once each.

    A reach report that silently drops a file is the same lie class as a vacuous green, so this
    returns the contradiction as a line the caller turns into exit 4 -- never a silent warning.
    """
    problems: list[str] = []
    missing = sorted(set(test_files) - set(entries))
    if missing:
        problems.append(
            f"partition incomplete: {len(missing)} file(s) unlisted, e.g. {missing[:3]}"
        )
    if len(entries) != len(test_files):
        problems.append("partition duplicated: a file appears twice")
    return problems


def partition(selection: Any, root: Path, lake_files: set[str]) -> Reach:
    """Split every python test file on disk into selected / excluded / unknown, once each."""
    test_files, outside, untracked = disk_test_files(root)
    changed_code = [
        f for f in selection.changed_files if selector._is_code(f) and not selector._is_test_file(f)
    ]
    changed_modules = sorted(m for m in (_module_of(f) for f in changed_code) if m)
    changed_desks = sorted({selector.desk_of(f) for f in changed_code})
    selected_files: dict[str, list[str]] = {}
    for nodeid in selection.nodeids():
        selected_files.setdefault(nodeid.split("::")[0], []).append(nodeid)
    imports, modules = _import_census(root, test_files)
    usable_coverage = bool(selection.stats.get("coverage_usable"))
    global_hits = [
        row["input"] for row in GLOBAL_INPUTS if row["input"] in set(selection.changed_files)
    ]

    entries: dict[str, Entry] = {}
    for rel in test_files:
        desk = selector._test_file_desk(rel)
        channel: dict[str, Any] = {
            "import": "no changed module imported",
            "desk": f"file desk '{desk}' vs changed desks {changed_desks}",
            "coverage": "usable"
            if usable_coverage
            else f"unavailable (selector mode={selection.mode})",
            "history": "no prior non-flaky failure on a changed desk",
            "recorded": rel in lake_files,
        }
        if rel in selected_files:
            entries[rel] = Entry(
                path=rel,
                status="selected",
                reasons=sorted({r for nid in selected_files[rel] for r in selection.selected[nid]}),
                detail={"nodeids": selected_files[rel], "channels": channel},
            )
            continue
        reasons: list[str] = []
        reach = (
            _reach_reason(root, rel, imports, modules, changed_modules) if changed_modules else ""
        )
        if reach:
            channel["import"] = {
                "reachable:import-depth=1": "imports a changed module (the selector should have "
                "selected this)",
                "reachable:import-depth=2": "reaches a changed module through one intermediate "
                "import",
            }.get(reach, "imports a bare module name the selector's mapper cannot resolve")
            reasons.append(reach)
        for row in GLOBAL_INPUTS:
            if row["input"] in global_hits and _scope_matches(row["scope"], rel):
                reasons.append(f"global-input:{row['input']}")
        if rel in untracked:
            reasons.insert(0, "untracked:no ref-based diff can see it")
        elif not reasons and rel not in lake_files:
            reasons.append("never-recorded")
        if reasons:
            if rel not in lake_files:
                channel["recorded"] = False
            # Insertion order is severity order: untracked, then static reach, then the global
            # rule, then "no run ever named it". The first reason is the headline in the summary.
            entries[rel] = Entry(
                path=rel, status="unknown", reasons=reasons, detail={"channels": channel}
            )
            continue
        reason = (
            "desk:no-changed-desk-neighbour"
            if desk not in changed_desks
            else "neighbour:declined-by-selector"
        )
        strength = "proved" if usable_coverage and not reach else "heuristic"
        entries[rel] = Entry(
            path=rel,
            status="excluded",
            reasons=[reason],
            strength=strength,
            detail={"channels": channel},
        )

    problems = completeness(entries, test_files)
    basis = {
        "base": selection.base,
        "head": selection.head,
        "mode": selection.mode,
        "stale_coverage": bool(selection.stats.get("stale_coverage")),
        "coverage_usable": usable_coverage,
        "changed_files": selection.changed_files,
        "changed_modules": changed_modules,
        "changed_desks": changed_desks,
        "global_inputs": global_hits,
        "universe_nodeids": selection.stats.get("universe"),
        "selected_nodeids": selection.stats.get("selected"),
        "recorded_files": len(lake_files),
        "outside_selector": {
            "count": len(outside),
            "kind": "non-python test files (vitest producer): not partitioned by this selector",
            "examples": outside[:3],
        },
    }
    return Reach(entries=entries, basis=basis, problems=problems)
