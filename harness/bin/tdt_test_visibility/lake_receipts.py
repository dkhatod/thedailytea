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

from contextlib import suppress
from pathlib import Path
from typing import Any

from .home import run_root
from .killer import for_receipt, is_kill
from .killer import stored as stored_kill
from .lake_receipt_fields import dirty, indexed, int_or_none, measured, receipt_run_id, stamp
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
        record_source(conn, source, parsed, unparsed, indexed(conn, parsed))
        return 0
    conn.execute("BEGIN TRANSACTION")
    try:
        for run_id, row in fresh:
            started, finished = stamp(row)
            record = for_receipt(row)
            killed = is_kill(record)
            kill = stored_kill(record, killed=killed, killed_count=1 if killed else 0)
            conn.execute(
                "INSERT INTO runs (run_id, started_at, finished_at, stage, exit_code, verdict,"
                " killer, killer_reason, killer_cap_s, killer_cap_mb, killer_peak_mb,"
                " killed_s, killed_count) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [
                    run_id,
                    started,
                    finished,
                    STAGE,
                    int_or_none(row.get("exit")),
                    VERDICT,
                    kill["killer"],
                    kill["killer_reason"],
                    kill["killer_cap_s"],
                    kill["killer_cap_mb"],
                    kill["killer_peak_mb"],
                    kill["killed_s"],
                    kill["killed_count"],
                ],
            )
            conn.execute(
                "INSERT INTO git_snapshots (run_id, sha, branch, dirty) VALUES (?,?,?,?)",
                [
                    run_id,
                    str(row.get("sha") or "") or None,
                    str(row.get("branch") or "") or None,
                    dirty(row.get("dirty")),
                ],
            )
            # `extra` is the lake's own open column: the command and the guard's numbers travel
            # with the row, so a reader can say *what* ran without a second file to read.
            conn.execute(
                "INSERT INTO env_snapshots (run_id, parameters, extra) VALUES (?,?,?)",
                [run_id, "{}", measured(row)],
            )
        conn.execute("COMMIT")
    except Exception:
        with suppress(Exception):
            conn.execute("ROLLBACK")
        raise
    record_source(conn, source, parsed, unparsed, indexed(conn, parsed))
    return len(fresh)
