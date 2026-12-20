from __future__ import annotations

from typing import Any


def refresh_signatures(conn: Any, signatures: Any) -> None:
    wanted = sorted({sig for sig in signatures if sig})
    if not wanted:
        return
    found: dict[str, tuple[Any, Any, Any]] = {}
    for sig, count, first, last, lex_first, lex_last in conn.execute(
        "SELECT t.signature, COUNT(*), arg_min(r.run_id, r.started_at), "
        "arg_max(r.run_id, r.started_at), min(r.run_id), max(r.run_id) "
        "FROM test_results t JOIN runs r ON r.run_id = t.run_id "
        "WHERE t.signature IN ? GROUP BY t.signature",
        [wanted],
    ).fetchall():
        found[sig] = (count, first or lex_first, last or lex_last)
    for sig in wanted:
        if sig in found:
            count, first_run, last_run = found[sig]
            conn.execute(
                "UPDATE signatures SET seen_count = ?, first_run = ?, last_run = ? "
                "WHERE signature = ?",
                [count, first_run, last_run, sig],
            )
        else:
            conn.execute("DELETE FROM signatures WHERE signature = ?", [sig])
