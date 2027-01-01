"""The frontend half of the impact selection: colocated e2e, vitest's own relation, and its floor.

`scripts/impact.py` reads the python import closure only, so a Svelte/TS change selected nothing:
`verify-changed` printed "no python changed" and ran no frontend test. This module answers the
same question for `frontend/**` in the same `Selection` shape, so `verify-changed --plan` prints
the frontend selection beside the python one and the gate runs one command family or the other.

The ladder, and every rung names itself in `rule`:

1. **colocated e2e** -- a change under `frontend/src/routes/<route>/` selects the `*.e2e.ts`
   files directly in that route directory (the route is the first directory under `routes/`;
   route root files map to `frontend/src/routes/*.e2e.ts`);
2. **vitest related** -- `npx vitest list --changed <base> --filesOnly` from `frontend/` is
   vitest 5.1.2's own relation (measured 0.8 s, 4 affected test files for `src/lib/paper/types.ts`),
   parsed for `*.test.ts`/`*.spec.ts` rows; a changed test file also runs itself;
3. **declared** -- a changed frontend source matched by a `[tool.tdt.obligations]` row with
   frontend witnesses selects those witnesses instead of the floor;
4. **fallback** -- a source file no rule attributes (`src/lib/**` with no vitest test that reaches
   it, `frontend/tests/**` support helpers) or a frontend config change hands back the whole
   frontend floor: `make tests-fe` — the whole vitest suite, then the 11 `@smoke` playwright
   tests, measured ~7 s + ~16 s (~23 s); never an empty pass.

Only `.ts/.js/.mjs/.svelte` sources under `frontend/src` and `frontend/tests`, plus the frontend
config files, are frontend changes; CSS, static assets and docs select nothing and the static
stage is the whole answer, as with a python doc-only branch.

Limit, stated: `vitest list --changed` is asked once for the whole change set, not per file, so
two unrelated source edits are attributed together -- one reaching tests places the other. The
colocated e2e rung is per route directory, so a nested route change selects its top route's e2e
files. Both are floors, never ceilings.
"""

from __future__ import annotations

import re
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for entry in (str(ROOT / "harness" / "bin"), str(ROOT)):
    if entry in sys.path:
        sys.path.remove(entry)
    sys.path.insert(0, entry)

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import] - after the root
from tools.test_visibility import obligations  # noqa: E402
from tools.test_visibility.selection import Selection  # noqa: E402

from scripts import base_refusal  # noqa: E402  # pyrefly: ignore[missing-import]
from scripts.impact import MAX_LIST, _git  # noqa: E402

#: Suffixes that are frontend code the selection can reason about.
_SOURCE_SUFFIXES = (".ts", ".js", ".mjs", ".svelte")
#: Vitest's own `include` patterns (vite.config.ts: `src/**/*.{test,spec}.{js,ts}`) plus Playwright.
_VITEST_SUFFIXES = (".test.ts", ".spec.ts", ".test.js", ".spec.js")
_E2E_SUFFIX = ".e2e.ts"
_CONFIG_NAMES = {"package.json", "vite.config.ts", "svelte.config.js", "tsconfig.json"}
_PROJECT_PREFIX = re.compile(r"^\[[^\]]+\]\s+")


def _is_config(path: str) -> bool:
    """A frontend config: how every frontend test runs changes, so it hands the floor back."""
    parent, name = Path(path).parent.as_posix(), Path(path).name
    if parent != "frontend":
        return False
    return (
        name in _CONFIG_NAMES
        or name.startswith("tsconfig.")
        or (name.startswith(("playwright", "vite")) and name.endswith(".config.ts"))
    )


def _is_source(path: str) -> bool:
    """A frontend code file the selection can attribute (not CSS, static assets or docs)."""
    return path.startswith(("frontend/src/", "frontend/tests/")) and path.endswith(_SOURCE_SUFFIXES)


def _is_test(path: str) -> bool:
    return path.endswith(_VITEST_SUFFIXES) or path.endswith(_E2E_SUFFIX)


def _is_input(path: str) -> bool:
    return _is_source(path) or _is_config(path)


def _route_dir(path: str) -> str:
    """The route directory a changed route file belongs to: the first segment under `routes/`."""
    rest = path.removeprefix("frontend/src/routes/")
    first = rest.split("/", 1)[0]
    return "frontend/src/routes" if "/" not in rest else f"frontend/src/routes/{first}"


def _e2e_in(root: Path, directory: str) -> tuple[str, ...]:
    target = root / directory
    if not target.is_dir():
        return ()
    return tuple(
        sorted(
            p.relative_to(root).as_posix() for p in target.glob(f"*{_E2E_SUFFIX}") if p.is_file()
        )
    )


def _universe(root: Path) -> int:
    found: set[str] = set()
    for base in ("frontend/src", "frontend/tests"):
        directory = root / base
        if not directory.is_dir():
            continue
        for pattern in ("*.test.ts", "*.spec.ts", "*.test.js", "*.spec.js", "*.e2e.ts"):
            found.update(p.relative_to(root).as_posix() for p in directory.rglob(pattern))
    return len(found)


def _changed(root: Path, base: str) -> list[str]:
    """Frontend inputs this tree changes against `base`, tracked or untracked, sorted."""
    ref = base_refusal.diff_ref(root, base)
    tracked = _git(root, "diff", "--name-only", "--diff-filter=ACMR", ref, "--", "frontend")
    untracked = _git(root, "ls-files", "--others", "--exclude-standard", "--", "frontend")
    roots = {line.strip() for line in (tracked + untracked).splitlines() if line.strip()}
    return sorted(path for path in roots if _is_input(path))


