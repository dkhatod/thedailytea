"""Keep the ceilings mechanical instead of aspirational.

22 files were over the hand-written ceiling (about 22,800 lines in them) and the rule in `AGENTS.md`
was enforced by review, which is how it got there. This script makes it a gate with a ratchet:

1. **No growth.** Every file has a budget in `scripts/size_budgets.json`. A file may not exceed
   it. A file first seen here gets the ceiling as its budget.
2. **Shrink on touch.** A file already over the ceiling must be *smaller* than it is at `HEAD`
   when you modify it. You may not add a line to an oversized file, even under its budget.
3. **Exemptions by name**, written down rather than implied: generated code and
dev-only experiments.

    python scripts/check_sizes.py             # the gate
    python scripts/check_sizes.py --write     # record current sizes as budgets (after a split)
    python scripts/check_sizes.py --quiet     # summary line only
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUDGETS = ROOT / "scripts" / "size_budgets.json"

#: Product code only. Each entry is (root, suffix, ceiling).
SCOPES = (
    ("backend/app", ".py", 700),
    ("backend/tests", ".py", 700),
    ("frontend/src", ".svelte", 1900),
    ("harness/bin", ".py", 700),
)

#: Written down because a rule with invisible exceptions is not a rule.
EXEMPT = (
    "frontend/src/lib/api/generated/",  # generated; regenerating is the fix, not splitting
    "scripts/composition_workbench/",  # dev-only experiment, not part of the product
)


def lines(path: Path) -> int:
    try:
        with path.open(encoding="utf-8", errors="ignore") as handle:
            return sum(1 for _ in handle)
    except OSError:
        return 0


def exempt(rel: str) -> bool:
    return any(rel.startswith(prefix) for prefix in EXEMPT)


def tracked_files() -> list[tuple[str, int, int]]:
    """(relative path, lines, ceiling) for every file in scope."""
    found: list[tuple[str, int, int]] = []
    for root, suffix, ceiling in SCOPES:
        base = ROOT / root
        if not base.exists():
            continue
        for path in base.rglob(f"*{suffix}"):
            rel = str(path.relative_to(ROOT))
            if exempt(rel) or not path.is_file():
                continue
            found.append((rel, lines(path), ceiling))
    return sorted(found)


def run_git(args: list[str]) -> str:
    """One place that shells out, so the security linter has one thing to look at."""
    return subprocess.run(  # noqa: S603 - fixed argv, no shell
        ["git", *args],  # noqa: S607 - a git on PATH is the assumption the repo makes
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    ).stdout


def head_lines(rel: str) -> int | None:
    """Line count of the file at HEAD, or None when it is untracked."""
    out = run_git(["show", f"HEAD:{rel}"])
    return len(out.splitlines()) if out else None


def changed_files() -> set[str]:
    return {
        line[3:].strip() for line in run_git(["status", "--porcelain"]).splitlines() if line.strip()
    }


def main(argv: list[str]) -> int:
    write = "--write" in argv
    quiet = "--quiet" in argv
    files = tracked_files()
    budgets = json.loads(BUDGETS.read_text()) if BUDGETS.exists() else {}
    if write:
        budgets = {rel: size for rel, size, _ceiling in files}
        BUDGETS.write_text(json.dumps(budgets, indent=2, sort_keys=True) + "\n")
        print(f"size budgets recorded for {len(budgets)} files")
        return 0

    changed = changed_files()
    problems: list[str] = []
    for rel, size, ceiling in files:
        budget = budgets.get(rel, ceiling)
        if size > budget:
            problems.append(f"{rel}: {size} lines, budget {budget}")
        if size > ceiling and rel in changed:
            before = head_lines(rel)
            if before is not None and size >= before:
                problems.append(
                    f"{rel}: {size} lines, HEAD was {before} — over the {ceiling} ceiling "
                    "and not smaller than before"
                )

    for problem in problems:
        print(f"size: {problem}")
    over = [row for row in files if row[1] > row[2]]
    if not quiet:
        print()
    print(
        f"size: {len(files)} files, {len(over)} over ceiling, "
        f"{len(budgets)} budgets, {len(problems)} problem(s)"
    )
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
