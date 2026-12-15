"""Which commit a lane's verdict diffs against, and the one clause that says why.

`git merge-base HEAD origin/main` **is** `origin/main` on a stacked branch, so a lane inside one
still diffs against its siblings' commits — measured on this clone: 633 files, none of them the
lane's own, and 295 commits ahead of the merge base. The per-lane base cannot be derived from
git; it has to be recorded, and the claim already is a record of a moment in one checkout. So:

    make verdict    # base 4f2a1c9d (recorded when lane "cover" claimed these paths, 42m ago)
    make verdict ARGS='--base origin/main'   # the caller's own answer, still the override

Three answers, in this order, and every one of them is printed beside the verdict:

1. **`--base`**: the caller chose it.
2. **this checkout's live claim**: the sha it recorded when the lane claimed its paths. A claim is
   a fact about a *moment*: widening it keeps that sha, because a verdict already running was
   counting against it. A claim more than `STALE_COMMITS` behind HEAD is still used — the blob
   join forgives content that did not move — and its distance is printed instead of pretending.
3. **the merge base of HEAD and `origin/main`**: CI, a fresh clone, a merged branch. Said out loud,
   never silently substituted for a claim.

The claim record is read through `scripts/lanes.py`, its owner: nothing here parses a ledger file
by hand, and a claim this module cannot read is a claim that does not exist.

Exit: `resolve` returns a `Base` and never raises — a base that cannot be used becomes the
fallback with the reason in `why`, and the caller's `git rev-parse` is what refuses to measure.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import lanes_ledger as ledger  # pyrefly: ignore[missing-import] - a sibling script

#: What a lane with no claim diffs against: the ref this branch merges into.
UPSTREAM = "origin/main"
#: A claim this far behind HEAD stops describing where the lane started. Printed, still used:
#: this clone was 295 commits past its merge base on 14 Dec, so refusing would be a wall.
STALE_COMMITS = 20
#: The one sentence the fallback prints, so a reader can check it without reading this file.
FALLBACK = f"the merge base of HEAD and {UPSTREAM}"

Claim = dict[str, Any]


@dataclass(frozen=True)
class Base:
    """The ref to hand the gates, and one clause a reader can check the choice against."""

    ref: str
    why: str
    #: Which of the three answers this is: `given` (`--base`), `claim` (the sha one claim recorded),
    #: or `merge-base` (the fallback). A gate that must not narrow its own scope reads this rather
    #: than the words in `why`: a lane's own change set exists only in the `claim` case.
    source: str = "merge-base"


def resolve(explicit: str | None, lane: str | None = None, root: Path | None = None) -> Base:
    """The base for this run: `--base`, else this lane's claim, else the merge base."""
    if explicit:
        return Base(explicit, "given by --base", "given")
    live = live_claims()
    mine = owned(live, lane, root)
    if len(mine) == 1:
        return claimed(mine[0])
    why = several(mine) if mine else absent(live, lane)
    return Base(merge_base(), why)


def stale_guess(chosen: Base, count: int | None = None) -> str | None:
    """The sentence that refuses a *guessed* base this far behind HEAD, or None to measure.

    `source == "merge-base"` is "no claim and no `--base`": the only base git can name is where
    this branch forked from `origin/main`, and on a stacked feature line that fork point is every
    sibling lane's work. Measured 15 Dec here: 1 082 commits behind HEAD and 735 files, 34 pyrefly
    errors of which none was the lane's. A gate cannot tell its own red from the branch's, so it
    refuses and names the one thing that narrows it.

    It judges the *guess*, not distance: a claim `STALE_COMMITS` or more behind HEAD is still used
    (step 2 above), because a record is a fact and a fork point is an inference. Both gates read
    this one clause, so the scoped gate and the composed one cannot disagree about the base.

    `count` is how many files the caller has already selected, for the sentence; a caller that does
    not know yet omits it, and the clause reads the same either way.
    """
    if chosen.source != "merge-base":
        return None
    behind = distance(chosen.ref)
    if behind <= STALE_COMMITS:
        return None
    scope = f"those {count} file(s) are" if count is not None else "that set is"
    return (
        f"no claim here and the only base git can name is {behind} commits behind HEAD, so "
        f"{scope} every lane's work since {UPSTREAM}, not this lane's; pass "
        "BASE=<the commit this lane started from> once, or `make claim`, and it selects only its own"
    )


