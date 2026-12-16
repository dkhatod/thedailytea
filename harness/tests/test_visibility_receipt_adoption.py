"""The lake's answer and the raw file's answer are one answer -- or the number is not evidence.

`scripts/adoption.py` reads `receipts.jsonl`; the `receipt-adoption` report reads the same rows
after `lake_receipts.ingest_receipts` folded them into `visibility.duckdb`. Two stores, one
classifier (`tdt_test_visibility/commands.py`, which the ingest uses to write what the report
sums), so agreement is a fact about the lake and a disagreement is a named defect in it. These
tests are that contract: the verdict is stored rather than re-derived, the index names what could
not be parsed, and the two fractions are equal on the same input.

`test_visibility_receipts.py` keeps what a *receipt row* means in the lake; this keeps what the
*lake is allowed to add to it*. Split at the size budget, on the seam the question already has.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness" / "bin"))
sys.path.insert(0, str(ROOT / "scripts"))  # `adoption`: the raw reader this lake must agree with

from tdt_test_visibility import lake, lake_receipts, reports  # noqa: E402

ROW: dict[str, object] = {
    "ts": "2026-12-14T15:44:42Z",
    "seconds": 41,
    "peak_mb": 604,
    "cap_mb": 4000,
    "timeout_s": 600,
    "exit": 0,
    "sha": "abc1234def5678",
    "branch": "lane/test-shape",
    "dirty": False,
    "cmd": "uv run python scripts/pytest_counts.py harness/tests/test_gate.py -q ",
}

#: The report's columns, in the order its SQL selects them. Stated once here so a test that reads
#: the rendered table cannot silently compare the wrong pair.
COLUMNS = (
    "window_from",
    "window_to",
    "rows",
    "rows_stored",
    "sessions",
    "guarded_sessions",
    "scoped_sessions",
    "denominator",
    "unparsed",
    "bytes_measured",
    "classes",
)


def a_lake() -> object:
    import duckdb

    conn = duckdb.connect(":memory:")
    lake.ensure_schema(conn)
    return conn


def a_mixed_lake_file(tmp_path: Path) -> Path:
    """One guarding lane, one scoped lane, one bypassing lane, and a torn line.

    Three sessions with three different answers, so a page that lost one of them cannot come out
    equal by accident.
    """
    rows: list[object] = [
        {**ROW, "lane": "a-lane", "kit": "lanes", "cmd": "make lanes LANE=a-lane", "class": "lane"},
        {
            **ROW,
            "ts": "2026-12-14T15:45:42Z",
            "lane": "c-lane",
            "cmd": "make tests FILES=harness/tests/test_x.py WHY=the scoped form",
            "class": "review",
        },
        {
            **ROW,
            "ts": "2026-12-14T15:46:42Z",
            "lane": "b-lane",
            "cmd": "uv run pytest harness/tests -q",
            "bytes_out": 4096,
        },
        "this line was torn mid-append and is not JSON",
    ]
    path = tmp_path / "receipts.jsonl"
    path.write_text("".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in rows))
    return path


def the_reports_row(conn: object) -> dict[str, str]:
    """The rendered report's one data row, as a dict keyed by its own column names."""
    page = reports.run_report("receipt-adoption", conn=conn)
    cells = next(line for line in page.splitlines() if line.startswith("| 20"))
    values = [cell.strip() for cell in cells.strip("|").split("|")]
    assert len(values) == len(COLUMNS), (values, COLUMNS)
    return dict(zip(COLUMNS, values, strict=True))


