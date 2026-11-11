"""Keep the ceilings mechanical instead of aspirational.

22 files were over the hand-written ceiling (about 22,800 lines in them) and the rule in `AGENTS.md`
was enforced by review, which is how it got there. This script makes it a gate with a ratchet:

1. **No growth.** Every file has a budget in `scripts/size_budgets.json`. A file may not exceed
   it. A file first seen here gets the ceiling as its budget.
2. **The ceiling is a design prompt, not a tax.** There is deliberately **no "must shrink when
   touched"** rule any more. It made people compress code to satisfy a number: tucking statements
   onto one line, shortening names, thinning docstrings. A file that gets easier to read by
   growing a little is fine; a file made terser to pass a check is a style regression wearing a
   tidy diff. Split by responsibility when the split is right, not because a counter moved.
3. **Exemptions by name**, written down rather than implied: generated code and
dev-only experiments.

    python scripts/check_sizes.py             # the gate
    python scripts/check_sizes.py --write     # record current sizes as budgets (after a split)
    python scripts/check_sizes.py --quiet     # summary line only
"""

from __future__ import annotations

import json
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

    problems: list[str] = []
    for rel, size, ceiling in files:
        budget = budgets.get(rel, ceiling)
        if size > budget:
            problems.append(f"{rel}: {size} lines, budget {budget}")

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