def _deletions(root: Path, base: str) -> list[str]:
    ref = base_refusal.diff_ref(root, base)
    status = _git(root, "diff", "--name-status", "--diff-filter=D", ref, "--", "frontend")
    paths = [line.split("\t", 1)[1] for line in status.splitlines() if "\t" in line]
    return sorted(path for path in paths if _is_input(path))


def _vitest_affected(root: Path, base: str) -> tuple[tuple[str, ...], str]:
    """`vitest list --changed <base> --filesOnly` as repo-relative test files, or why it failed.

    The command is vitest 5.1.2's own relation (a git diff + module graph inside the frontend
    project), so it is the frontend's answer rather than a second parser here. A missing binary
    or a failed command is a reason to hand the floor back, never an empty selection.
    """
    binary = root / "frontend" / "node_modules" / ".bin" / "vitest"
    if not binary.exists():
        return (), "vitest is not installed in frontend/node_modules"
    done = proc.run((str(binary), "list", "--changed", base, "--filesOnly"), cwd=root / "frontend")
    if done.code != 0:
        detail = (done.stderr or done.stdout).strip().splitlines()
        tail = detail[-1] if detail else "no output"
        return (), f"vitest list --changed exited {done.code}: {tail[:120]}"
    tests: set[str] = set()
    for line in done.stdout.splitlines():
        row = _PROJECT_PREFIX.sub("", line.strip())
        if row and row.endswith(_VITEST_SUFFIXES):
            tests.add(f"frontend/{row}")
    return tuple(sorted(tests)), ""


def select(root: Path, base: str, *, vitest=_vitest_affected) -> Selection:
    """The frontend tests that reach this tree's change against `base`, or why none are trusted."""
    ref = base_refusal.diff_ref(root, base)
    touched = _changed(root, ref)
    removed = _deletions(root, ref)
    selection = Selection(
        base=base,
        changed=tuple(touched),
        tests=(),
        universe=_universe(root),
        importers=0,
        removed=tuple(removed),
        runner="frontend",
    )
    manifest = obligations.load(root)
    evaluation = obligations.evaluate_changed(manifest, root, ref)
    if not touched and not removed:
        return obligations.apply(selection, evaluation, "frontend")
    if removed:
        return obligations.apply(
            replace(
                selection,
                fallback=(
                    f"frontend deletion: {', '.join(removed[:MAX_LIST])} is gone and the relation"
                    " cannot say what still runs it"
                ),
            ),
            evaluation,
            "frontend",
            merge=False,
        )
    config = [path for path in touched if _is_config(path)]
    if config:
        return obligations.apply(
            replace(
                selection,
                fallback=(
                    f"frontend config: {', '.join(config[:MAX_LIST])} changes how every frontend"
                    " test runs"
                ),
            ),
            evaluation,
            "frontend",
            merge=False,
        )
    seeds = tuple(sorted(path for path in touched if _is_test(path)))
    source = [path for path in touched if not _is_test(path)]
    route_dirs = sorted(
        {_route_dir(path) for path in source if path.startswith("frontend/src/routes/")}
    )
    colocated = tuple(
        sorted({path for directory in route_dirs for path in _e2e_in(root, directory)})
    )
    vitest_tests: tuple[str, ...] = ()
    if source:
        vitest_tests, error = vitest(root, ref)
        if error:
            return obligations.apply(
                replace(
                    selection,
                    fallback=(
                        f"vitest relation unavailable ({error}), so nothing can say which frontend"
                        " tests reach the change"
                    ),
                ),
                evaluation,
                "frontend",
                merge=False,
            )
    # The blind set is checked before anything is returned, exactly as the python ladder does: one
    # attributed file and one file nothing reaches is not attributable, and returning the half that
    # worked would run fewer tests than the risk.
    declared_tests = evaluation.tests_for("frontend")
    declared_paths = {
        path
        for match in evaluation.selected
        if any(obligations.runner_of(test) == "frontend" for test in match.entry.tests)
        for path in match.matched
    }
    covered_dirs = {directory for directory in route_dirs if _e2e_in(root, directory)}
    unplaced = [
        path
        for path in source
        if not vitest_tests
        and path not in declared_paths
        and not (path.startswith("frontend/src/routes/") and _route_dir(path) in covered_dirs)
    ]
    if unplaced:
        return obligations.apply(
            replace(
                selection,
                fallback=(
                    f"no frontend test reaches {', '.join(unplaced[:MAX_LIST])} through vitest or a"
                    " colocated route e2e"
                ),
            ),
            evaluation,
            "frontend",
            merge=False,
        )
    tests = tuple(sorted(set(seeds) | set(colocated) | set(vitest_tests) | set(declared_tests)))
    clauses: list[str] = []
    if colocated:
        clauses.append(f"colocated e2e ({len(colocated)} in {len(route_dirs)} route dir(s))")
    if vitest_tests:
        clauses.append(f"vitest related ({len(vitest_tests)} file(s) from vitest list --changed)")
    if seeds:
        clauses.append(f"changed test file(s) run themselves ({len(seeds)})")
    if not tests:
        return obligations.apply(
            replace(
                selection,
                fallback=(
                    f"no frontend test reaches {', '.join(source[:MAX_LIST])} — an empty frontend"
                    " selection is not a pass"
                ),
            ),
            evaluation,
            "frontend",
            merge=False,
        )
    return obligations.apply(
        replace(selection, tests=tests, rule=" + ".join(clauses)),
        evaluation,
        "frontend",
    )
