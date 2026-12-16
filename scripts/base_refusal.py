"""The one sentence that refuses a base no lane can use, and the clause for judging one.

`verdict_base` answers *which* commit a lane diffs against; this module answers whether that answer
is usable. Two gates ask it — `scripts/static_changed.py` for the scoped linters and
`scripts/verify_changed.py` for the composed run — and a second copy of the threshold in either
would let the composed gate grade what its own static stage had just refused. Measured 15 Dec on
this feature line: 1 082 commits behind HEAD, 735 files of other lanes' work, so a lane could not
tell its own red from the branch's.

It judges a *guessed* base, not distance: `verdict_base` still uses a stale claim and prints the
distance, because a record is a fact and the merge base is an inference.
"""

from __future__ import annotations

import lanes_ledger as ledger  # pyrefly: ignore[missing-import] - a sibling script
import verdict_base  # pyrefly: ignore[missing-import] - a sibling script

#: The one sentence every surface prints for "my base"; the law is `docs/harness/HEAD.md`.
RULE = "BASE = the sha your lane started from"


def start_sha() -> str:
    """The sha this lane branch started from: merge-base HEAD with its upstream, or ""."""
    return ledger.git_line("merge-base", "HEAD", "@{upstream}") or ""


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
        f"{RULE} once (BASE=<sha>; `git merge-base HEAD @{{upstream}}` prints it), "
        "or claim with `make lanes CLAIM=<path> LANE=<lane>`, and it selects only its own"
    )
