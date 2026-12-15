"""What each lane branch cost, in the numbers git keeps -- and `nm` where git cannot see.

A lane's effort is a story with no figures: the report says "five commits" and the wasted commands,
the idle wall clock and the megabytes of output are not in it. Half of that is recoverable from a
plain repository, on any machine, by anybody: so this prints one row per `lane/*` branch with the
commits, paths per commit, churn, rework, reverts, span and whether it landed, derived **only** from
`git log` and `merge-base`-free ancestry checks. No recorder, no cache, no daemon, no network.

    make lane-cost                              # every lane/* ref, window opens at the base's tip
    make lane-cost ARGS='--lane lane/cost-git'   # one branch
    make lane-cost ARGS='--since 2026-12-01'     # every lane/* ref touched since that date
    make lane-cost ARGS=--json                  # the same sheet for a machine
    make lane-cost ARGS='--repo /tmp/any-clone --base main'   # somebody else's repository

**Why not `make cost`.** That target already exists and prices a *pytest command you have not run*
(`scripts/cost.py`, exit 1 = "the lake cannot price some file"). This is a different subject: a lane
that already ran. Two subjects in one target is how one exit code comes to mean two things, so this
tool has its own name and `make cost` is untouched.

**Every cell it cannot fill prints `nm`, never `0`.** A zero is a measurement. The six cells only an
event-log adapter can answer -- commands, failures, retries, read-before-edit, edits, megabytes --
print `nm` and the header says `adapters: git`, so a reader can tell a cheap lane from an unmeasured
one. What this cannot see, in full: tokens (no repository keeps them), commands and their failures
(git knows the commits, not the attempts), retries and stuck loops, and wall-clock while idle -- a
lane blocked on a test spends minutes that look like nothing here. A future adapter fills those six
cells from an event log and changes no cell above.

**Not a gate.** Exit 0 when a sheet was printed; 2 when the arguments, the base or the repository
cannot answer (no lane ref in the window, an unknown branch, a directory that is not a repo), and it
says which. Never 1, so a lane cannot mistake a measurement for a red.

**Checked by** `uv run pytest harness/tests/test_lane_cost.py`: the exact row of a three-commit
throwaway repository, the six `nm` cells and the `adapters: git` header, the boundary (no file under
`harness/cost/` names the recorder), and the five refusals. `make selftest` registers it as
`not judged`, because those refusals are already cases rather than probes.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.cost import git as gitcost  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.cost import render  # noqa: E402  # pyrefly: ignore[missing-import]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="lane-cost",
        description="One row per lane branch: the numbers git keeps, and nm for the rest.",
    )
    parser.add_argument(
        "--repo", type=Path, default=ROOT, help="checkout to read (default: this one)"
    )
    parser.add_argument(
        "--base", help="integration base (default: origin/HEAD, origin/main, main…)"
    )
    parser.add_argument("--lane", help="one branch, answered whatever the window says")
    parser.add_argument(
        "--since", help="ISO date; the lane set is every lane/* ref with a newer tip"
    )
    parser.add_argument("--json", action="store_true", help="the same sheet, for a machine")
    args = parser.parse_args(argv)

    started = time.monotonic()
    try:
        sheet = gitcost.read_rows(args.repo, base=args.base, lane=args.lane, since=args.since)
    except gitcost.GitUnavailable as exc:
        print(f"lane-cost: {exc}", file=sys.stderr)
        return 2
    if not sheet.rows:
        window = sheet.window.isoformat() if sheet.window else "any"
        print(
            f"lane-cost: no lane/* ref with a tip in --since {window} answers against "
            f"{sheet.base}: nothing was measured",
            file=sys.stderr,
        )
        return 2
    print(render.document(sheet) if args.json else render.table(sheet, time.monotonic() - started))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
