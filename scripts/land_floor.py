"""The landing floor base: the PR base on pull requests, the last landed floor on pushes.

Owner ruling (21 Dec, fixing PR #142): a pull-request floor compares against the PR's own base
commit (GitHub's `pull_request.base.sha`, passed as `--pr-base`), never the last landed
land-suite receipt. PR #142 was based on `856180c` but CI selected `8d4259bc` (an older landed
receipt in its ancestry), so owner-tests selected 35 of 234 files across history the PR did not
change. On a push the floor keeps the last landed floor: main push run 50850064662 used its before
sha `a66d9d7d5` and reported 7,973 unmarked comments added since it while the tree equalled green
`2765`, so a push compares with the newest `chore(receipt): land-suite green at this tree`
commit that is a strict ancestor of the checked-out head (a head that is itself a receipt compares
with the receipt below it). The walk is `git log --topo-order` from `head^@` — every strict
ancestor, all parents of a merge head included. No such ancestor (a shallow clone, or a branch
with one receipt) or a failed git log (a bad ref, not a repository) reads as no receipt and falls
back to the push's before sha. Lane pushes no longer run verify (a lane's PR is its single
run), so the receipt path is reached only by pushes to main/land/**; PR_BASE is returned first,
so a stale receipt in a PR's ancestry can never override the PR base. The seam gate and the
selector shadow row keep the PR base / compare base: they ask what *this* diff changed.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

# why: the lander's receipt is a commit subject, not an API we can rename · docs/harness/LANDING.md
RECEIPT = "chore(receipt): land-suite green at this tree"


def floor(head: str, repo: Path) -> str:
    """The newest land-suite receipt strictly below `head`; "" if none or git fails."""
    done = proc.run(
        ["git", "-C", str(repo), "log", "--topo-order", "--format=%H\t%s", f"{head}^@"], timeout=120
    )
    if done.code != 0:
        return ""
    for row in done.stdout.splitlines():
        sha, _sep, subject = row.partition("\t")
        if subject.startswith(RECEIPT):
            return sha
    return ""


def resolve(
    compare_base: str, pr_base: str, head: str = "HEAD", root: Path | None = None
) -> tuple[str, str]:
    """(the base, the one line the job log prints so a reader can check the choice)."""
    if pr_base:
        return pr_base, (
            f"land-check base: {pr_base} (PR base; last landed floor reserved for pushes)"
        )
    found = floor(head, root or Path.cwd())
    if not found:
        return compare_base, (
            f"land-check base: {compare_base} "
            f"(no land-suite receipt before {head}, push before sha fallback)"
        )
    return found, (
        f"land-check base: {found} "
        f"(last landed floor; push before {compare_base} reserved for the seam gate)"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The base a landing floor uses (PR or push run)")
    parser.add_argument("--compare-base", required=True, help="COMPARE_BASE or the push before sha")
    parser.add_argument("--pr-base", default="", help="the PR base sha; empty on a push run")
    parser.add_argument("--head", default="HEAD")
    args = parser.parse_args(argv)
    base, line = resolve(args.compare_base, args.pr_base, args.head)
    print(line, file=sys.stderr)
    print(base)
    return 0


if __name__ == "__main__":
    sys.exit(main())
