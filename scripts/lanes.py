"""Who is editing what, right now: an advisory, expiring claim on specific paths.

Nine lanes shared one checkout, nothing anywhere said which paths were claimed, and a
finished lane's file was copied over an unfinished lane's work. Worktrees prevent that by
isolation; the shared checkout — which a lane must use when its subject is data in
`.cache` — has no such protection. So a lane writes down the few files it is about to
change, and every later writer asks the ledger before copying.

    make lanes CLAIM="backend/app/compose.py scripts/x.py" LANE=fit
    make lanes CLAIM="backend/app/compose.py,scripts/x.py" LANE=fit   # a comma splits too
    make lanes ARGS='--check backend/app/compose.py'    # who holds it, since when
    make lanes                                          # every claim in this clone
    make lanes ARGS='--release'                         # drop the claim this lane made
    make lanes ARGS='--prune'                           # drop the stale ones

**Advisory, deliberately.** `--check` never blocks a write and nothing here intercepts one:
exit 1 is a fact to read ("someone else holds this"), not a veto. A blocking lock held by a
lane that died is the bureaucracy this brief exists to avoid, and it needs an ADR.

**Expiring, deliberately.** A claim is stale after `--ttl` minutes (90 by default) or when
the lane process that made it is gone; `make lanes` prints `stale` beside such a row and
`--prune` removes it. An advisory ledger that never forgets is bureaucracy. A claim within ten
minutes of its end is still live and says so on the next `--check` or `--claim`: two lanes lost
a claim mid-change because the row named only the start of the interval.

**Narrow, deliberately.** A claim covers 1 to 5 **code** paths: a directory or a glob is refused
(exit 2), because a claim is a promise about files, not a tree — and a promise about a tree
is what makes a registry territorial. A `.md` is documentation: recorded with the rest but
charged no slot, because a doc cannot collide destructively (two lanes editing one page is a
merge, not a lost file) and the change that must ship it is the same change. Two lanes lost
attempts to that collision on 14 Dec; one needed 13 paths and paid three claims for one change.

**Content, not only names.** The claim stores each path's blob — the bytes on disk, as git names
them — so a later reader can tell that the file moved. Names alone said `free` while a neighbour
reverted and rewrote a held file, twice, at ~25 minutes each. A claim file written before this
read `content unrecorded`, which is a fact and not an error.

**Discovery is the claim's other half.** The claim prints four answers per path — who imports
it, which tests reach it, the seam check that owns it, the nearest existing thing by concept —
because two of two reinstated lanes never ran `make find` before designing. The
answers come from `scripts/claim_kit.py`; a claim whose answers cannot be measured still
succeeds and says `NOT MEASURED`.

**Pending is the claim's second question.** `make lanes CLAIM=<path> LANE=<lane>` also names the
unlanded lane branches — reviewed shas in the shared `reviews/*.json` (resolved to full commits)
and `lane/*` refs not ancestors of `origin/land/final5`, deduped by (commit, lane), newest by
commit committerdate — whose diff touches the claimed path, with lane, sha, source and changed
file set; read-only, capped at 20 candidates and honest when refs, reviews or a sha are missing.
`--check` keeps its one-line free/held answer.

**And up to three verbs, which is the half the record says was missing.** A tool that arrives with
the block is one a lane reads; a tool it must remember is one it never runs. So the same claim ends
with the commands that fit what was claimed — at most three, one line each, and none of them a
target this checkout's Makefile does not declare.

**Where the ledger lives.** `$TDTOBS_LANES_DIR` if set, otherwise `<git-common-dir>/tea-lanes`
of the clone this checkout belongs to: the same shared store `harness/bin/friction.py` uses
for its inbox. Every linked worktree of a clone therefore reads and writes one ledger, and
no claim is ever a file in a worktree or in a commit (`harness-local/` is gitignored, so the
per-worktree alternative would have hidden every claim made in a worktree).

Exit contract: **0** free or done · **1** `--check` found a live claim held by someone else ·
**2** usage: no lane name, a directory, a glob, more than 5 code paths (a `.md` is free), a path
outside the checkout, an unreadable ledger, or a `--release` that would have to guess between two
lanes.
"""

from __future__ import annotations

import argparse
import sys

import lanes_claims as claims  # pyrefly: ignore[missing-import] - a sibling script, on sys.path at call time
import lanes_ledger as ledger  # pyrefly: ignore[missing-import] - a sibling script, on sys.path at call time
import lanes_stale as stale  # pyrefly: ignore[missing-import] - a sibling script, on sys.path at call time


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lanes",
        description="Who is editing what, right now: advisory, expiring claims on files.",
    )
    action = p.add_mutually_exclusive_group()
    action.add_argument(
        "--claim",
        nargs="+",
        metavar="PATH",
        help="claim up to 5 code paths (a .md takes no slot) as your lane",
    )
    action.add_argument("--check", metavar="PATH", help="who holds this file, and since when")
    action.add_argument(
        "--release",
        nargs="?",
        const="",
        metavar="LANE",
        help="remove your claim (or a named lane's)",
    )
    action.add_argument("--prune", action="store_true", help="remove every stale claim")
    p.add_argument("--lane", help="your lane's name, as in LANE=<name>")
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="with --prune: print what would go, and remove nothing",
    )
    p.add_argument(
        "--ttl",
        type=float,
        default=ledger.DEFAULT_TTL_MIN,
        metavar="MINUTES",
        help="staleness in minutes",
    )
    p.add_argument(
        "--window",
        type=float,
        default=ledger.DEFAULT_WINDOW_MIN,
        metavar="MINUTES",
        help="how long a claim may be quiet before --prune may call its owner gone",
    )
    return p


def main(argv: list[str]) -> int:
    try:
        args = parser().parse_args(argv)
    except SystemExit as exit_:  # argparse: --help is 0, a usage error is 2
        return int(exit_.code or 0)
    ttl = args.ttl if args.ttl >= 0 else ledger.DEFAULT_TTL_MIN
    if args.claim is not None:
        # A claim list is written `CLAIM="a.py b.py"`, but a comma reads the same to a human and
        # used to be **one path literally named `a,b,c`**, accepted at exit 0: the ledger said a
        # file was promised that no editor can create, and `--check` never matched the real paths.
        # Split on whitespace *and* comma so both spellings claim the paths the writer meant; a
        # path holding a comma stays reachable by `--check`, which takes one path and no split.
        raws = [chunk for entry in args.claim for chunk in entry.replace(",", " ").split()]
        return claims.claim(args.lane, raws, ttl)
    if args.check is not None:
        return claims.check(args.check, args.lane, ttl)
    if args.release is not None:
        return claims.release(args.release or args.lane)
    if args.prune:
        window = args.window if args.window >= 0 else ledger.DEFAULT_WINDOW_MIN
        return stale.prune(ttl, window, args.dry_run, args.lane)
    return claims.listing(ttl)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
