"""The floor a changed file is measured from: its size at a base ref, not its budget.

Also owns the other ref question `check_sizes.py` asks: whether a `--changed` ref is a git
spelling of HEAD (the working-tree form) rather than a named base.

Split out of `check_sizes.py` when the `evidence` scope row did not fit under its recorded 476-line
budget: this is the one chore in that file that spawns a throwaway worktree, and the rules (what a
scope is, how lines are counted) stay in `check_sizes.py` and are read from it at call time, never
restated here. `check_sizes.ROOT` is read live so a test that points the gate at a scratch repo
also points this at the same repo.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

import check_sizes  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from harness.core import proc  # noqa: E402 - after the repo root is on sys.path


def lines_at_ref(ref: str, only: set[str] | None = None) -> dict[str, int]:
    """Per-path line counts at `ref`, through one throwaway worktree.

    The gate's own words are "no growth". A recorded budget remembers the last
    accepted size, but a file that was already over it before this branch has
    debt nobody in this branch caused; without this floor every lane inherits
    that debt as its own failure and the gate stops being about the change.
    `only` names the paths the caller will read: a changed-files run asks about the touched files,
    not every file in scope, so counting the rest only to discard it was pure wall time.
    """
    root = check_sizes.ROOT
    if only is not None:
        counts: dict[str, int] = {}
        for rel in sorted(only):
            blob = proc.run(("git", "show", f"{ref}:{rel}"), cwd=root)
            if blob.code == 0:
                counts[rel] = len(str(blob.stdout).splitlines())
        return counts
    worktree = Path(tempfile.mkdtemp(prefix="size-base-"))
    try:
        add = proc.run(["git", "worktree", "add", "--detach", str(worktree), ref], cwd=root)
        if add.code != 0:
            raise SystemExit(f"size: git worktree add {ref} failed: {add.stderr.strip()}")
        counts = {}
        for rel, _size, _ceiling in check_sizes.tracked_files(root=worktree):
            path = worktree / rel
            try:
                counts[rel] = len(path.read_text(encoding="utf-8").splitlines())
            except (OSError, UnicodeDecodeError):
                continue
        return counts
    finally:
        proc.run(["git", "worktree", "remove", "--force", str(worktree)], cwd=root)
        shutil.rmtree(worktree, ignore_errors=True)


def floor_counts(
    ref: str | None, files: list[tuple[str, int, int]] | None = None
) -> dict[str, int]:
    """Line counts at `ref` for `files`, or for every in-scope file when `files` is None."""
    if not ref:
        return {}
    return lines_at_ref(ref, None if files is None else {rel for rel, _s, _c in files})


def budgets_at_ref(root: Path, ref: str) -> dict[str, int]:
    """The recorded budget table at `ref`, or an empty mapping when the ref has none."""
    done = proc.run(("git", "show", f"{ref}:scripts/size_budgets.json"), cwd=root)
    if done.code != 0:
        return {}
    try:
        data = json.loads(done.text_out or done.stdout or "")
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def reasons_at_ref(root: Path, ref: str) -> dict[str, str]:
    """The written reasons at `ref`, or an empty mapping when the ref has none."""
    done = proc.run(("git", "show", f"{ref}:scripts/size_debt_reasons.json"), cwd=root)
    if done.code != 0:
        return {}
    try:
        data = json.loads(done.text_out or done.stdout or "")
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def budget_raises(root: Path, ref: str, budgets: Mapping[str, int]) -> list[tuple[str, int, int]]:
    """Rows whose recorded budget rose above `ref` as (path, old, new)."""
    old = budgets_at_ref(root, ref)
    small = check_sizes.SMALL_FILE_LINES
    return [
        (rel, old[rel], budgets[rel])
        for rel in sorted(budgets)
        if isinstance(old.get(rel), int)
        and old[rel] >= small
        and isinstance(budgets[rel], int)
        and budgets[rel] > old[rel]
    ]


def refuse_unreasoned_budget_raises(
    ref: str | None,
    budgets: Mapping[str, int],
    *,
    root: Path | None = None,
    reasons_path: Path | None = None,
) -> None:
    """Refuse a budget raised above `ref` with no fresh written reason.

    A reason already present at `ref` is stale for a later raise: only a reason that is
    absent at the base or changed since then authorizes the raise.
    """
    if not ref:
        return
    scan = check_sizes.ROOT if root is None else root
    raised = budget_raises(scan, ref, budgets)
    if not raised:
        return
    path = (
        check_sizes.BUDGETS.with_name("size_debt_reasons.json")
        if reasons_path is None
        else reasons_path
    )
    reasons = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    base_reasons = reasons_at_ref(scan, ref)
    unreasoned = [
        (rel, old, new)
        for rel, old, new in raised
        if not isinstance(reasons.get(rel), str)
        or not reasons[rel].strip()
        or reasons[rel] == base_reasons.get(rel)
    ]
    if not unreasoned:
        return
    for rel, old, new in unreasoned:
        print(
            f"size: refused: {rel}: recorded budget raised {old} -> {new} with no written reason "
            "for this raise (absent or unchanged since the base ref)",
            file=sys.stderr,
        )
    raise SystemExit(
        "size: a recorded budget may rise only with a fresh written reason: use "
        "scripts/size_pins.py --write --why '<reason>' within the ceiling (700 Python, 1900 "
        "Svelte), or split the file"
    )


#: A ref that spells this checkout's HEAD itself: `HEAD`, `@`, `HEAD~0`, `@{0}`, `HEAD^0`.
HEAD_EXPR = re.compile(r"^(?:HEAD|@)(?:$|[~^@:{])")


def is_head_spelling(ref: str) -> bool:
    """Whether `ref` is a git spelling of this checkout's HEAD, i.e. the working-tree form.

    A literal `== "HEAD"` guard was bypassed by `@`, `HEAD~0` and `@{0}`: git resolves all three
    to HEAD, so `--changed` diffed the tree against itself, saw no change and printed a vacuous
    green instead of the refusal. A named ref that happens to point at HEAD (a branch, a sha) is
    a named change set and stays a vacuous green, so the spelling is checked as well as the sha.
    """
    if not HEAD_EXPR.match(ref):
        return False

    def commit(spec: str) -> str | None:
        done = proc.run(("git", "rev-parse", "--verify", "-q", spec), cwd=check_sizes.ROOT)
        return (done.text_out or "").strip() if done.code == 0 else None

    head = commit("HEAD^{commit}")
    return head is not None and commit(f"{ref}^{{commit}}") == head
