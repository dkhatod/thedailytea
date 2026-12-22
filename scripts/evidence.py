"""Where a lane's evidence goes: the clone's evidence dir, never a worktree's copy.

`git coworktree add` carries `harness-local/` (it is in `.worktreeinclude`) and not `.cache`,
so a worktree holds a **copy** of `harness-local/agent-workflow/scratch/`. A lane that writes
there has written into a directory nobody else reads: on 14 Dec one lane's `RESULT.md` sat in a
worktree copy, invisible to the manager, and was nearly lost with the worktree (friction #3,
measured cost: one manual copy and a near-miss).

    make evidence REL=suite-stratum/RESULT.md          # prints the absolute path
    P=$(make evidence REL=suite-stratum/RESULT.md)     # ... and a shell can capture it
    make evidence REL=suite-stratum/RESULT.md ARGS=--touch   # create the file, parents included

**Not `PATH=`.** `make evidence PATH=…` is the obvious spelling and it cannot work: make exports
a command-line variable into the recipe, so `PATH=suite-stratum/RESULT.md` leaves the shell
unable to find `uv`, `git` or `mkdir` (`/bin/sh: uv: command not found`, measured on this tree).
The Makefile refuses that spelling by name rather than failing 40 lines later.

**What it cannot see.** It resolves one root — `<clone>/harness-local/agent-workflow/scratch` —
and refuses a `REL` that climbs out of it (`..`, an absolute path elsewhere). It does not know
which of the clone's worktrees is yours, whether another lane is already writing that file, or
whether the name means anything: `make lanes` prints the same root so the two agree.

Exit contract: **0** a path printed · **2** usage: no `REL`, a `REL` that escapes the evidence
root, or an evidence root that does not exist under the clone.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: The override a caller may set instead of relying on the resolution (a scratch sweep, a test).
ENV = "TDTOBS_EVIDENCE"

#: A lane name is a filename and a directory name: no `/`, no dot-lead, nothing that climbs.
LANE_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{0,60}$")


def shared_checkout(root: Path | None = None) -> Path:
    """The checkout that owns the shared `harness-local/`: see the owner, never re-derive it.

    `tools.test_visibility.home.shared_checkout` resolves a linked worktree to the checkout
    whose lake and evidence dir the lanes share — the same fact the observer needs, recorded
    once in `<git-dir>/tea-shared-checkout`, beside `tea-lanes`. One owner, so `make evidence`
    and a run's `run_root()` can never point at two different checkouts.
    """
    sys.path.insert(0, str(ROOT / "harness" / "bin"))
    from tools.test_visibility.home import (
        shared_checkout as owner,  # pyrefly: ignore[missing-import]
    )

    return owner(root if root is not None else ROOT)


def evidence_root() -> Path:
    """`$TDTOBS_EVIDENCE`, else the clone's `harness-local/agent-workflow/scratch`."""
    override = os.environ.get(ENV)
    if override:
        return Path(override).expanduser().resolve()
    return shared_checkout() / "harness-local" / "agent-workflow" / "scratch"


def resolve(raw: str) -> Path:
    """`raw` under the evidence root, creating the parents, or a `ValueError` saying why not."""
    text = raw.strip()
    if not text:
        raise ValueError("an empty REL is not a path; name the file, e.g. REL=lane/RESULT.md")
    candidate = Path(text)
    root = evidence_root()
    full = (candidate if candidate.is_absolute() else root / candidate).resolve()
    if full != root and root not in full.parents:
        raise ValueError(
            f"{text}: outside {root} — evidence lives under that root, and `..` climbs out of it"
        )
    full.parent.mkdir(parents=True, exist_ok=True)
    return full


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="evidence.py", description="Resolve a lane's evidence path under the clone."
    )
    parser.add_argument("rel", metavar="REL", nargs="?", help="path under the evidence root")
    parser.add_argument(
        "--touch", action="store_true", help="create the file too, so it exists before you fill it"
    )
    parser.add_argument(
        "--print-root", action="store_true", help="print the evidence root instead of a path"
    )
    args = parser.parse_args(argv)
    if args.print_root:
        print(evidence_root())
        return 0
    if args.rel is None:
        print("[error] name a REL", file=sys.stderr)
        return 2
    try:
        target = resolve(args.rel)
    except ValueError as refusal:
        print(f"[error] {refusal}", file=sys.stderr)
        return 2
    if args.touch:
        target.touch()
    print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
