"""Resolve the checkout whose lake, runs and evidence dirs this process shares."""

from __future__ import annotations

import contextlib
import os
from pathlib import Path

CHECKOUT = Path(__file__).resolve().parents[2]
HOME_ENV = "VISIBILITY_HOME"
POINTER = "tea-shared-checkout"


def git_dir(root: Path | None = None) -> Path | None:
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
    found = git_dir(root)
    if found is not None and found.parent.name == "worktrees":
        return found.parent.parent
    return found


def clone_root(root: Path | None = None) -> Path:
    here = root if root is not None else CHECKOUT
    shared = shared_git_dir(here)
    return shared.parent if shared is not None and shared.name == ".git" else here


def _lake(checkout: Path) -> bool:
    return (checkout / ".cache" / "tdt-visibility" / "visibility.duckdb").is_file()


def _recorded(here: Path) -> Path | None:
    shared = shared_git_dir(here)
    if shared is None:
        return None
    try:
        found = Path((shared / POINTER).read_text(encoding="utf-8").strip())
    except OSError:
        return None
    return found if found.is_dir() else None


def _remember(checkout: Path) -> None:
    shared = shared_git_dir(checkout)
    if shared is None or (shared / POINTER).exists():
        return
    with contextlib.suppress(OSError):
        (shared / POINTER).write_text(str(checkout) + "\n", encoding="utf-8")


def shared_checkout(root: Path | None = None) -> Path:
    here = root if root is not None else CHECKOUT
    if _lake(here):
        _remember(here)
        return here
    recorded = _recorded(here)
    if recorded is not None:
        return recorded
    return clone_root(here)


def run_root() -> Path:
    override = os.environ.get(HOME_ENV)
    if override:
        return Path(override).resolve()
    return shared_checkout() / ".cache" / "tdt-visibility" / "runs"
