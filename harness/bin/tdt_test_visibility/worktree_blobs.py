"""What a worktree's content *is*, as git blob ids: the one fact a run's sha cannot recover.

A run's sha names a commit, but a lane that runs the suite with uncommitted edits measured this
content instead, and no sha can reconstruct it afterwards -- which is how a gate blessed a run
that measured a tree nobody has (ADR-0192). So the run records it, as git's own blob id (the same
address ``git rev-parse HEAD:path`` gives for a committed file), and the lake writes one
``run_blobs`` row per path.

Split out of ``runner_common`` when the two readers of this fact -- the probe that records it and
the run line that prints it -- pushed that module past its size budget: what a worktree's content
is, and the snapshot of the machine that measured it, are different questions.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

#: The cap on the pairs one run records. A lane that deletes a generated tree and re-runs would
#: otherwise hash and write tens of thousands of rows before its first test starts, and the lake
#: is the shared artefact: 5 000 pairs measured 1.05 MB of DuckDB (210 B a row, 14 Dec), and past
#: that a run's overlay is a finding about the tree, not evidence about a test.
MAX_WORKTREE_BLOBS = 5000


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


def _changed_paths(cwd: Path) -> list[str] | None:
    """Every path whose content differs from HEAD, sorted; ``None`` when git cannot answer."""
    changed = _z_paths(cwd, "diff-index", "--name-only", "-z", "HEAD", "--")
    if changed is None:
        return None
    untracked = _z_paths(cwd, "ls-files", "--others", "--exclude-standard", "-z")
    if untracked is None:
        return None
    return sorted({path for path in changed if path} | set(untracked))


def _hash_paths(cwd: Path, paths: list[str]) -> dict[str, str | None] | None:
    """``path -> blob id`` for ``paths`` in one ``git hash-object``; ``None`` when it fails."""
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


def overlay(cwd: Path) -> tuple[int, dict[str, str | None] | None]:
    """``(paths that differ from HEAD, path -> blob)`` -- the overlay is ``None`` when nothing may
    be recorded.

    One computation for both readers: the probe writes the overlay, and the run's printed line
    needs the count when the cap is what stopped it. A second git call to answer the second
    question would be a second owner of the same fact.

    ``None`` when git cannot answer (not a repository, a timeout) *and* over
    ``MAX_WORKTREE_BLOBS``: both mean *content not recorded*, which the lake reads as `unknown`,
    never as *nothing differed*. ``{}`` means the tree was clean, which is a fact.
    """
    paths = _changed_paths(cwd)
    if paths is None:
        return 0, None
    if len(paths) > MAX_WORKTREE_BLOBS:
        return len(paths), None
    return len(paths), _hash_paths(cwd, paths)


def blob_section(cwd: Path) -> dict[str, object]:
    """The ``git.worktree_blobs`` field, plus the count when the cap stopped the probe short.

    Over the cap the field is ``None`` -- *not recorded*, exactly like a run from before this
    table -- because the reader falls back to the run's sha for a path the overlay omits
    (``scripts/verdict_lake.py:measured_paths``). A truncated overlay would therefore prove a path
    the run had edited, which is the gate blessing a tree nobody has. The count rides beside it so
    the truncation is a printed number rather than a silence.
    """
    over, recorded = overlay(cwd)
    if recorded is None and over > MAX_WORKTREE_BLOBS:
        return {"worktree_blobs": None, "worktree_blobs_over_cap": over}
    return {"worktree_blobs": recorded}
