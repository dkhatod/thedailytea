"""Checkout readiness: place ignored worktree entries intact and report missing setup truthfully.

The two halves answer one question a fresh checkout asks: are the things git does not carry
actually usable? `place_entry` preserves a symlinked entry (a lane's `node_modules`) as a
symlink instead of copying its target; `findings` probes the Python imports and the frontend
binaries rather than trusting a directory's existence.

It lives under `probes/` because `scripts/` stays flat until repo-scaffolding-2 and this is a
library with no make verb of its own. It cannot see database reachability or whether `.env`
holds usable values: `--check` must not start containers, so those stay with setup.py's own steps.
"""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

IMPORTS = "import app.config, app.db, app.worker"
FRONTEND_BINS = ("svelte-kit", "svelte-check", "vitest")


@dataclass(frozen=True)
class Finding:
    """One readiness fact, with the command that fixes it when it is false."""

    label: str
    ready: bool
    remedy: str

    @property
    def message(self) -> str:
        return (
            f"{self.label} present" if self.ready else f"{self.label} missing; run: {self.remedy}"
        )


def place_entry(src: Path, dst: Path) -> None:
    """Place one entry: a symlink as itself, a directory reflink-cloned where APFS supports it.

    On macOS `cp -cR` clones a directory copy-on-write so a 414 MB node_modules costs only
    metadata blocks; other hosts fall back to a plain copy, which is a real copy.
    """
    if src.is_symlink():
        dst.symlink_to(os.readlink(src))
    elif src.is_dir():
        clone = (
            sys.platform == "darwin"
            and proc.run(("cp", "-cR", str(src), str(dst)), timeout=300).code == 0
        )
        if not clone:
            shutil.copytree(src, dst, symlinks=True, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dst)


def imports_work(python: Path, root: Path) -> bool:
    """True only when the interpreter imports the app settings, database layer and worker."""
    if not python.is_file():
        return False
    ran = proc.run((str(python), "-c", IMPORTS), cwd=root, timeout=120)
    return ran.code == 0


def frontend_ready(frontend: Path) -> bool:
    """A private node_modules with the binaries; a symlink is shared state and breaks types."""
    modules = frontend / "node_modules"
    if modules.is_symlink():
        return False
    return modules.is_dir() and all((modules / ".bin" / name).exists() for name in FRONTEND_BINS)


def findings(root: Path) -> tuple[Finding, ...]:
    """The three report-only readiness facts, in the order setup prints them."""
    return (
        Finding(
            "Python dependencies",
            imports_work(root / ".venv" / "bin" / "python", root),
            "uv sync --all-groups",
        ),
        Finding(
            "Frontend dependencies",
            frontend_ready(root / "frontend"),
            "rm -f frontend/node_modules && cd frontend && npm ci",
        ),
        Finding(".env", (root / ".env").is_file(), "make setup"),
    )
