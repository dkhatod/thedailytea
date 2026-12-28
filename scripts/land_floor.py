"""The landing floor base: PR base, workflow_dispatch base input, or bounded push before sha.

A pull-request floor diffs `github.event.pull_request.base.sha` (`--pr-base`), never a landed
receipt from its ancestry. A push uses its `before` sha as the same bounded base; the newest
`chore(receipt): land-suite green at this tree` strict ancestor of head replaces it only when
that receipt is at or after the before sha (a green floor inside the pushed range). A receipt
behind the before sha is stale and ignored, so a push never selects history its base did not
change. A before sha that is absent from the checkout, not an ancestor of head, or paired with a
bad head refuses exit 2 with the reason on stderr, never a guessed base. PR_BASE is
returned first, so a stale receipt in a PR's ancestry can never override it. Lane pushes no
longer run verify (a lane's PR is its single run), so the receipt path is reached only by
pushes to main and land/**.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

# why: the lander's receipt is a commit subject, not an API we can rename · docs/tooling.md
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


def _is_commit(ref: str, repo: Path) -> bool:
    if not ref:
        return False
    done = proc.run(
        ["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
        timeout=30,
    )
    return done.code == 0


def _is_ancestor(ancestor: str, head: str, repo: Path) -> bool:
    done = proc.run(
        ["git", "-C", str(repo), "merge-base", "--is-ancestor", ancestor, head], timeout=30
    )
    return done.code == 0


def resolve(
    compare_base: str, pr_base: str, head: str = "HEAD", root: Path | None = None
) -> tuple[str, str]:
    """(the base, the one line the job log prints so a reader can check the choice)."""
    if pr_base:
        return pr_base, f"land-check base: {pr_base} (PR base; push floor uses the push before sha)"
    repo = root or Path.cwd()
    receipt = floor(head, repo)
    if _is_commit(compare_base, repo) and _is_ancestor(compare_base, head, repo):
        if receipt and _is_ancestor(compare_base, receipt, repo):
            return receipt, (
                f"land-check base: {receipt} (landed floor at or after push before {compare_base})"
            )
        if receipt:
            return compare_base, (
                f"land-check base: {compare_base} "
                f"(push before sha; stale landed floor {receipt} predates it)"
            )
        return compare_base, f"land-check base: {compare_base} (push before sha)"
    landed = f"; landed floor {receipt} is not a bounded push base" if receipt else ""
    return "", (
        f"land-check base: refused — {compare_base!r} is not a commit behind {head} in this "
        f"checkout; workflow_dispatch needs the non-empty base input{landed}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The base a landing floor uses (PR or push run)")
    parser.add_argument("--compare-base", required=True, help="COMPARE_BASE or the push before sha")
    parser.add_argument("--pr-base", default="", help="the PR base sha; empty on a push run")
    parser.add_argument("--head", default="HEAD")
    args = parser.parse_args(argv)
    base, line = resolve(args.compare_base, args.pr_base, args.head)
    print(line, file=sys.stderr)
    if not base:
        return 2
    print(base)
    return 0


if __name__ == "__main__":
    sys.exit(main())
