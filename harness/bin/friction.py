"""One private file per friction report, and nothing else.

This module owns the store: publish one record atomically, or fail closed. What a
record may say and where this clone's inbox is live in ``friction_record``. A
report is a single summary string shaped ``obstacle → cost → smallest fix``;
anything without that shape is refused rather than stored unreadable. It lands
as its own JSON file under ``tea-friction/`` in the shared ``.git`` directory
(``--git-common-dir``) of the clone that ``env.ROOT`` belongs to — so every
linked worktree shares one store that survives worktree removal, while separate
clones never see each other's reports, and nothing is written to any worktree.
Published by an atomic rename, so a reader (the human, reviewing the files
directly) only ever sees complete records, and concurrent reporters never share
or interleave a file.

A record carries three things: a timestamp, the clone's branch and the redacted
summary — never the environment.

This module is deliberately write-only: there is no read, list or recall surface
here, and the module itself echoes nothing (`test_one_private_file_per_report_and_no_echo`).
The **command** still has to answer "did that land?": `make friction` prints the
inbox and its record count afterwards, so a lane can see an append instead of
re-filing the same observation. The summary is never echoed to stdout or stderr,
including on error. Outside a git checkout (or if git cannot answer) reporting
fails closed: nothing is stored anywhere else.
"""

from __future__ import annotations

import datetime
import json
import os
import sys
import uuid
from pathlib import Path

from friction_record import SHAPE, branch, inbox_dir, redact, shaped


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


def cmd_friction(a) -> int:
    summary = getattr(a, "summary", None)
    if not isinstance(summary, str) or not shaped(summary):
        print(f"[error] summary must read '{SHAPE}'", file=sys.stderr)
        return 2

    payload = (
        json.dumps(
            {
                "ts": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
                "branch": branch(),
                "summary": redact(summary.strip()),
            },
            ensure_ascii=False,
        )
        + "\n"
    )
    directory = inbox_dir()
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
        target = directory / f"{uuid.uuid4()}.json"
        os.replace(tmp, target)
        tmp = None
        _fsync_dir(directory)
    except (OSError, UnicodeEncodeError):
        print("[error] cannot record friction", file=sys.stderr)
        return 1
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    return 0
