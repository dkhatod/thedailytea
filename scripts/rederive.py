"""One command for every generated pin a tree change hands back, in the order that keeps them true.

A new script this week cost five hand bumps: `EXPECTED` in
`scripts/tests/test_script_cli_imports.py`, the reachable pin `scripts/reachable_pins.json`,
the projection census `evidence/projection/census.json`, the report page
`harness/report/report.{md,html}`, and the wall stamps `scripts/tip_stamps.json`; the generated
docs (ADR index, concepts ledger, projection quotes) are `rederive_docs.py`'s. Each has one
writer; this is the order they run in, and what each pin can and cannot derive:

    pin                                 derived by                       cannot derive
    ----------------------------------  -------------------------------  -----------------------
    evidence/projection/census.json     evidence/projection/census.py    `CLASSES` in
                                                                         census_classes.py
    EXPECTED (script population)        this file: scripts/*.py count    -- (a plain count)
    scripts/reachable_pins.json counts  this file: reachable.judged()    `why`/`expires` of a
                                                                         manual/one-shot/orphan/
                                                                         declared row
    harness/report/report.{md,html}     scripts/report.py (clean tree)   live values in a dirty
                                                                         tree (the page names a
                                                                         commit)
    scripts/tip_stamps.json             tip_stamps.py --refresh (clean   the `state` of a stale
                                        tree)                            wall: only its own
                                                                         command's run signs it

**Order.** `rederive_docs` rewrites the ADR index and the concepts ledger first: the census counts
those two docs as consumers. `census.py` next: it walks the tracked tree (module set, Makefile
targets, wall inputs), so a moved scope is read before anything derived from that population. Then
`EXPECTED` and the reachable counts, both plain reads of the same tree, then the projection quotes
from the fresh census. Then the report page: live facts (`check_sizes`, `explain --map`) move with
the scope table or Makefile; provenance names the commit and cleanliness it measured. Last stamps:
`refresh` compares each wall's `git ls-tree HEAD` input digest, true at a commit, never mid-edit.

**A dirty tree** gets the worktree-derived pins (census, EXPECTED, reachable, docs) and skips the
commit-pinned report and stamps, saying why: they name a commit, not this tree. Commit, run again.

**It refuses rather than blank.** A writer that exits non-zero fails the run (2); a pin the tree
cannot derive -- an unclassified census orphan, a reachable row with no hand reason/expiry -- is
named and fails the run (1), never auto-filled. Exit: 0 green · 1 a hand decision · 2 writer failed.

    uv run python scripts/rederive.py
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

CENSUS = "evidence/projection/census.py"
CENSUS_JSON = "evidence/projection/census.json"
CLI_IMPORTS = "scripts/tests/test_script_cli_imports.py"
PINS = "scripts/reachable_pins.json"
EXPECTED = re.compile(r"^EXPECTED = \d+$", re.M)

#: Worst-wins: a writer failure (2) is louder than a hand decision (1), and both fail the run.
REFUSED, UNDERIVED = 2, 1


def _say(step: str, message: str) -> None:
    print(f"rederive: {step} — {message}")


def _census(root: Path) -> int:
    """Re-derive `evidence/projection/census.json`; refuse when a new page-orphan has no class."""
    before = (root / CENSUS_JSON).read_bytes() if (root / CENSUS_JSON).exists() else b""
    ran = proc.run([sys.executable, CENSUS], cwd=root, timeout=300)
    if ran.code != 0:
        _say("census", f"writer failed (exit {ran.code}): {str(ran.stderr).strip()[-400:]}")
        return REFUSED
    document: dict[str, Any] = json.loads((root / CENSUS_JSON).read_text(encoding="utf-8"))
    counts = document.get("counts", {})
    unclassified = [
        row["module"] for row in document.get("orphans", []) if row.get("cls") == "UNCLASSIFIED"
    ]
    changed = "updated" if (root / CENSUS_JSON).read_bytes() != before else "unchanged"
    _say("census", f"{CENSUS_JSON} {changed} ({counts.get('universe')} in universe)")
    if unclassified:
        for module in unclassified:
            _say("census", f"cannot derive: {module} is a page-orphan with no CLASSES entry")
        _say("census", "add a class and a reason in evidence/projection/census_classes.py::CLASSES")
        return UNDERIVED
    return 0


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


def _stamps(root: Path, clean: bool) -> int:
    """Refresh the stale wall stamps, only on a clean tree: a stamp's inputs are a HEAD tree."""
    if not clean:
        _say("stamps", "skipped on a dirty tree (a stamp names a commit) — commit, then run again")
        return 0
    import tip_stamps  # pyrefly: ignore[missing-import] - the verb that runs and signs a stale wall

    return 0 if tip_stamps.refresh(root) == 0 else REFUSED


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    """Run the writers in their order; return the worst exit: 0 ok · 1 hand decision · 2 refused."""
    unknown = [arg for arg in (sys.argv[1:] if argv is None else argv) if arg]
    if unknown:
        print(f"rederive: unexpected argument(s) {unknown}; nothing changed", file=sys.stderr)
        return REFUSED
    # The commit-pinned steps ask whether the tree is clean now, after the worktree-derived pins:
    # a pin this run just wrote makes the tree dirty, and a page or a stamp that names a commit
    # cannot be measured there. Skipping with that reason is the honest exit, not a refusal.
    pins = max([_docs(root, _say, lambda: _census(root)), _script_count(root), _reachable(root)])
    worst = max([pins, _report(root, _clean(root)), _stamps(root, _clean(root))])
    if worst == 0:
        _say("done", "every pin matches this tree")
    elif worst == UNDERIVED:
        _say("done", "a pin above needs a hand decision — nothing was invented")
    else:
        _say("done", "a writer refused — see the lines above")
    return worst


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main())
