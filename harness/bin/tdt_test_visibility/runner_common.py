"""Small helpers shared by the runner-specific CLI modules."""

from __future__ import annotations

import importlib.metadata
import os
import platform
import socket
import subprocess
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import Any

from .common import TOOL_DIR, digest_file, write_json

REPO_ROOT = TOOL_DIR.parents[1]

_SECRET_MARKERS = ("KEY", "SECRET", "TOKEN", "DATABASE")
_KNOB_PREFIXES = ("EDITION_", "CUT_", "MAX_", "TDT_")


def input_path(pairs: list[str], name: str, cwd: Path) -> Path | None:
    """Resolve a `--input NAME=PATH` pair against the caller's working dir."""
    for pair in pairs:
        key, separator, raw = pair.partition("=")
        if separator and key == name:
            path = Path(raw)
            return path if path.is_absolute() else cwd / path
    return None


def native_entry(run_path: Path, relative: str, role: str) -> dict[str, Any] | None:
    """Describe a native artifact only when it is actually on disk."""
    path = run_path / relative
    if not path.is_file():
        return None
    return {"path": relative, "role": role, "sha256": digest_file(path)}


# --------------------------------------------------------------------------
# Run-start snapshot (env + git facts the lake ingests later)
# --------------------------------------------------------------------------


def _hostname() -> str | None:
    with suppress(OSError):
        return socket.gethostname() or None
    return None


def _pillow_version() -> str | None:
    with suppress(importlib.metadata.PackageNotFoundError, Exception):
        return importlib.metadata.version("pillow")
    return None


def _model_files_present() -> bool:
    """Probe for model files: ``$TDT_MODEL_DIR`` when set, else the repo tree.

    Without the override this checks ``backend/app/**/models/*.onnx`` under
    the repo root (the layout ``backend/app/core/models`` uses today).
    Fail-soft ``False`` on any filesystem error.
    """
    try:
        override = os.environ.get("TDT_MODEL_DIR")
        if override:
            root = Path(override)
            return root.is_dir() and any(root.rglob("*.onnx"))
        return any((REPO_ROOT / "backend" / "app").glob("**/models/*.onnx"))
    except OSError:
        return False


def _knobs(env: dict[str, str] | None = None) -> dict[str, str]:
    """Edition knobs worth remembering, minus anything secret-shaped.

    Keys must start with ``EDITION_``/``CUT_``/``MAX_``/``TDT_`` and must not
    contain KEY, SECRET, TOKEN or DATABASE (case-insensitive substring).
    """
    source = os.environ if env is None else env
    return {
        key: source[key]
        for key in sorted(source)
        if key.startswith(_KNOB_PREFIXES)
        and not any(marker in key.upper() for marker in _SECRET_MARKERS)
    }


