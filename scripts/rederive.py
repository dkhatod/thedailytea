"""One command for every generated derived artifact, in the canonical order that keeps them true.

Order: size pins (a raise refuses before anything writes), concepts, scripts inventory, EXPECTED,
reachable pins, docs/schema.md DDL (DB-backed; fail-closed when no database/migration is
measurable), report page, wall stamps. Worktree-derived artifacts run on any tree; report and
stamps name a commit and run only on a clean tree (a dirty tree skips them). A pin the tree cannot
derive is named
and fails (1), never invented; a writer failure is 2. Codegen is owned by the manifest
`make docs-openapi` row, materialized by wave_materialize. Exit: 0 green · 1 drift or hand
decision · 2 refused.

    uv run python scripts/rederive.py --check|--commit|--manifest|--ownership|--source-check
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from rederive_docs import PATHS as DOC_PINS  # noqa: E402, F401  # pyrefly: ignore[missing-import]
from rederive_docs import run as _docs  # noqa: E402  # pyrefly: ignore[missing-import]

CLI_IMPORTS = "scripts/tests/test_script_cli_imports.py"
PINS = "scripts/reachable_pins.json"
EXPECTED = re.compile(r"^EXPECTED = \d+$", re.M)

#: Worst-wins: a writer failure (2) is louder than a hand decision (1), and both fail the run.
REFUSED, UNDERIVED = 2, 1


def _say(step: str, message: str) -> None:
    print(f"rederive: {step} — {message}")


def _script_count(root: Path) -> int:
    """Re-write `EXPECTED` from the same `scripts/*.py` population the guard counts."""
    scripts = sorted(p for p in (root / "scripts").glob("*.py") if p.name != "__init__.py")
    path = root / CLI_IMPORTS
    text = path.read_text(encoding="utf-8")
    match = EXPECTED.search(text)
    if match is None:
        _say("scripts", f"writer failed: no `EXPECTED = <n>` line in {CLI_IMPORTS}")
        return REFUSED
    old = int(match.group(0).split("=")[1])
    if old == len(scripts):
        _say("scripts", f"EXPECTED {old} unchanged ({len(scripts)} scripts/*.py)")
        return 0
    path.write_text(EXPECTED.sub(f"EXPECTED = {len(scripts)}", text, count=1), encoding="utf-8")
    _say("scripts", f"EXPECTED {old} -> {len(scripts)} in {CLI_IMPORTS}")
    return 0


def _reachable(root: Path) -> int:
    """Re-write the pinned counts; a row still red is a hand decision, named and never invented."""
    import reachable  # pyrefly: ignore[missing-import] - a sibling script

    verdicts, live = reachable.judged(root)
    table = reachable.counts(verdicts)
    path = root / PINS
    pins: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    old = dict(pins.get("pinned", {}))
    states = (reachable.LIVE, reachable.MANUAL, reachable.ONE_SHOT, reachable.ORPHAN)
    new = {state: table[state] for state in states}
    if old != new:
        pins["pinned"] = new
        path.write_text(json.dumps(pins, indent=2) + "\n", encoding="utf-8")
        moved = ", ".join(
            f"{key} {old.get(key)} -> {value}"
            for key, value in new.items()
            if old.get(key) != value
        )
        _say("reachable", f"pinned {moved} in {PINS}")
    else:
        _say("reachable", f"pinned counts unchanged ({new})")
    problems = reachable.check_lines(verdicts, pins, live)
    for line in problems:
        _say("reachable", f"cannot derive: {line}")
    if problems:
        _say("reachable", "a manual/one-shot/orphan/declared row needs a hand `why` and `expires`")
        return UNDERIVED
    return 0


def _clean(root: Path) -> bool:
    import tip_audit  # pyrefly: ignore[missing-import] - the owner of clean/dirty for a certificate

    return tip_audit.tree_condition(root) == "clean"


def _report(root: Path, clean: bool) -> int:
    """Re-write the report page when `--check` names drift, only on a clean tree.

    `--check` first, not `report.py` blind: a render on a clean tree always rewrites its
    provenance sentence with the current sha, so a blind write would dirty the tree on every run
    and provenance is not a fact `--check` compares. Only a page whose values moved is written
    (`--check` exit 1); exit 0 leaves the committed bytes alone, exit 2 is NOT MEASURED.
    """
    if not clean:
        _say("report", "skipped on a dirty tree (the page names a commit) — commit, then run again")
        return 0
    checked = proc.run([sys.executable, "scripts/report.py", "--check"], cwd=root, timeout=180)
    if checked.code == 0:
        _say("report", "report page unchanged (--check green)")
        return 0
    if checked.code != 1:
        _say(
            "report", f"refused (--check exit {checked.code}): {str(checked.stderr).strip()[-400:]}"
        )
        return REFUSED
    ran = proc.run([sys.executable, "scripts/report.py"], cwd=root, timeout=180)
    if ran.code != 0:
        _say("report", f"writer failed (exit {ran.code}): {str(ran.stderr).strip()[-400:]}")
        return REFUSED
    again = proc.run([sys.executable, "scripts/report.py", "--check"], cwd=root, timeout=180)
    if again.code != 0:
        _say("report", f"still drifted after writing (--check exit {again.code})")
        return REFUSED
    _say("report", "report page updated report.md, report.html (--check drifted, now green)")
    return 0


def _openapi_codegen(root: Path) -> int:
    """Regenerate the openapi/client pair with the manifest writer, fail-closed."""
    import derive_manifest  # pyrefly: ignore[missing-import] - the manifest owns the step

    return derive_manifest._openapi_codegen(root, write=True)


def _schema_doc(root: Path) -> int:
    """Regenerate docs/schema.md section 3 from a disposable DB migrated at this tree's head."""
    import derive_manifest  # pyrefly: ignore[missing-import] - the manifest owns the step

    return derive_manifest._schema_doc(root, write=True)


