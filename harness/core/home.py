"""Which checkout's lake and evidence dir this run belongs to: the clone, not the worktree.

Split out of `common` when that module reached its 242-line budget: run identity, atomic files
and event append are one responsibility, and *where the shared directories are* is another.

`git coworktree add` carries `.worktreeinclude` and not `.cache`, so a linked worktree starts
with an empty lake and a COPY of `harness-local/`: every run it makes lands where nobody reads
it, and its `RESULT.md` goes into a worktree that will be deleted (measured 14 Dec: three
minutes and six `NOT MEASURED` rows in one page; one nearly-lost work log).

The clone's main checkout is not the answer on a machine with 123 worktrees -- the lakes are
wherever the lanes work -- so the first checkout that HAS a lake records itself in
`<shared-git-dir>/tea-shared-checkout`, beside `tea-lanes` and `tea-friction`: one file, no
versioned state, `rm` to undo. Pure filesystem: no subprocess, no git binary.

The owner of `HOME_ENV` and `run_root`: a primitive in `harness/core/`, so the adapter's copy
boundary is literally core + bin top level. `harness/bin/tdt_test_visibility/home.py` re-exports
these names for the tea's callers.
"""

from __future__ import annotations

import contextlib
import os
from pathlib import Path

#: The checkout this module belongs to.
CHECKOUT = Path(__file__).resolve().parents[2]

#: The runs-root override, read by every process this tool starts. Deliberately NOT
#: `TDT_`-prefixed: `app.config.Settings` rejects every unknown `TDT_*` name as a deployment
#: typo, so exporting a `TDT_`-named home killed any child that then imported the app --
#: `make test-visible` could not even collect `harness/tests`.
HOME_ENV = "VISIBILITY_HOME"


def git_dir(root: Path | None = None) -> Path | None:
    """The clone's shared git dir, from either kind of checkout, without running git.

    In the main checkout `.git` is a directory; in a linked worktree it is a one-line pointer
    file. Everything one-per-clone (the claim ledger, the friction inbox, the shared-checkout
    pointer this module writes) hangs off this directory, which is the only place two worktrees
    of the same clone can both reach without versioning anything.
    """
    here = root if root is not None else CHECKOUT
    marker = here / ".git"
    try:
        if marker.is_dir():
            return marker
        if marker.is_file():
            text = marker.read_text(encoding="utf-8").strip()
            if text.startswith("gitdir:"):
                shared = Path(text.split(":", 1)[1].strip())
                return shared if shared.is_absolute() else (here / shared).resolve()
    except OSError:
        return None
    return None


def shared_git_dir(root: Path | None = None) -> Path | None:
    """The git dir EVERY worktree of this clone reaches: `<clone>/.git`, never `.../worktrees/x`."""
    found = git_dir(root)
    if found is not None and found.parent.name == "worktrees":
        return found.parent.parent
    return found


def clone_root(root: Path | None = None) -> Path:
    """The main checkout of the clone this one belongs to: `<clone>/.git -> <clone>`."""
    here = root if root is not None else CHECKOUT
    shared = shared_git_dir(here)
    return shared.parent if shared is not None and shared.name == ".git" else here


POINTER = "tea-shared-checkout"


def _lake(checkout: Path) -> bool:
    """Whether this checkout has ingested a lake, i.e. is the one the lanes actually read."""
    return (checkout / ".cache" / "tdt-visibility" / "visibility.duckdb").is_file()


def _recorded(here: Path) -> Path | None:
    """The checkout a previous lane registered in `<git-dir>/tea-shared-checkout`."""
    shared = shared_git_dir(here)
    if shared is None:
        return None
    try:
        found = Path((shared / POINTER).read_text(encoding="utf-8").strip())
    except OSError:
        return None
    return found if found.is_dir() else None


def _remember(checkout: Path) -> None:
    """Register the checkout that holds the lake, once, for every worktree made after it."""
    shared = shared_git_dir(checkout)
    if shared is None or (shared / POINTER).exists():
        return
    # A read-only .git is not an error: the fallbacks still resolve.
    with contextlib.suppress(OSError):
        (shared / POINTER).write_text(str(checkout) + "\n", encoding="utf-8")


def shared_checkout(root: Path | None = None) -> Path:
    """The checkout whose `.cache` and `harness-local/` every worktree of this clone shares.

    `git coworktree add` carries `.worktreeinclude` and not `.cache`, so a linked worktree
    starts with an empty lake and a COPY of the evidence dir: every run it makes lands where
    nobody reads it, and its `RESULT.md` goes into a worktree that will be deleted (measured
    cost, 14 Dec: three minutes and six `NOT MEASURED` rows in one page; one nearly-lost work
    log). The clone's main checkout is not the answer on a machine with many lanes -- the lakes
    are wherever the lanes work -- so the first checkout that HAS a lake records itself in the
    shared git dir, which is where `tea-lanes` and `tea-friction` already live. One file, no
    versioned state, removed by `rm`.

    Order: this checkout when it has the lake; else the recorded one; else the clone's own.
    """
    here = root if root is not None else CHECKOUT
    if _lake(here):
        _remember(here)
        return here
    recorded = _recorded(here)
    if recorded is not None:
        return recorded
    return clone_root(here)


def run_root() -> Path:
    """Every run dir the observer writes and reads: `HOME_ENV`, else the shared one."""
    override = os.environ.get(HOME_ENV)
    if override:
        return Path(override).resolve()
    return shared_checkout() / ".cache" / "tdt-visibility" / "runs"


# 20 keeps enough local history for current and last-stage comparison without
# unbounded growth; older runs are removed oldest-first by directory name.
