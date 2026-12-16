"""A lane's `now / budget / ceiling` table, for its own files, without the gate.

`check_sizes.py` is the gate: it walks every scope root and answers for the tree. A lane that
edits two files sitting at their recorded budgets cannot get *its* number out of it without
running the whole static gate, which lanes are told not to run while other work is in flight - so
it argues in prose ("two of my files are over budget, no ceiling breached") instead of quoting
`now/budget`, and a prose argument about a number is exactly what this repository spent a night
deleting.

This is a **reader**, not a second opinion: the rules are `check_sizes.py`'s and are imported from
it, never restated here. The only fact it adds is the delta against a base ref, which it asks git
for; it walks no scope root.

    make check-sizes-delta BASE=<sha>
    uv run python scripts/check_sizes_delta.py --base <sha>

    backend/tests/mine.py  now 712  budget 700  ceiling 700  (grown by 12 since BASE)  OVER budget
    scripts/book.py  now 740  budget 700  ceiling 700  (unchanged since BASE)  debt, unchanged

Exit **0** every changed file at or under budget - including a file already over its budget at
BASE and not grown, which is printed `debt, unchanged` and is the whole reason this command
exists; **1** a changed file over its budget, or a code file outside every scope, which the gate
would also fail and this must not call green; **2** nothing to compare, said in one line because a
bare `2` teaches nothing.

What it cannot see: a file under 50 lines has no budget signal (printed `budget —`); a file over
its *ceiling* at its recorded budget is the gate's `named debt` and carries no label here, so read
its `now` against `ceiling`; a base ref that does not resolve is exit 2 and named; and the gate's
named exemptions are skipped by the same `code_like` it uses. With no `--base`, the default is
`base_refusal.start_sha()` (the merge-base with the branch's upstream `@{upstream}`); a branch with
no upstream refuses exit 2 (`NOT MEASURED`, `pass BASE=<sha>`), never a stale `origin/main`
fallback. It reads the tree and the recorded budgets; it never writes them.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
for entry in (str(SCRIPTS), str(ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

GREEN, OVER, NOTHING = 0, 1, 2


def count_lines(blob: bytes) -> int:
    """Lines as `check_sizes.lines` counts them, without decoding a blob.

    `bytes.splitlines()` would count a form feed or a U+2028 as a line break and a text file's
    `for line in handle` would not, so the two readings would disagree on a file that has one.
    """
    return blob.count(b"\n") + (1 if blob and not blob.endswith(b"\n") else 0)


def base_lines(base: str, rels: list[str]) -> dict[str, int]:
    """Each path's size at `base` in one git call; a path base never had is simply absent.

    One `git cat-file --batch` rather than a `git show` per file: 454 changed files cost 4.3 s as
    separate children and 0.2 s as one, and a number a lane is meant to quote must be cheap enough
    to run on a whim. The protocol answers per spec either `<oid> blob <size>\n<content>\n` or
    `<spec> missing`, so a deleted-then-readded or brand new path is a missing key, never a zero.
    """
    if not rels:
        return {}
    asked = "".join(f"{base}:{rel}\n" for rel in rels)
    done = proc.run(
        ["git", "cat-file", "--batch"], cwd=check_sizes.ROOT, input=asked.encode(), text=False
    )
    if done.code != 0 or not isinstance(done.stdout, bytes):
        stderr = done.stderr
        said = stderr if isinstance(stderr, str) else stderr.decode(errors="replace")
        raise SystemExit(f"delta: git cat-file failed: {said.strip()}")
    counts: dict[str, int] = {}
    at = 0
    for rel in rels:
        end = done.stdout.index(b"\n", at)
        header, at = done.stdout[at:end], end + 1
        if b" blob " not in header:  # `<spec> missing`, or a path that was a tree at base
            continue
        size = int(header.rsplit(b" ", 1)[1])
        counts[rel] = count_lines(done.stdout[at : at + size])
        at += size + 1  # the newline git puts after each object
    return counts


def base_resolves(base: str) -> bool:
    done = proc.run(
        ["git", "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"],
        cwd=check_sizes.ROOT,
    )
    return done.code == 0


def ceiling_for(rel: str) -> int | None:
    """The design ceiling `check_sizes.SCOPES` gives this path, or None if no scope claims it."""
    for prefix, suffix, ceiling in check_sizes.SCOPES:
        if rel.startswith(f"{prefix}/") and rel.endswith(suffix):
            return ceiling
    return None


def since(now: int, floor: int | None, base: str) -> str:
    """The parenthetical: how this file moved since the base, or that it is new to the base."""
    if floor is None:
        return f"new since {base}"
    if now == floor:
        return f"unchanged since {base}"
    return f"{'grown' if now > floor else 'shrunk'} by {abs(now - floor)} since {base}"


def row(rel: str, now: int, budget: str, ceiling: int, floor: int | None, base: str) -> str:
    return f"{rel}  now {now}  budget {budget}  ceiling {ceiling}  ({since(now, floor, base)})"


def report(base: str) -> int:
    """Print one row per changed code file and return the exit code this lane should read."""
    if not base_resolves(base):
        print(f"delta: nothing to compare: base ref {base!r} does not resolve here")
        return NOTHING
    touched = [rel for rel in check_sizes.changed_files(base) if check_sizes.code_like(rel)]
    if not touched:
        print(f"delta: nothing to compare: no changed code files vs {base}")
        return NOTHING

    budgets = json.loads(check_sizes.BUDGETS.read_text()) if check_sizes.BUDGETS.exists() else {}
    scoped = {rel: ceiling_for(rel) for rel in touched}
    floors = base_lines(base, [rel for rel, ceiling in scoped.items() if ceiling is not None])
    over = debt = unmeasured = 0
    for rel in touched:
        ceiling = scoped[rel]
        if ceiling is None:
            # The gate fails a changed code file in no scope rather than passing it; so do we.
            print(f"{rel}  outside every scope, not measured")
            unmeasured += 1
            continue
        now, floor = check_sizes.lines(check_sizes.ROOT / rel), floors.get(rel)
        if now < check_sizes.SMALL_FILE_LINES:
            # A budget this small is noise, not design signal: the gate ignores it, so we print
            # the ceiling and a dash rather than repeating a number nobody uses.
            print(row(rel, now, "—", ceiling, floor, base))
            continue
        budget = budgets.get(rel, ceiling)
        if budget < check_sizes.SMALL_FILE_LINES:
            budget = ceiling
        note = ""
        if now > budget:
            if floor is not None and floor >= now:
                # This size predates the base: debt somebody else recorded, not this lane's.
                note = "  debt, unchanged"
                debt += 1
            else:
                note = "  OVER budget"
                over += 1
        print(row(rel, now, str(budget), ceiling, floor, base) + note)

    print(
        f"delta: {len(touched)} changed file(s) vs {base} · "
        f"{len(touched) - over - debt - unmeasured} at or under budget · "
        f"{over} over budget · {debt} debt, unchanged"
        + (f" · {unmeasured} outside every scope" if unmeasured else "")
    )
    return OVER if over or unmeasured else GREEN


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="scripts/check_sizes_delta.py",
        description="The size table for the files this branch changed, and the delta since BASE.",
    )
    parser.add_argument(
        "--base",
        default=None,
        metavar="REF",
        help="base ref (default: base_refusal.start_sha(), the upstream merge-base; refuses exit 2 "
        "when the branch has no upstream)",
    )
    args = parser.parse_args(argv)
    base = args.base
    if not base:
        import base_refusal  # pyrefly: ignore[missing-import] - a sibling script

        base = base_refusal.start_sha()
        if not base:
            print(f"delta: NOT MEASURED — {base_refusal.no_start()}")
            return NOTHING
    return report(base)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
