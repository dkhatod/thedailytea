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

    python scripts/check_sizes.py                  # the gate: the whole tree
    python scripts/check_sizes.py --changed        # only files changed vs HEAD, untracked included
    python scripts/check_sizes.py --changed origin/main   # ... and branch commits since a base
    python scripts/check_sizes.py --write          # record current sizes as budgets (after a split)
    python scripts/check_sizes.py --quiet          # summary line only

`--changed` is the lane's form: the whole-tree gate is red for files no lane owns, so a lane needs
the same per-file lines narrowed to the files it touched, and an exit code that answers "is *my*
work over budget?" rather than "is the tree?" (to answer the second, run without the flag).
"""

from __future__ import annotations

import argparse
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


def changed_files(base: str) -> list[str]:
    """Repo-relative paths changed against `base`, plus untracked files.

    Two commands because one is not enough: `git diff <base>` reaches committed work but not a file
    created five minutes ago, which is exactly the file a lane is asked about. Deletions are left
    out (`--diff-filter=ACMR`) because a file that is gone has no size.
    """

    def git(*args: str) -> list[str]:
        result = subprocess.run(  # noqa: S603 - fixed git argv, no shell
            ("git", *args),  # noqa: S607 - git is on PATH
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            # A typo in the base ref must read as an error, never as "nothing changed, all good".
            raise SystemExit(f"size: git {' '.join(args)} failed: {result.stderr.strip()}")
        return result.stdout.splitlines()

    paths = git("diff", "--name-only", "--diff-filter=ACMR", base)
    paths += git("ls-files", "--others", "--exclude-standard")
    return sorted({path for path in paths if path})


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="scripts/check_sizes.py",
        description="Fail when a file grows past its recorded size budget.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="record current sizes as budgets")
    mode.add_argument(
        "--changed",
        nargs="?",
        const="HEAD",
        metavar="BASE",
        help="check only files changed vs BASE (default HEAD), untracked files included",
    )
    parser.add_argument("--quiet", action="store_true", help="summary line only")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    files = tracked_files()
    budgets = json.loads(BUDGETS.read_text()) if BUDGETS.exists() else {}
    if args.write:
        budgets = {rel: size for rel, size, _ceiling in files}
        BUDGETS.write_text(json.dumps(budgets, indent=2, sort_keys=True) + "\n")
        print(f"size budgets recorded for {len(budgets)} files")
        return 0
    if args.changed is not None:
        touched = set(changed_files(args.changed))
        files = [row for row in files if row[0] in touched]

    problems: list[str] = []
    for rel, size, ceiling in files:
        budget = budgets.get(rel, ceiling)
        if size > budget:
            problems.append(f"{rel}: {size} lines, budget {budget}")

    for problem in problems:
        print(f"size: {problem}")
    # Two different failures, named separately: a recorded budget is the
    # ratchet (a file that grew past its own history), a ceiling is the hard
    # cap (700 lines / 1900 for a surface). "0 over ceiling, 4 problem(s)" used
    # to read as green when it was four budget breaches.
    over_ceiling = [row for row in files if row[1] > row[2]]
    if not args.quiet:
        print()
    if args.changed is not None:
        print(
            f"size: {len(files)} changed file(s) checked, {len(problems)} over budget, "
            f"{len(over_ceiling)} over ceiling"
        )
    else:
        print(
            f"size: {len(files)} files, {len(problems)} over budget, "
            f"{len(over_ceiling)} over ceiling, {len(budgets)} budgets"
        )
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
