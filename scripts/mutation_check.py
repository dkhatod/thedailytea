"""Apply one mutant at a time and ask the suite whether it notices.

**Why a manifest of real defects.** A survivor is only a finding if the mutant means something: a
mutation that recreates a defect which actually shipped (`TASK-DK0349`) says "the suite would not
have caught this". A mutation invented to make a test look load-bearing says nothing. So the
catalogue in `scripts/mutation_manifest.json` is a list of bugs, not of code.

**Two rules, and they are the whole design.**

1. **Never run on a dirty tree.** Applying a mutant writes a file, and another writer's uncommitted
   work is in this tree — five incidents tonight. `git status --porcelain` is checked first, and any
   dirty path refuses the run and is named. `--worktree` is the safe mode: a throwaway
   `git worktree` at HEAD, clean by construction, so mutating cannot touch anybody's work.
2. **A survivor is a finding, not a harness failure.** It is printed as `SURVIVED` with the defect
   it recreates and the tests that were supposed to notice, and the run exits non-zero.

**Why this file is exempt from S603 and S607** (`pyproject.toml`, one line, this reason beside it):
the harness runs a small, fixed set of commands — `git`, `uv run pytest`, `node --test` — with
arguments it composes from its own manifest. No user input reaches them, there is no shell, and the
paths are deliberately partial so the run uses the tools the developer's shell does. Seventeen
per-call noqas would hide that; one line with a reason states it once.

**Restore is proved, not assumed.** Every applied file is hashed before and after; a mismatch aborts
the whole run and names the file, because a harness that silently leaves a mutant in the tree is
worse than no harness.

    python3 scripts/mutation_check.py --dry-run      # the catalogue, touching nothing
    python3 scripts/mutation_check.py --worktree     # run in a throwaway checkout at HEAD
    python3 scripts/mutation_check.py                # run here, refusing a dirty tree
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "scripts" / "mutation_manifest.json"
BACKEND = ROOT / "backend"


@dataclass(frozen=True)
class Mutant:
    id: str
    defect: str
    file: str
    find: str
    replace: str
    tests: tuple[str, ...]
    held_by: str
    todo: str


def manifest() -> tuple[Mutant, ...]:
    rows = json.loads(MANIFEST.read_text(encoding="utf-8"))["mutants"]
    return tuple(
        Mutant(
            id=row["id"],
            defect=row.get("defect", ""),
            file=row["file"],
            find=row["find"],
            replace=row["replace"],
            tests=tuple(row.get("tests") or ()),
            held_by=str(row.get("held_by") or ""),
            todo=str(row.get("todo") or ""),
        )
        for row in rows
    )


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dirty_paths(root: Path) -> list[str]:
    # Fixed argv, no shell, nothing from the caller: see the module docstring.
    out = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [line[3:].strip() for line in out.splitlines() if line.strip()]


def run_tests(root: Path, tests: tuple[str, ...]) -> bool:
    """True when the suite still passes — i.e. the mutant **survived**.

    The tests run **beside the mutant**, not in the checkout the script was started from: a run that
    reads the real tree asks the wrong question and answers it confidently (the first version of
    this function did exactly that and reported four survivors that were really kills).
    """
    backend = root / "backend"
    python_tests = [one for one in tests if one.startswith("tests/")]
    scripts = [one for one in tests if not one.startswith("tests/")]
    outcomes: list[bool] = []
    if python_tests:
        done = subprocess.run(
            ["uv", "run", "pytest", "-q", "-x", *python_tests],
            cwd=backend,
            capture_output=True,
            text=True,
            check=False,
        )
        outcomes.append(done.returncode == 0)
    if scripts:
        done = subprocess.run(
            ["node", "--test", *scripts],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        outcomes.append(done.returncode == 0)
    # A mutant that lists no test is a survivor, not a kill: nothing could notice it.
    return all(outcomes)


def apply_mutant(root: Path, mutant: Mutant) -> tuple[Path, str]:
    """Write the mutant, and return the file and the hash it had before."""
    path = root / mutant.file
    before = sha256(path)
    text = path.read_text(encoding="utf-8")
    if mutant.find not in text:
        raise LookupError(f"{mutant.file} does not contain the mutant's anchor")
    path.write_text(text.replace(mutant.find, mutant.replace, 1), encoding="utf-8")
    return path, before


def restore(root: Path, mutant: Mutant, before: str) -> None:
    """Put the file back and prove it, byte for byte."""
    subprocess.run(
        ["git", "checkout", "--", mutant.file],
        cwd=root,
        check=True,
    )
    after = sha256(root / mutant.file)
    if after != before:
        raise SystemExit(
            f"RESTORE FAILED for {mutant.file}: {before[:12]} before, {after[:12]} after. "
            "The run stops here rather than leave a mutant in the tree."
        )


def run_one(root: Path, mutant: Mutant, *, skip_held: bool) -> str:
    if mutant.todo:
        # A mutant whose anchor is a signature or a placeholder changes no answer. Counting it as
        # killed would be worse than not running it: it would claim the suite caught a bug it was
        # never asked about. The catalogue keeps it, and the report says what it needs.
        return f"SKIP     {mutant.id:<38} anchor to re-cut: {mutant.todo}"
    if skip_held and mutant.held_by:
        return f"SKIP     {mutant.id:<38} held by {mutant.held_by}"
    try:
        _applied, before = apply_mutant(root, mutant)
    except (LookupError, FileNotFoundError) as reason:
        return f"ERROR    {mutant.id:<38} {reason}"
    try:
        survived = run_tests(root, mutant.tests)
    except Exception as reason:  # a mutant that will not even run is an error, not a kill
        restore(root, mutant, before)
        return f"ERROR    {mutant.id:<38} {type(reason).__name__}: {reason}"
    restore(root, mutant, before)
    if survived:
        return f"SURVIVED {mutant.id:<38} {mutant.defect[:90]}"
    return f"KILLED   {mutant.id:<38} {' '.join(mutant.tests)}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="print the catalogue, touch nothing")
    parser.add_argument(
        "--worktree", action="store_true", help="run in a throwaway checkout at HEAD"
    )
    parser.add_argument(
        "--include-held", action="store_true", help="also run mutants whose file is held"
    )
    args = parser.parse_args(argv)

    mutants = manifest()
    if args.dry_run:
        for one in mutants:
            where = f" (held by {one.held_by})" if one.held_by else ""
            print(f"{one.id:<38} {one.file}{where}\n    {one.defect}")
            print(f"    tests: {' '.join(one.tests)}")
        print(f"\n{len(mutants)} mutants; {sum(1 for one in mutants if one.held_by)} held tonight")
        return 0

    if args.worktree:
        target = Path(tempfile.mkdtemp(prefix="mutation-checkout-"))
        subprocess.run(
            ["git", "worktree", "add", "--detach", str(target), "HEAD"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        root = target
        print(f"# a throwaway checkout at HEAD: {root} (nothing in the shared tree is touched)")
    else:
        dirty = dirty_paths(ROOT)
        if dirty:
            print("refused: the tree is dirty, so a mutant would be written over someone's work:")
            for path in dirty:
                print(f"  {path}")
            print("run with --worktree to use a clean throwaway checkout at HEAD instead.")
            return 2
        root = ROOT

    results = []
    try:
        for mutant in mutants:
            line = run_one(root, mutant, skip_held=not args.include_held)
            print(line)
            results.append((mutant, line.split()[0]))
    finally:
        if args.worktree:
            subprocess.run(
                ["git", "worktree", "remove", "--force", str(root)],
                cwd=ROOT,
                check=False,
                capture_output=True,
            )

    survivors = [one for one, verdict in results if verdict == "SURVIVED"]
    errors = [one for one, verdict in results if verdict == "ERROR"]
    killed = len([one for one, verdict in results if verdict == "KILLED"])
    print(
        f"\n{killed} killed, {len(survivors)} survived, {len(errors)} error, "
        f"{len(results) - killed - len(survivors) - len(errors)} skipped"
    )
    for one in survivors:
        print(f"SURVIVOR: {one.id} — the suite would not catch: {one.defect}")
    for one in errors:
        print(f"MANIFEST: {one.id} — the anchor or the test path needs re-reading ({one.file})")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