def _git_snapshot(cwd: Path) -> dict[str, Any]:
    """Fail-soft git facts; every field is ``None`` when git cannot answer."""
    snapshot: dict[str, Any] = {
        "sha": None,
        "branch": None,
        "dirty": None,
        "subject": None,
        "committed_at": None,
    }

    def git(*args: str) -> str | None:
        try:
            result = subprocess.run(
                ["git", "-C", str(cwd), *args],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        return result.stdout.strip() if result.returncode == 0 else None

    snapshot["sha"] = _str_or_none(git("rev-parse", "HEAD"))
    snapshot["branch"] = _str_or_none(git("rev-parse", "--abbrev-ref", "HEAD"))
    status = git("status", "--porcelain")
    snapshot["dirty"] = bool(status) if status is not None else None
    log = git("log", "-1", "--format=%s%x00%cI")
    if log and "\x00" in log:
        subject, committed = log.split("\x00", 1)
        snapshot["subject"] = _str_or_none(subject.strip())
        snapshot["committed_at"] = _str_or_none(committed.strip())
    return snapshot


def _str_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _z_paths(cwd: Path, *args: str) -> list[str] | None:
    """One git command's NUL-separated path list, or ``None`` when git cannot answer."""
    try:
        done = subprocess.run(
            ["git", "-C", str(cwd), *args],
            capture_output=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode != 0:
        return None
    return [piece.decode("utf-8", "surrogateescape") for piece in done.stdout.split(b"\0") if piece]


def _worktree_blobs(cwd: Path) -> dict[str, str | None] | None:
    """``path -> blob id`` for every path whose content in the worktree differs from HEAD.

    A run's sha names a commit, but a lane that runs the suite with uncommitted edits measured
    *this* content instead, and no sha can recover it afterwards -- which is how a gate blessed a
    run that measured a tree nobody has (ADR-0192). So the run records it, as git's own blob id
    (the same address ``git rev-parse HEAD:path`` gives for a committed file), so the merge gate
    can compare identity against a blob instead of trusting a moved HEAD.

    ``None`` when git cannot answer (not a repository, a timeout): the lake must then read the run
    as *content not recorded*, never as *nothing differed*. ``{}`` means the tree was clean.
    """
    changed = _z_paths(cwd, "diff-index", "--name-only", "-z", "HEAD", "--")
    if changed is None:
        return None
    untracked = _z_paths(cwd, "ls-files", "--others", "--exclude-standard", "-z") or []
    paths = sorted({path for path in changed if path} | set(untracked))
    present = [path for path in paths if (cwd / path).is_file()]
    hashed: list[str] = []
    if present:
        fed = "".join(f"{path}\n" for path in present)
        try:
            done = subprocess.run(
                ["git", "-C", str(cwd), "hash-object", "--stdin-paths"],
                input=fed.encode("utf-8", "surrogateescape"),
                capture_output=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        if done.returncode != 0:
            return None
        hashed = done.stdout.decode("ascii", "replace").split()
        if len(hashed) != len(present):
            return None
    overlay: dict[str, str | None] = dict.fromkeys(paths)  # absent in the worktree: no blob
    overlay.update(dict(zip(present, hashed, strict=True)))
    return overlay


# Snapshot probes: (key, callable(cwd) -> value) pairs merged into the
# snapshot dict. A dotted key ("env.x" / "git.y") fills that sub-dict; a bare
# key whose callable returns a dict ("git") merges the whole section.
# Adding a probe = appending one entry here; build_snapshot never changes.
PROBES: list[tuple[str, Callable[[Path], Any]]] = [
    ("env.python_version", lambda cwd: platform.python_version()),
    ("env.pillow_version", lambda cwd: _pillow_version()),
    ("env.platform", lambda cwd: platform.platform()),
    (
        "env.corpus_present",
        lambda cwd: bool((REPO_ROOT / "harness-local" / "corpus").is_dir()),
    ),
    ("env.model_files_present", lambda cwd: _model_files_present()),
    ("env.knobs", lambda cwd: _knobs()),
    ("env.extra", lambda cwd: {"hostname": _hostname(), "cwd": str(cwd)}),
    ("git", _git_snapshot),
    # After the block above, so it lands beside the sha it qualifies rather than replacing it.
    ("git.worktree_blobs", _worktree_blobs),
]


def build_snapshot(cwd: Path | None = None) -> dict[str, Any]:
    """Gather the ``snapshot.json`` payload for a run starting now.

    Every probe is fail-soft: a raising probe contributes ``None`` (or an
    empty section for dict probes) instead of breaking the run.
    """
    cwd = Path(cwd) if cwd is not None else Path.cwd()
    snapshot: dict[str, Any] = {"env": {}, "git": {}}
    for key, probe in PROBES:
        try:
            value = probe(cwd)
        except Exception:
            value = None
        if "." in key:
            section, subkey = key.split(".", 1)
            target = snapshot.setdefault(section, {})
            if isinstance(target, dict):
                target[subkey] = value
        elif isinstance(value, dict):
            target = snapshot.setdefault(key, {})
            if isinstance(target, dict):
                target.update(value)
        else:
            snapshot[key] = value
    return snapshot


def write_snapshot(run_dir: Path, cwd: Path | None = None) -> dict[str, Any]:
    """Write ``snapshot.json`` into a run dir and return the payload."""
    snapshot = build_snapshot(cwd)
    write_json(Path(run_dir) / "snapshot.json", snapshot)
    return snapshot
