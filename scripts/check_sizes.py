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
   A file over the ceiling *and* at its recorded budget is therefore **named debt, never a
   failure**: the known-red baseline is written down by `--write`, not absorbed
   (`docs/decisions.md` rule 4, debt is named never hidden). Only a file with no recorded budget
   inherits the ceiling as its budget, so a new file over it still fails.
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
import shutil
import subprocess
import sys
import tempfile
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


def tracked_files(root: Path | None = None) -> list[tuple[str, int, int]]:
    """(relative path, lines, ceiling) for every file in scope, under `root` (default ROOT)."""
    scan_root = ROOT if root is None else root
    found: list[tuple[str, int, int]] = []
    for root_name, suffix, ceiling in SCOPES:
        base = scan_root / root_name
        if not base.exists():
            continue
        for path in base.rglob(f"*{suffix}"):
            rel = str(path.relative_to(scan_root))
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


def lines_at_ref(ref: str) -> dict[str, int]:
    """Per-path line counts at `ref`, through one throwaway worktree.

    The gate's own words are "no growth". A recorded budget remembers the last
    accepted size, but a file that was already over it before this branch has
    debt nobody in this branch caused; without this floor every lane inherits
    that debt as its own failure and the gate stops being about the change.
    """
    worktree = Path(tempfile.mkdtemp(prefix="size-base-"))
    try:
        add = subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "worktree", "add", "--detach", str(worktree), ref],  # noqa: S607 - git is on PATH
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if add.returncode != 0:
            raise SystemExit(f"size: git worktree add {ref} failed: {add.stderr.strip()}")
        counts: dict[str, int] = {}
        for rel, _size, _ceiling in tracked_files(root=worktree):
            path = worktree / rel
            try:
                counts[rel] = len(path.read_text(encoding="utf-8").splitlines())
            except (OSError, UnicodeDecodeError):
                continue
        return counts
    finally:
        subprocess.run(  # noqa: S603 - fixed argv, no shell
            ["git", "worktree", "remove", "--force", str(worktree)],  # noqa: S607 - git is on PATH
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
        shutil.rmtree(worktree, ignore_errors=True)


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
    parser.add_argument(
        "--base",
        metavar="REF",
        help="treat a file's size at REF as an extra floor for its budget, so the gate fails "
        "on GROWTH since REF rather than on debt that already existed there",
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

    base_counts = lines_at_ref(args.base) if args.base else {}
    # Two different readings, named separately and counted per FILE: a recorded budget
    # is the ratchet (this file grew); a ceiling is the design cap, named as debt when a
    # budget is on file and fatal only for a file with none. A file can breach both, and
    # reporting it twice made the totals lie.
    sizes: dict[str, int] = {rel: size for rel, size, _ceiling in files}
    breaches: dict[str, list[str]] = {}
    over_ceiling_files: set[str] = set()
    over_budget_files: set[str] = set()
    standing: list[str] = []
    named_debt: list[str] = []
    for rel, size, ceiling in files:
        budget = budgets.get(rel, ceiling)
        floor = base_counts.get(rel)
        reasons: list[str] = []
        if size > budget:
            over_budget_files.add(rel)
            reasons.append(f"budget {budget}")
        if size > ceiling:
            over_ceiling_files.add(rel)
            if rel in budgets:
                # The recorded budget is the ratchet; the hard ceiling is a design prompt.
                # Above it *and* at the recorded budget is the known-red baseline written down
                # (`docs/decisions.md` rule 4, debt is named never hidden): reported by name,
                # never a failure by itself. A file with no recorded budget defaults to the
                # ceiling, so a new file over it still fails as growth.
                named_debt.append(f"{rel}: {size} lines, over ceiling {ceiling} (recorded debt)")
        if not reasons:
            continue
        already_over = floor is not None and floor >= size
        if already_over:
            # This size predates the base: debt, not this change's growth.
            standing.append(
                f"{rel}: {size} lines ({', '.join(reasons)}; already {floor} at {args.base})"
            )
            continue
        if floor is not None:
            reasons.append(f"was {floor} at {args.base}")
        breaches[rel] = reasons

    for rel, reasons in breaches.items():
        print(f"size: {rel}: {sizes[rel]} lines, {', '.join(reasons)}")
    problems = list(breaches)
    if not args.quiet:
        for debt in named_debt:
            print(f"size: {debt}")
        print()
    scope = (
        f"{len(files)} changed file(s) checked"
        if args.changed is not None
        else (f"{len(files)} files, {len(budgets)} budgets")
    )
    print(
        f"size: {scope}, {len(over_budget_files)} over budget, "
        f"{len(over_ceiling_files)} over ceiling"
    )
    if standing:
        print(
            f"size: {len(standing)} file(s) already this large at {args.base} and not grown "
            "since — standing debt, not this change's"
        )
    if named_debt:
        print(
            f"size: {len(named_debt)} file(s) over the hard ceiling at their recorded budget — "
            "named debt, not growth"
        )
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