def test_the_lake_stores_the_verdict_so_no_second_copy_of_the_rule_exists(tmp_path: Path) -> None:
    """`scoped`, `bypass`, `kit_corroborated` and `session` are written at ingest, once.

    Recomputing them in SQL would be a second owner of the rule that decides what "adoption" means,
    and the two could disagree silently -- which is the defect this lake exists to make impossible.
    """
    conn = a_lake()
    assert (
        lake_receipts.ingest_receipts(conn, a_mixed_lake_file(tmp_path)) == 3
    )  # the torn line is not a row

    extras = [
        json.loads(one[0])
        for one in conn.execute("SELECT extra FROM env_snapshots").fetchall()  # type: ignore[attr-defined]
    ]
    by_session = {one["session"]: one for one in extras}
    # An unguarded verb is a label: `kit:lanes` is corroborated only because its `cmd` runs the
    # payload `make lanes` really starts, and the scoped form is the one thing that same kit is not.
    assert by_session["a-lane"]["kit_corroborated"] is True, by_session
    assert by_session["a-lane"]["scoped"] is False, by_session
    assert by_session["a-lane"]["gate_target"] == "lanes", by_session
    assert by_session["c-lane"]["scoped"] is True, by_session
    assert by_session["c-lane"]["kit_corroborated"] is None, by_session  # no kit: not guessed
    assert by_session["b-lane"]["bypass"] == ["pytest"], by_session
    assert by_session["b-lane"]["bytes_out"] == 4096, by_session  # copied, never re-derived


def test_the_ingest_index_names_what_it_could_not_parse(tmp_path: Path) -> None:
    """A skipped line leaves every denominator, and only the index can say how many did.

    The raw reader can count a torn line because it reads the file; the lake only ever saw the good
    rows, so without this row it could not print the same denominator the raw page prints.
    """
    conn = a_lake()
    lake_receipts.ingest_receipts(conn, a_mixed_lake_file(tmp_path))

    got = conn.execute(  # type: ignore[attr-defined]
        "SELECT rows, unparsed, first_ts, last_ts FROM receipt_sources"
    ).fetchall()
    assert got == [(3, 1, "2026-12-14T15:44:42Z", "2026-12-14T15:46:42Z")], got


def test_the_lake_fraction_equals_the_raw_files_fraction(tmp_path: Path) -> None:
    """The proof the whole index exists for: two stores, one classifier, the same fraction.

    Every number the raw page prints about this lake is compared, not a sample of them: if these
    ever disagree, the adoption number is a property of which store was asked.
    """
    import adoption  # pyrefly: ignore[missing-import]

    path = a_mixed_lake_file(tmp_path)
    conn = a_lake()
    lake_receipts.ingest_receipts(conn, path)
    raw = adoption.read(path)
    assert raw is not None

    lake_row = the_reports_row(conn)

    assert int(lake_row["rows"]) == raw.rows, lake_row
    assert int(lake_row["rows_stored"]) <= int(lake_row["rows"]), lake_row  # folds, never adds
    assert int(lake_row["sessions"]) == raw.named, lake_row
    assert int(lake_row["denominator"]) == raw.named, lake_row
    assert int(lake_row["guarded_sessions"]) == raw.with_receipt, lake_row
    assert int(lake_row["scoped_sessions"]) == raw.using_scoped, lake_row
    assert int(lake_row["unparsed"]) == raw.unreadable, lake_row
    assert int(lake_row["bytes_measured"]) == raw.bytes_measured, lake_row


def test_a_row_the_guard_wrote_before_the_fields_existed_is_counted_not_assumed(
    tmp_path: Path,
) -> None:
    """`—` and 0 for the two new fields: an old row is measured as absent, never as "printed none".

    This is the shape of the real lake on the day the fields landed, so the page has to be honest
    about it rather than filling the columns in.
    """
    path = tmp_path / "receipts.jsonl"
    path.write_text(json.dumps({**ROW, "lane": "old-lane"}) + "\n", encoding="utf-8")
    conn = a_lake()
    lake_receipts.ingest_receipts(conn, path)

    lake_row = the_reports_row(conn)

    assert lake_row["bytes_measured"] == "0", lake_row
    assert lake_row["classes"] == "—", lake_row
    assert int(lake_row["sessions"]) == 1, lake_row


if __name__ == "__main__":  # pragma: no cover - the module is imported by pytest
    raise SystemExit(pytest.main([__file__]))
