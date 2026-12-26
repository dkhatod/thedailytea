"""The one sentence that refuses a base no lane can use, and the clause for judging one.

`verdict_base` answers *which* commit a lane diffs against; this module answers whether that answer
is usable. Two gates ask it — `scripts/static_changed.py` for the scoped linters and
`scripts/verify_changed.py` for the composed run — and a second copy of the threshold in either
would let the composed gate grade what its own static stage had just refused. Measured 15 Dec on
this feature line: 1 082 commits behind HEAD, 735 files of other lanes' work, so a lane could not
tell its own red from the branch's.

It judges a *guessed* base, not distance: `verdict_base` still uses a stale claim and prints the
distance, because a record is a fact and the merge base is an inference.

`start_sha()` is the one owner of "my base" when a caller names none: the merge-base with the
branch's own upstream (`@{upstream}`), never a hard-coded `origin/main`. When git cannot name one
(a stacked branch with no upstream), `no_start()` is the refusal: it says *pass `BASE=<sha>`* and
never advises a command that itself exits 128 there.
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
for _entry in (str(_HERE.parents[1]), str(_HERE.parent)):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

import lanes_ledger as ledger  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
import verdict_base  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

#: The one sentence every surface prints for "my base"; the law is `docs/harness/HEAD.md`.
RULE = "BASE = the sha your lane started from"


def start_sha() -> str:
    """The sha this lane branch started from: merge-base HEAD with its upstream, or ""."""
    return ledger.git_line("merge-base", "HEAD", "@{upstream}") or ""


def diff_ref(root: Path, base: str) -> str:
    """The commit changed-path diffs use: merge-base(base, HEAD), else exact base.

    Branch-unique changes are what the branch introduced, not what the base added after the
    fork. Base-derived content/budget comparisons keep the exact base passed by the caller.
    """
    done = proc.run(("git", "merge-base", base, "HEAD"), cwd=root, timeout=60)
    found = str(done.stdout).strip() if done.code == 0 else ""
    return found or base


def no_start() -> str:
    """The refusal when git cannot name a base: name `BASE=<sha>`, never a failing command."""
    return (
        f"no upstream configured for this branch, so no base can be named — {RULE}: pass BASE=<sha>"
    )


def stale_guess(chosen: verdict_base.Base, count: int | None = None) -> str | None:
    """The refusal a guessed base this far behind HEAD earns, or None to measure.

    `count` is how many files the caller has already selected, for the sentence; a caller that does
    not know yet omits it, and the clause reads the same either way.
    """
    if chosen.source != "merge-base":
        return None
    behind = verdict_base.distance(chosen.ref)
    if behind <= verdict_base.STALE_COMMITS:
        return None
    scope = f"those {count} file(s) are" if count is not None else "that set is"
    return (
        f"no claim here and the only base git can name is {behind} commits behind HEAD, so "
        f"{scope} every lane's work since {verdict_base.UPSTREAM}, not this lane's; pass "
        f"{RULE} once (BASE=<sha>), "
        "or claim with `make lanes CLAIM=<path> LANE=<lane>`, and it selects only its own"
    )