def _stamps(root: Path, clean: bool) -> int:
    """Refresh the stale wall stamps, only on a clean tree: a stamp's inputs are a HEAD tree."""
    if not clean:
        _say("stamps", "skipped on a dirty tree (a stamp names a commit) — commit, then run again")
        return 0
    import tip_stamps  # pyrefly: ignore[missing-import] - the verb that runs and signs a stale wall

    return 0 if tip_stamps.refresh(root) == 0 else REFUSED


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    """Run the writers in their order; return the worst exit: 0 ok · 1 hand decision · 2 refused."""
    args = [arg for arg in (sys.argv[1:] if argv is None else argv) if arg]
    skip_static = bool(args) and args[0] == "--skip-static-owned"
    if skip_static:
        if len(args) > 1:
            print(f"rederive: unexpected argument(s) {args[1:]}; nothing changed", file=sys.stderr)
            return REFUSED
        args = []
    if args and args[0] == "--source-check":
        if len(args) > 1:
            print(f"rederive: unexpected argument(s) {args[1:]}; nothing changed", file=sys.stderr)
            return REFUSED
        import derive_gate  # pyrefly: ignore[missing-import]

        return derive_gate.source_dispatch(root)
    if args and args[0] in ("--check", "--commit", "--manifest", "--ownership"):
        import derive_manifest  # pyrefly: ignore[missing-import]

        if len(args) > 1:
            print(f"rederive: unexpected argument(s) {args[1:]}; nothing changed", file=sys.stderr)
            return REFUSED
        return derive_manifest.dispatch(args[0], root)
    unknown = args
    if unknown:
        print(f"rederive: unexpected argument(s) {unknown}; nothing changed", file=sys.stderr)
        return REFUSED
    # The commit-pinned steps ask whether the tree is clean now, after the worktree-derived pins:
    # a pin this run just wrote makes the tree dirty, and a page or a stamp that names a commit
    # cannot be measured there. Skipping with that reason is the honest exit, not a refusal.
    tree_writers = [
        _docs(root, _say),
        _script_count(root),
        _reachable(root),
    ]
    if not skip_static:
        tree_writers.append(_openapi_codegen(root))
    tree_writers.append(_schema_doc(root))
    pins = max(tree_writers)
    commit_writers = []
    if not skip_static:
        commit_writers.append(_report(root, _clean(root)))
    commit_writers.append(_stamps(root, _clean(root)))
    worst = max([pins, *commit_writers])
    if worst == 0:
        _say("done", "every pin matches this tree")
    elif worst == UNDERIVED:
        _say("done", "a pin above needs a hand decision — nothing was invented")
    else:
        _say("done", "a writer refused — see the lines above")
    return worst


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main())