def live_claims() -> list[Claim]:
    """Every claim that still holds, read through the ledger's own reader."""
    _, files = ledger.ledger_files()
    claims, _broken = ledger.read_claims(files)
    return [claim for claim in claims if not ledger.stale_reason(claim, ledger.DEFAULT_TTL_MIN)]


def owned(live: list[Claim], lane: str | None, root: Path | None = None) -> list[Claim]:
    """The claims this run could belong to: the named lane, or the ones made in this checkout.

    Not the process: ten live claims shared one session pid on 14 Dec, so host, pid and branch
    matched for all of them. The checkout a claim was made in is the only identity left, and a
    lane that is not in that checkout names itself with `--lane`.

    The checkout is an *argument*, defaulting to `ledger.ROOT`, and not the constant alone: a
    `tmp_path` can never equal a path resolved at import, so a test of this function could only
    stub the constant — proving the stub, not the reader. Same shape as `tree_source`'s `root=`:
    the real caller says nothing and gets the checkout it runs in.
    """
    if lane:
        return [claim for claim in live if claim["lane"] == lane]
    here = str((root or ledger.ROOT).resolve())
    return [claim for claim in live if claim.get("cwd") == here]


def claimed(claim: Claim) -> Base:
    """One claim, as the base: its sha, with the age a reader needs and its distance from HEAD."""
    name, sha = claim["lane"], str(claim.get("sha") or "")
    if not sha:
        return Base(
            merge_base(),
            f'lane "{name}" claimed before the sha was recorded: re-claim it - {FALLBACK}',
        )
    if not known(sha):
        return Base(
            merge_base(),
            f'lane "{name}" claimed at {sha[:8]}, which this clone does not have - {FALLBACK}',
        )
    when = ledger.age(ledger.minutes_since(claim["started"]))
    behind = distance(sha)
    drifted = f", {behind} commits behind HEAD" if behind > STALE_COMMITS else ""
    return Base(sha, f'recorded when lane "{name}" claimed these paths, {when}{drifted}', "claim")


def several(mine: list[Claim]) -> str:
    """More than one claim here: named, never guessed between — the ledger refuses to guess too."""
    names = ", ".join(sorted(claim["lane"] for claim in mine))
    return f"{len(mine)} claims here ({names}): pass --lane - {FALLBACK}"


def absent(live: list[Claim], lane: str | None) -> str:
    """Why no claim is this run's, in the words a lane can act on.

    The other lanes are named, capped: ten claims in one clone is normal here, and a first line
    that lists all ten is a first line nobody reads.
    """
    if lane:
        return f'no live claim by lane "{lane}" - {FALLBACK}'
    others = sorted(claim["lane"] for claim in live)
    if others:
        named = ", ".join(others[:3]) + (f" and {len(others) - 3} more" if len(others) > 3 else "")
        return f"no claim was made in this checkout ({named} claimed elsewhere) - {FALLBACK}"
    return f"no claim - {FALLBACK}"


def merge_base() -> str:
    """`origin/main`'s fork point with HEAD, or the ref itself when git cannot say."""
    return ledger.git_line("merge-base", "HEAD", UPSTREAM) or UPSTREAM


def known(sha: str) -> bool:
    """Whether this clone holds that commit: a rebased or collected sha cannot be a base."""
    return ledger.git_line("rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}") is not None


def distance(sha: str) -> int:
    """How many commits HEAD is past `sha`; an unanswerable count is not a stale claim."""
    counted = ledger.git_line("rev-list", "--count", f"{sha}..HEAD")
    return int(counted) if counted and counted.isdigit() else 0
