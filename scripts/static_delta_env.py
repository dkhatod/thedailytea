"""Which tree's environment measures which tree.

`static_delta` runs the same four tools in two checkouts: the working tree, and a throwaway
worktree of the base ref that `--base` builds. The tools must run in the environment of the tree
they are measuring, and this module is the one place that decides it — the parsers in
`static_delta.py` and the page in `static_delta_page.py` do not.

The base side used to borrow *this* tree's venv (`uv run --project ROOT`). That venv carries the
editable install `.venv/lib/python3.13/site-packages/_editable_impl_thedailytea.pth`, whose only
content is the absolute path to *this* worktree's `backend`. So the base probe's interpreter listed
this tree as a site path and resolved every module twice: `app.curated.…` through the borrowed
path, `backend.app.curated.…` from the tree it was actually checking. Two names for one class are
two classes to a type checker, so the base side reported **26 signatures against this tree's 12**
and a tree nobody had touched printed `fixed: 14` (measured 15 Dec, `static_delta.py --base HEAD`).

That is worse than a cosmetic number. `fixed` is subtracted before `new` is counted, so a real new
`path|code` that collides with a phantom is silently filed as "fixed at the base" — a silent pass
inside the instrument whose whole subject is silent passes. Hence: a base checkout has its own
`pyproject.toml` and `uv.lock` and is measured in a venv of its own, synced from that lock.
"""

from __future__ import annotations

import os
from pathlib import Path


def owns_project(cwd: Path, root: Path) -> bool:
    """Whether `cwd` is a tree with its own `pyproject.toml`, and so a venv of its own.

    `root` (the working tree) is excluded on purpose: it is the current side, and a gate that
    synced it would install dependencies as a side effect of measuring them.
    """
    return os.path.realpath(cwd) != os.path.realpath(root) and (cwd / "pyproject.toml").is_file()


def uv_prefix(cwd: Path, root: Path) -> list[str]:
    """`uv run …` for the tree being measured, in that tree's own environment.

    The wheels are already in uv's cache from the lane's first `uv sync`, so a second environment
    for the same lock is a link job, not an install. Measured on 15 Dec: one `pyrefly check` costs
    0.65 s borrowed and 1.27 s in the base's own venv (creation and sync included), and a whole
    `static_delta.py --base HEAD` costs 2.5 s borrowed against 4.3 s honest — about +1.8 s, mostly
    the one-time venv, on a gate that already spends seconds in pyrefly. That is affordable; a
    wrong `fixed` count is not.
    """
    if owns_project(cwd, root):
        return ["uv", "run", "--project", str(cwd)]
    return ["uv", "run", "--no-sync", "--project", str(root)]


def tool_env(cwd: Path, root: Path) -> dict[str, str]:
    """The environment a tool runs in for `cwd`, with the venv pinned when the tree owns one.

    `UV_PROJECT_ENVIRONMENT` is inherited from whatever called the gate, and a caller that names
    this tree's venv hands the base probe the borrowed editable path again — the one thing that
    turns one module into two. So a base side states its own instead of inheriting one.
    """
    env = {**os.environ, "NO_COLOR": "1"}
    if owns_project(cwd, root):
        env["UV_PROJECT_ENVIRONMENT"] = str(cwd / ".venv")
    return env
