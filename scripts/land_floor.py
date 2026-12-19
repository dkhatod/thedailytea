"""The base a PR run's landing floor diffs against: the last landed floor, not `main`.

Owner ruling (18 Dec), measured on PR #129 at 746ebe584: base `db5085eb` (`main`) reds
`check_comments` on 8 389 unmarked comments that predate the why-marker rule, while the land-77
receipt `8b4a44baa` — the same tree's last landed floor — is green. One owner for the derivation:
the newest `chore(receipt): land-suite green at this tree` commit that is a strict ancestor of the
checked-out head, so a head that is itself a receipt compares with the receipt below it. The
walk is `git log --topo-order` from `head^@` — every strict ancestor, all parents of a merge
head included — so a receipt merged in from a side branch is a candidate too. No such ancestor (a
shallow clone, or a branch with one receipt) or a failed git log (a bad ref, not a repository)
reads as no receipt, falls back to the PR base and says so. The seam gate and the visibility row
keep the PR base: they ask what *this* diff changed.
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
    if not pr_base:
        return compare_base, f"land-check base: {compare_base} (push run: the before sha)"
    found = floor(head, root or Path.cwd())
    if not found:
        line = f"land-check base: {pr_base} (no land-suite receipt before {head}, PR base fallback)"
        return pr_base, line
    return found, (
        f"land-check base: {found} (last landed floor; "
        f"PR base {pr_base} reserved for the seam gate)"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The base a PR run's landing floor uses")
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
