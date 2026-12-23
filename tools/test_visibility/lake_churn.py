"""Churn ingest: which paths keep changing, and when they last did.

Coverage says what a run executed and ``test_results`` says what failed; the
one input the lake could not answer was *churn* — the files a team keeps
editing, which is where a missing test costs the most. This module folds one
``git log`` over a window into ``file_churn``, one row per path.

It is a materialised view, not history: a refresh deletes the table and writes
it again, so nothing here is append-only (``editions``/``item_versions`` are
the lake's history; this is a snapshot of the last N days). Two consequences
worth knowing:

- ``last_sha``/``last_at`` are the *newest* commit that touched the path. git
  log prints newest first, so the first time a path appears is the answer.
- Only paths that still exist are recorded. A file deleted after its commits
  landed would otherwise rank at the top of every "thinly covered, always
  changing" report forever, and no test can be written for a file that is
  gone. The stat sweep costs about a millisecond per thousand paths.

The git call is one seam (``churn_git_log``) and injectable through
``ingest_churn(git=...)``, so tests hand over a transcript and never shell out
to the real repository. No git (a tarball, a container without git) is a
skip, not an error: the caller's run must never fail for churn. A name git
C-quotes (a `"`, a `\\` or a control character in the filename) is not the
name on disk, so the existence check below drops it: a rare, silent omission
in favour of never recording a path no reader can open.
"""

from __future__ import annotations

import os
import subprocess
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from .lake_ingest import _parse_ts

__all__ = ["CHURN_REFRESH_HOURS", "CHURN_SINCE", "churn_git_log", "ingest_churn", "parse_churn"]

#: The window every row describes. Wide enough that a "hot" file is hot for a
#: reason, short enough that last quarter's refactor does not dominate.
CHURN_SINCE = "90 days ago"
#: Refresh at most this often: churn is a daily fact, and every observed run
#: would otherwise pay for the git call (measured on this repo, 90-day window:
#: 0.5 s cold — git log 0.13 s, 4395 stats 0.02 s, 2770-row rewrite 0.25 s —
#: and 0.1 ms while the window holds).
CHURN_REFRESH_HOURS = 24
#: Ingest-index key holding the last refresh (the index also holds run fingerprints).
_CHURN_AT = "_churn_at"
_GIT_TIMEOUT_S = 120


def churn_git_log(root: Path, since: str) -> str | None:
    """One ``git log`` over the window; ``None`` when git or the repo is absent.

    ``%x00%cI`` carries the committer date beside the sha so ``last_at`` needs
    no second call. ``core.quotepath=false`` keeps non-ASCII paths as they are
    printed on disk instead of git's octal quoting.
    """
    try:
        result = subprocess.run(
            [
                "git",
                "-c",
                "core.quotepath=false",
                "-C",
                str(root),
                "log",
                f"--since={since}",
                "--name-only",
                "--pretty=format:%H%x00%cI",
            ],
            capture_output=True,
            text=True,
            timeout=_GIT_TIMEOUT_S,
            check=False,
            env={**os.environ, "GIT_EDITOR": "true"},
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout if result.returncode == 0 else None


def parse_churn(log: str) -> dict[str, tuple[int, str, datetime | None]]:
    """``git log`` transcript -> ``{path: (commits, last_sha, last_at)}``.

    Newest first, so the first commit a path is seen in is the last one that
    touched it and later sightings only raise the count. A commit line is
    recognised by its ``\\0`` separator; a path before any commit line is not
    history this parser can attribute and is ignored rather than guessed.
    """
    found: dict[str, tuple[int, str, datetime | None]] = {}
    sha: str | None = None
    at: datetime | None = None
    for line in log.splitlines():
        # Not stripped: a path is exactly what git printed, and a name with
        # leading or trailing spaces would otherwise lose them.
        name = line
        if not name:
            continue
        if "\0" in name:
            sha, _, stamp = name.partition("\0")
            at = _parse_ts(stamp)
            continue
        if sha is None:
            continue
        previous = found.get(name)
        found[name] = (
            (1, sha, at) if previous is None else (previous[0] + 1, previous[1], previous[2])
        )
    return found


def _replace(conn: Any, rows: dict[str, tuple[int, str, datetime | None]]) -> None:
    """Swap the whole view in one transaction; a failure leaves the old rows."""
    conn.execute("BEGIN TRANSACTION")
    try:
        conn.execute("DELETE FROM file_churn")
        if rows:
            conn.executemany(
                "INSERT INTO file_churn (source_file, commits, last_sha, last_at)"
                " VALUES (?, ?, ?, ?)",
                [(path, count, sha, at) for path, (count, sha, at) in sorted(rows.items())],
            )
        conn.execute("COMMIT")
    except Exception:
        with suppress(Exception):
            conn.execute("ROLLBACK")
        raise


def ingest_churn(
    root: Path | None = None,
    since: str = CHURN_SINCE,
    *,
    conn: Any = None,
    git: Any = None,
    refresh_hours: float = CHURN_REFRESH_HOURS,
) -> dict[str, Any]:
    """Refresh ``file_churn`` for ``root``; never raises for a missing repo.

    ``status`` is ``refreshed`` (the table now describes the window),
    ``skipped`` (no git history, or a refresh younger than ``refresh_hours``).
    ``refresh_hours=0`` disables the throttle and the index write, which is what
    a test (and a backfill) wants. The index timestamp lives beside the
    ingest-index so a nightly refresh and an afternoon's observed runs do not
    each pay for the same git call.
    """
    from . import lake  # lazy: lake imports this module at its top

    now = datetime.now(UTC).replace(tzinfo=None)
    index: dict[str, Any] = lake._load_ingest_index() if refresh_hours > 0 else {}
    last = _parse_ts(index.get(_CHURN_AT))
    if last is not None and now - last < timedelta(hours=refresh_hours):
        return {"status": "skipped", "files": 0, "reason": "refreshed recently"}
    repo = Path(root) if root is not None else lake.REPO_ROOT
    log = (git or churn_git_log)(repo, since)
    if log is None:
        return {"status": "skipped", "files": 0, "reason": "no git history"}
    rows = {path: seen for path, seen in parse_churn(log).items() if Path(repo, path).is_file()}
    own = conn if conn is not None else lake.connect()
    try:
        _replace(own, rows)
    finally:
        if conn is None:
            own.close()
    if refresh_hours > 0:
        index[_CHURN_AT] = now.isoformat()
        lake._save_ingest_index(index)
    return {"status": "refreshed", "files": len(rows)}
