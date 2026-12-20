"""The station probe files: a separate dependency digest for the reel's bundle identity."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROBES = Path("backend") / "app" / "curated" / "probes"


def probes_files(root: Path | None = None) -> tuple[Path, ...]:
    """The probe files sorted by repo-relative path, skipping pycache bytecode and refusing escapes."""
    repo = (root or REPO).resolve()
    probes = repo / PROBES
    if not probes.is_dir():
        return ()
    found: list[Path] = []
    for current, dirnames, filenames in os.walk(probes, followlinks=False):
        base = Path(current)
        for name in list(dirnames):
            path = base / name
            if name == "__pycache__":
                dirnames.remove(name)
                continue
            if path.is_symlink():
                resolved = path.resolve()
                if not resolved.is_relative_to(probes):
                    raise ValueError(f"probe symlink escapes {probes}: {path} -> {resolved}")
                dirnames.remove(name)
        for name in filenames:
            if name.endswith((".pyc", ".pyo")):
                continue
            path = base / name
            if path.is_symlink():
                resolved = path.resolve()
                if not resolved.is_relative_to(probes):
                    raise ValueError(f"probe symlink escapes {probes}: {path} -> {resolved}")
                if not resolved.is_file():
                    continue
            elif not path.is_file():
                continue
            found.append(path)
    return tuple(sorted(found, key=lambda path: path.relative_to(repo).as_posix()))


def probes_key(root: Path | None = None) -> str:
    """The length-framed content digest of the station probe files."""
    repo = (root or REPO).resolve()
    digest = hashlib.sha256()
    for path in probes_files(root):
        relative = path.relative_to(repo).as_posix().encode()
        data = path.read_bytes()
        digest.update(f"{len(relative)}:".encode())
        digest.update(relative)
        digest.update(f"{len(data)}:".encode())
        digest.update(data)
    return digest.hexdigest()
