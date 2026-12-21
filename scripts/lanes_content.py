"""The content behind the names: what a claim holds besides a path.

A claim held *names*, so it could warn about a collision and never about a rewrite: the
ledger said `free` while a neighbour reverted and rewrote a held file, twice, at ~25 minutes
each. Each path's bytes are recorded by the id git names them (`git hash-object` without
`-w`, hashed in-process by `unclaimed.blob_oid`), so a later reader can tell that the file
moved under the claim.

The **working tree**, not `HEAD:<path>`: an uncommitted edit is the thing a revert destroys,
so the committed version would record the loss instead of noticing it. A row written before
this existed has no `blobs` and reads `content unrecorded`, which is a fact and not an error.

What it cannot see, and never claims: the holder's own writes (the baseline is claim time),
who moved the bytes (mtime says when, not by whom), and a change that puts the same bytes
back, which reads as silence because nothing was lost.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import lanes_ledger as ledger  # pyrefly: ignore[missing-import] - a sibling script, on sys.path at call time
import lanes_stale as stale  # pyrefly: ignore[missing-import] - a sibling script, on sys.path at call time
import unclaimed  # pyrefly: ignore[missing-import] - a sibling script, on sys.path at call time

BLOB_SHORT = 4


def blob_of(path: str) -> str | None:
    """The id git names this path's working-tree bytes with, or None when there are no bytes.

    The working tree, not `HEAD:<path>`: an uncommitted edit is the thing a neighbour's revert
    destroys, so the committed version would record the loss instead of noticing it.
    `unclaimed.blob_oid` hashes the bytes on disk the way git does and starts no child, so five
    paths cost five small reads. Only sameness is read back, and both ends are computed here, so
    a SHA-256 object format still compares like with like.
    """
    return unclaimed.blob_oid(ledger.ROOT / path)


def short(blob: str | None) -> str:
    """A blob id as a line shows it; a path with no bytes says so in words."""
    return blob[:BLOB_SHORT] if blob else "none"


def content_tail(claim: ledger.Claim, path: str) -> str | None:
    """What to say beside a claim whose path's bytes are not the bytes it recorded, or None.

    This is the whole point of recording them: a claim holds *names*, so it could warn about a
    collision and never about a rewrite. When they differ, the line names both times — since when
    the claim held it, and when the bytes on disk last moved — because which of the two came first
    is the question a lane actually has. Advisory like the rest of the ledger: nothing is refused.
    """
    blobs = claim.get("blobs")
    if not isinstance(blobs, dict):
        return "content unrecorded"
    recorded = blobs.get(path)
    current = blob_of(path)
    if recorded == current:  # both absent is a path that still has no bytes: no news
        return None
    if current is None:
        return f"content gone (recorded blob {short(recorded)})"
    moved_at = moment(ledger.ROOT / path)
    return f"content changed {moved_at} (blob {short(current)} ≠ {short(recorded)})"


def moment(path: Path) -> str:
    """When these bytes landed, in the clock the claim's start is printed in.

    The mtime is the only time a moved file carries: a revert and a rewrite both set it, and
    nothing else records when a path changed under a claim.
    """
    try:
        landed = path.stat().st_mtime
    except OSError:  # pragma: no cover - the bytes were there a moment ago, in blob_of
        return "at an unknown time"
    return stale.clock(dt.datetime.fromtimestamp(landed).isoformat(timespec="seconds"))


def content_record(paths: list[str], previous: Any) -> dict[str, str]:
    """The blobs a claim records: today's bytes for each path, and the first record for a held one.

    A widen keeps the baseline of a path the claim already holds. Resampling it would hide the
    lane's own writes since the first claim, and those writes are exactly when a neighbour's
    revert is expensive to find.
    """
    kept = previous if isinstance(previous, dict) else {}
    recorded: dict[str, str] = {}
    for path in paths:
        if path in kept:
            recorded[path] = kept[path]
            continue
        found = blob_of(path)
        if found is not None:  # no bytes yet: absent from the record, and arriving is a change
            recorded[path] = found
    return recorded


# --- the commands -----------------------------------------------------------
