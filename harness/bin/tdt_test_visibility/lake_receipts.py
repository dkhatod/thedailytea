"""Fold `receipts.jsonl` into the lake: one run row per guarded command, and never a proof.

`scripts/memguard.sh` appends one JSON line per guarded run to `<runs>/receipts.jsonl` -- peak,
seconds, cap, exit, sha, command. A lane's suite run that never went through `observe run` leaves
no run dir, so before this module the lake had no row for it and `make verdict` could only answer
UNKNOWN ("no run in the lake measured content equal to <sha>"): the run happened, the evidence
did not. This puts the row where the lake reads.

**A receipt is evidence that something ran. It is not evidence of what passed.** There are no
per-test rows here, on purpose: a receipt cannot say a test passed, so it can never stand in for
an executed owner test. `verdict` reads these rows through `verdict_sources.read_lake`, which
keeps only runs that covered a test file the fast gate names -- a receipt covers none, so it is
reported in `WHAT RAN` and decides nothing. Making that structural rather than a rule is the
point: a receipt that grew a `test_results` row would be a different thing, and a different file.

The row is idempotent: its `run_id` is a digest of the line itself, so re-reading the file -- on
every `observe ingest`, on every `make tests` -- inserts nothing the second time. Nothing here
prunes: `lake.prune_lake` already owns retention, and a receipt is a run row like any other.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from .commands import index_fields
from .common import canonical
from .home import run_root
from .receipt_sources import parse, record_source

#: The one file the guard writes and this module reads. A sibling of the run dirs, not inside one:
#: a guarded run has no run dir, which is exactly why it needed this.
RECEIPTS_NAME = "receipts.jsonl"

#: The run stage a receipt lands under. `verdict` reads stages it does not know as "named, not
#: counted", so the name is also the answer to "what is this row?" for a person reading the lake.
STAGE = "receipt"

#: The observer's verdict vocabulary, plus one word for a receipt. It is deliberately NOT
#: `green`/`red`: `verdict_sources.TRUSTED_VERDICTS` holds exactly those two, and a receipt may
#: not be trusted as suite evidence even by accident.
VERDICT = "receipt"


def receipts_path() -> Path:
    """Where the guard writes its run rows: beside the run dirs, in the runs root."""
    return run_root() / RECEIPTS_NAME


def _rows(path: Path) -> Iterator[dict[str, Any]]:
    """Every parseable line of the file; a torn or malformed line is skipped, not fatal.

    The guard appends while other guards append (lanes run in parallel), so the last line may be
    half-written: the next ingest reads it whole. One parser (`receipt_sources.parse`), so the row
    this yields and the row the index counts are the same row.
    """
    if not path.is_file():
        return
    yield from parse(path)[0]


def receipt_run_id(row: dict[str, Any]) -> str:
    """A stable id from the line's own content, so re-reading the file inserts nothing new."""
    return "receipt-" + hashlib.sha256(canonical(row).encode("utf-8")).hexdigest()[:16]


def _stamp(row: dict[str, Any]) -> tuple[datetime | None, datetime | None]:
    """The run's start and finish, from its ISO timestamp and the guard's whole seconds."""
    raw = row.get("ts")
    if not isinstance(raw, str):
        return None, None
    try:
        started = (
            datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(UTC).replace(tzinfo=None)
        )
    except ValueError:
        return None, None
    seconds = row.get("seconds")
    finished = started + timedelta(seconds=seconds) if isinstance(seconds, int) else started
    return started, finished


def _int_or_none(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _dirty(value: Any) -> bool | None:
    """`true`/`false`/`null` from the guard, and `None` for a tree it could not inspect."""
    return value if isinstance(value, bool) else None


def ingest_receipts(conn: Any, path: Path | None = None) -> int:
    """Insert one run row per receipt the lake has not seen; return how many were new.

    `conn` is a writable lake connection (`lake.connect()`) and the caller owns it: one transaction,
    never closed or pruned here. A receipt carries no per-test rows (see the module docstring).
    """
    source = path or receipts_path()
    parsed, unparsed = parse(source)
    seen = {row[0] for row in conn.execute("SELECT run_id FROM runs").fetchall()}
    fresh: list[tuple[str, dict[str, Any]]] = []
    for row in parsed:
        run_id = receipt_run_id(row)
        if run_id not in seen:
            seen.add(run_id)
            fresh.append((run_id, row))
    if not fresh:
        record_source(conn, source, parsed, unparsed, _indexed(conn, parsed))
        return 0
    conn.execute("BEGIN TRANSACTION")
    try:
        for run_id, row in fresh:
            started, finished = _stamp(row)
            conn.execute(
                "INSERT INTO runs (run_id, started_at, finished_at, stage, exit_code, verdict)"
                " VALUES (?,?,?,?,?,?)",
                [run_id, started, finished, STAGE, _int_or_none(row.get("exit")), VERDICT],
            )
            conn.execute(
                "INSERT INTO git_snapshots (run_id, sha, branch, dirty) VALUES (?,?,?,?)",
                [
                    run_id,
                    str(row.get("sha") or "") or None,
                    str(row.get("branch") or "") or None,
                    _dirty(row.get("dirty")),
                ],
            )
            # `extra` is the lake's own open column: the command and the guard's numbers travel
            # with the row, so a reader can say *what* ran without a second file to read.
            conn.execute(
                "INSERT INTO env_snapshots (run_id, parameters, extra) VALUES (?,?,?)",
                [run_id, "{}", canonical(_measured(row))],
            )
        conn.execute("COMMIT")
    except Exception:
        with suppress(Exception):
            conn.execute("ROLLBACK")
        raise
    record_source(conn, source, parsed, unparsed, _indexed(conn, parsed))
    return len(fresh)


def _indexed(conn: Any, parsed: list[dict[str, Any]]) -> int:
    """How many of this file's runs the lake holds right now: the number the report accounts for."""
    wanted = {receipt_run_id(row) for row in parsed}
    if not wanted:
        return 0
    held = conn.execute("SELECT run_id FROM runs WHERE run_id IN ?", [sorted(wanted)]).fetchall()
    return len(held)


def _measured(row: dict[str, Any]) -> dict[str, Any]:
    """Every number the receipt carries, `kit` and `lane` included: readers join on those.

    Plus the verdict `commands.index_fields` computes, so the lake stores the *answer* and the
    report sums it instead of re-deriving a second one from a copy of the rule. `class` and
    `bytes_out` are copied verbatim: the guard is the only party that could know them.
    """
    kept = ("cmd", "kit", "lane", "seconds", "peak_mb", "cap_mb", "timeout_s")
    return {**{key: row[key] for key in kept if key in row}, **index_fields(row)}
