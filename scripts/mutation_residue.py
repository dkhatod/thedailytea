"""The marker a SIGKILL leaves behind: which mutant is in the tree, and the bytes to put back.

`mutation_probe.py` restores in a `finally`, and a `finally` does not run under SIGKILL — which is
exactly how a runaway run ends (`scripts/memguard.sh` kills the tree with `kill -9`). One mutated
line then stays in the checkout, and the next lane measures a repository that is not the one it
thinks it has. A marker is the only thing that survives a kill: it is written **before** the first
mutation and removed **after** the last restore has been proved by sha.

One small JSON sits beside the probe's other cache (`<root>/.cache/tdt-visibility/mutation-probe/
residue.json`): under the ignored `.cache/`, so it is per checkout and travels with the worktree it
describes rather than with the branch. It records the file, the original sha256, the mutant's
identity and sha256, the pid and the start, which is everything a later run needs to refuse with the
file named and everything `--restore` needs to put the bytes back and prove them.

**Refusal is exit 2, never a silent repair.** A marker whose run is gone, or that is older than the
run's own deadline, adds `this looks abandoned` and still refuses. `--restore` writes the original
bytes and checks the sha; if the file is neither the mutant nor the original — somebody edited on
top of it, or committed it — it refuses and keeps the marker, because those bytes are a human's
call.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # the probe imports this module; this module must not import the probe
    from mutation_catalogue import Mutation  # pyrefly: ignore[missing-import] - a sibling script

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # `harness.core` is a package at the root, not a sibling

from harness.core import proc  # noqa: E402 - after ROOT  # pyrefly: ignore[missing-import]

TOOL = "mutation_probe"
MARKER = "residue.json"


def home(root: Path) -> Path:
    """The marker's directory: beside the kill-map cache, never a tracked file."""
    return root / ".cache" / "tdt-visibility" / "mutation-probe"


def marker_path(root: Path) -> Path:
    return home(root) / MARKER


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(root: Path) -> dict[str, Any] | None:
    """The marker, or None. A JSON we do not recognise raises rather than reading as "no marker"."""
    path = marker_path(root)
    if not path.exists():
        return None
    found: Any = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(found, dict) or found.get("tool") != TOOL:
        raise ValueError(f"{path} is not a {TOOL} marker; move it aside and read it yourself")
    return found


def _write(root: Path, found: dict[str, Any]) -> None:
    path = marker_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_suffix(".tmp")
    scratch.write_text(json.dumps(found, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(scratch, path)  # a kill mid-write must not leave half a marker


def clear(root: Path) -> None:
    marker_path(root).unlink(missing_ok=True)


class Residue:
    """One run's marker: written before the first mutation, removed after the last proof."""

    def __init__(self, root: Path, module: Path, *, deadline_s: float) -> None:
        self.root = root
        self.file = module.resolve().relative_to(root.resolve()).as_posix()
        self.original = sha256_of(module.read_bytes())
        self.pid = os.getpid()
        self.started = datetime.now(UTC)
        self.deadline_s = deadline_s

    def note(self, one: Mutation, text: str) -> None:
        """Before `apply`: a kill between the two must still name the mutant that got written."""
        mutant = (text[: one.start] + one.new + text[one.end :]).encode("utf-8")
        _write(
            self.root,
            {
                "tool": TOOL,
                "file": self.file,
                "sha256": self.original,
                "mutant": one.ident,
                "line": one.line,
                "mutant_sha256": sha256_of(mutant),
                "pid": self.pid,
                "started": self.started.isoformat(),
                "deadline_s": self.deadline_s,
            },
        )

    def done(self) -> None:
        """After the last restore and its sha proof: nothing can be left, so nothing is claimed."""
        clear(self.root)


def _age(started: str, now: float | None) -> float:
    return (now if now is not None else time.time()) - datetime.fromisoformat(started).timestamp()


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def refusal(root: Path, *, now: float | None = None) -> str:
    """The exit-2 text for a marker left behind, or "" when the tree is clean."""
    try:
        found = read(root)
    except ValueError as reason:
        return f"refused: {reason}"
    if found is None:
        return ""
    age = _age(found["started"], now)
    state = (
        f"pid {found['pid']} is still running: wait for it to finish, or kill it"
        if _alive(found["pid"])
        else f"pid {found['pid']} is gone"
    )
    if age > found["deadline_s"]:
        state += (
            f", and {age:.0f}s is older than this run's own {found['deadline_s']:.0f}s deadline:"
            " this looks abandoned"
        )
    return (
        "refused: an interrupted run left a mutant in the tree (exit 2, nothing changed).\n"
        f"\n  file      {found['file']}"
        f"\n  mutant    {found['mutant']}   line {found['line']}"
        f"\n  on disk   {found['mutant_sha256'][:12]}   sha256 of the mutant, if nobody touched it"
        f"\n  original  {found['sha256'][:12]}   sha256 of the bytes to put back"
        f"\n  run       pid {found['pid']}, started {found['started']}, {age:.0f}s ago\n"
        f"\n  {state}.\n"
        "\n  one command puts the original bytes back and proves them by sha:\n"
        "      uv run python scripts/mutation_probe.py --restore\n"
        "  if the file was edited after the kill, --restore refuses and changes nothing: that is\n"
        "  a human's call.\n"
    )


def _head_bytes(root: Path, name: str) -> bytes | None:
    shown = proc.run(["git", "show", f"HEAD:{name}"], cwd=root, timeout=60, text=False)
    return shown.stdout if shown.ok and isinstance(shown.stdout, bytes) else None


def restore(root: Path) -> tuple[int, str]:
    """The original bytes back, proved by sha, marker cleared. (exit code, what happened)."""
    try:
        found = read(root)
    except ValueError as reason:
        return 2, f"restore refused: {reason}"
    if found is None:
        return 0, f"restore: no marker at {marker_path(root)}, so no run left a mutant behind"
    target = root / found["file"]
    on_disk = sha256_of(target.read_bytes()) if target.exists() else ""
    if on_disk == found["sha256"]:
        clear(root)
        return 0, (
            f"restore: {found['file']} already has the original {found['sha256'][:12]};"
            " marker cleared"
        )
    if on_disk != found["mutant_sha256"]:
        return 2, (
            f"restore refused: {found['file']} is {on_disk[:12] or 'missing'}, neither the original"
            f" {found['sha256'][:12]} nor the mutant {found['mutant_sha256'][:12]}."
            "\n        someone edited on top of the mutant, so those bytes are a human's call;"
            f" the marker stays at {marker_path(root)}"
        )
    original = _head_bytes(root, found["file"])
    if original is None or sha256_of(original) != found["sha256"]:
        return 2, (
            f"restore refused: HEAD no longer holds the original {found['sha256'][:12]} of"
            f" {found['file']} (moved by a commit?), so a checkout would write the wrong bytes;"
            f" the marker stays at {marker_path(root)}"
        )
    target.write_bytes(original)
    if sha256_of(target.read_bytes()) != found["sha256"]:
        return 2, f"restore FAILED: {found['file']} is not {found['sha256'][:12]} after writing it"
    clear(root)
    return 0, (
        f"restore: {found['file']} back to the original {found['sha256'][:12]} (sha256 proven"
        " against HEAD), marker cleared"
    )
