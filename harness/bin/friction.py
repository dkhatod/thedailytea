"""Blind friction intake: one private file per report, and nothing else.

A report is a single summary string. It lands as its own JSON file under
``tea-friction/`` in the shared ``.git`` directory (``--git-common-dir``) of
the clone that ``env.ROOT`` belongs to — so every linked worktree shares one
store that survives worktree removal, while separate clones never see each
other's reports, and nothing is written to any worktree. Published by an
atomic rename, so a reader (the human, reviewing the files directly) only
ever sees complete records, and concurrent reporters never share or
interleave a file.

This module is deliberately write-only: there is no read, list or recall
surface here, and a successful report prints nothing. The summary is never
echoed to stdout or stderr, including on error. Outside a git checkout (or
if git cannot answer) reporting fails closed: nothing is stored anywhere else.
"""

from __future__ import annotations

import datetime
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

import env


def _fsync_dir(directory: Path) -> None:
    """Make the rename itself durable; best effort where a directory cannot be opened."""
    try:
        fd = os.open(directory, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def _report_dir() -> Path | None:
    """Shared private store for ``env.ROOT``'s clone, or None to fail closed.

    Anchored at ``env.ROOT`` (never the caller's cwd), with ``GIT_DIR``,
    ``GIT_COMMON_DIR`` and ``GIT_WORK_TREE`` stripped, so the caller's git
    environment cannot redirect a report into a different repository.
    """
    if not env.ROOT.is_absolute():
        return None
    git_env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE"}
    }
    try:
        result = subprocess.run(
            ["git", "-C", str(env.ROOT), "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True,
            text=True,
            env=git_env,
        )
    except (OSError, ValueError):
        return None
    common = result.stdout.strip()
    if result.returncode != 0 or not common or "\n" in common:
        return None
    common_dir = Path(common)
    return common_dir / "tea-friction" if common_dir.is_absolute() else None


def cmd_friction(a) -> int:
    summary = getattr(a, "summary", None)
    if not isinstance(summary, str) or not summary.strip() or "\x00" in summary:
        print("[error] summary must be a non-empty string", file=sys.stderr)
        return 2

    payload = (
        json.dumps(
            {
                "ts": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
                "summary": summary.strip(),
            },
            ensure_ascii=False,
        )
        + "\n"
    )
    directory = _report_dir()
    if directory is None:
        print("[error] cannot record friction", file=sys.stderr)
        return 1
    tmp: Path | None = None
    try:
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        tmp = directory / f".{uuid.uuid4().hex}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, directory / f"{uuid.uuid4()}.json")
        tmp = None
        _fsync_dir(directory)
    except (OSError, UnicodeEncodeError):
        print("[error] cannot record friction", file=sys.stderr)
        return 1
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    return 0
