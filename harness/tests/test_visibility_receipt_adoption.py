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
    "trusted",
    "rows",
    "rows_stored",
    "sessions",
    "guarded_sessions",
    "scoped_sessions",
    "denominator",
    "unparsed",
    "bytes_out",
    "bytes_out_null",
    "bytes_out_absent",
    "schemas",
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
    lines = page.splitlines()
    separator = next(i for i, line in enumerate(lines) if line.startswith("| ---"))
    cells = lines[separator + 1]  # the one data row, whatever its first cell holds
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
    # `gate` is the capacity rung's boolean and stays its own field: `gate_target` (a total
    # function of `kit`) was a second name for a fact `kit` already owns, so it is gone.
    assert by_session["a-lane"]["gate"] is None, by_session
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
    assert int(lake_row["bytes_out"]) == raw.bytes_measured, lake_row
    assert int(lake_row["bytes_out_null"]) == raw.bytes_null, lake_row
    assert int(lake_row["bytes_out_absent"]) == raw.bytes_absent, lake_row
    assert lake_row["trusted"] == "yes", lake_row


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

    # The three states are printed apart: this row was written before the field existed, so it is
    # `absent` -- and the page says so instead of a `0` that reads like "measured nothing".
    assert lake_row["bytes_out"] == "0", lake_row
    assert lake_row["bytes_out_null"] == "0", lake_row
    assert lake_row["bytes_out_absent"] == "1", lake_row
    assert lake_row["classes"] == "—", lake_row
    assert lake_row["schemas"] == "none", lake_row
    assert int(lake_row["sessions"]) == 1, lake_row


if __name__ == "__main__":  # pragma: no cover - the module is imported by pytest
    raise SystemExit(pytest.main([__file__]))


# --- the refusal: a number the report knows is wrong is not printed as a number ---------------


def test_a_stale_index_refuses_instead_of_printing_a_smaller_fraction(tmp_path: Path) -> None:
    """The defect this column exists for: 1 session where the raw page prints 88, exit 0.

    A row whose stored `extra` carries no `session` was folded by a lake that predates the verdict.
    Counting those rows as ordinary rows is how this report and `scripts/adoption.py` came to
    disagree silently. One predicate, one column: while the count is non-zero every count prints
    `—`, `trusted` names the number, and `observe report` exits 2.
    """
    from tdt_test_visibility.tablemd import has_refusal

    conn = a_lake()
    lake_receipts.ingest_receipts(conn, a_mixed_lake_file(tmp_path))
    # What an older ingest left: the row exists, its `extra` has no verdict in it.
    conn.execute(  # type: ignore[attr-defined]
        "UPDATE env_snapshots SET extra = json_object('cmd', 'make lanes')"
        " WHERE run_id = (SELECT min(run_id) FROM runs)"
    )

    page = reports.run_report("receipt-adoption", conn=conn)
    row = the_reports_row(conn)

    assert has_refusal(page) is True, page
    assert row["trusted"].startswith("REFUSED: 1 row(s) ingested before the verdict"), row
    assert row["sessions"] == "—" and row["denominator"] == "—", row
    assert row["scoped_sessions"] == "—" and row["guarded_sessions"] == "—", row


def test_an_empty_lake_refuses_rather_than_printing_eight_zeros() -> None:
    """`0|0|0|0|0|0|0|0` was the page for a lake that had read nothing at all.

    Not measured is `—`. The report says so itself, and this is the test that holds it to that.
    """
    from tdt_test_visibility.tablemd import has_refusal

    conn = a_lake()
    page = reports.run_report("receipt-adoption", conn=conn)
    row = the_reports_row(conn)

    assert has_refusal(page) is True, page
    assert row["trusted"].startswith("REFUSED: no receipt rows read"), row
    for column in ("rows", "rows_stored", "sessions", "denominator", "unparsed", "bytes_out"):
        assert row[column] == "—", (column, row)


def test_the_observer_exits_two_on_a_refused_page_and_zero_on_a_trusted_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The exit code is the half that makes a refusal a refusal: a caller reads it, not the `—`.

    Both directions, through the CLI `make visibility-report` runs: a lake whose rows predate the
    verdict exits 2, the same lake re-ingested clean exits 0. A test that only asserted 0 would
    pass on a CLI that never refused anything.
    """
    from tdt_test_visibility import cli
    from tdt_test_visibility import lake as lake_mod

    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path))
    conn = lake_mod.connect()  # writable: creates the lake file under this VISIBILITY_HOME
    lake_receipts.ingest_receipts(conn, a_mixed_lake_file(tmp_path))
    conn.close()

    assert cli.main(["report", "receipt-adoption"]) == 0

    stale = lake_mod.connect()
    stale.execute(  # type: ignore[attr-defined]
        "UPDATE env_snapshots SET extra = json_object('cmd', 'make lanes')"
        " WHERE run_id = (SELECT min(run_id) FROM runs)"
    )
    stale.close()

    assert cli.main(["report", "receipt-adoption"]) == 2


def test_a_fresh_clone_refuses_by_name_instead_of_printing_no_lake_data_yet(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No lake file at all is a fresh clone, and a fresh clone has measured nothing -- exit 2.

    ``no lake data yet`` was the page for this, exit 0: routine for an ad-hoc lookup, wrong for a
    report whose whole question is all-time. The refusal names the path it looked for.
    """
    from tdt_test_visibility import cli

    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "nothing-here"))

    assert cli.main(["report", "receipt-adoption"]) == 2


def test_a_schema_version_this_reader_has_never_seen_is_recorded_not_pooled(
    tmp_path: Path,
) -> None:
    """`schema: 99` and a row with no `schema` both arrive; the page prints both, by name.

    The lake holds 57 `schema: 3` rows and 85 with none, and they populate denominators under
    branch-shaped session names. Recording the version is the minimum: an unknown one is visible in
    `schemas` instead of being indistinguishable from a row this reader understands.
    """
    path = tmp_path / "receipts.jsonl"
    rows = [
        {**ROW, "lane": "known", "schema": 2},
        {**ROW, "lane": "future", "schema": 99},
        {**ROW, "lane": "ancient"},  # no `schema` at all
    ]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    conn = a_lake()
    lake_receipts.ingest_receipts(conn, path)

    stored = [
        json.loads(one[0])["schema_version"]
        for one in conn.execute("SELECT extra FROM env_snapshots").fetchall()  # type: ignore[attr-defined]
    ]
    assert sorted(str(v) for v in stored) == ["2", "99", "None"], stored
    assert the_reports_row(conn)["schemas"] == "2, 99, none", the_reports_row(conn)


def test_the_gate_rung_keeps_its_own_boolean_and_kit_keeps_its_own_answer(tmp_path: Path) -> None:
    """The 8 rows the gate rung touched all have `kit: null`; `gate` must survive ingest.

    `gate_target = kit or "manual"` called those eight "manual", which is the wrong question and a
    second name for what `kit` already says. `gate` is stored as the boolean it is.
    """
    path = tmp_path / "receipts.jsonl"
    path.write_text(
        json.dumps({**ROW, "lane": "gate-lane", "gate": True, "kit": None}) + "\n", encoding="utf-8"
    )
    conn = a_lake()
    lake_receipts.ingest_receipts(conn, path)

    stored = json.loads(
        conn.execute("SELECT extra FROM env_snapshots").fetchone()[0]  # type: ignore[attr-defined]
    )
    assert stored["gate"] is True, stored
    assert stored["kit_corroborated"] is None, stored
    assert "gate_target" not in stored, stored


# --- the retention rule: a prune may never shrink the adoption denominator ---------------------


def a_lake_file_of(n: int, tmp_path: Path) -> Path:
    """`n` distinct receipts: one lane each, so the session count is the row count."""
    path = tmp_path / "receipts.jsonl"
    path.write_text(
        "".join(
            json.dumps(
                {
                    **ROW,
                    "ts": f"2026-12-14T15:{i // 60:02d}:{i % 60:02d}Z",
                    "lane": f"lane-{i:03d}",
                    "cmd": "uv run pytest harness/tests -q",
                }
            )
            + "\n"
            for i in range(n)
        ),
        encoding="utf-8",
    )
    return path


def test_pruning_the_lake_keeps_the_receipts_the_all_time_fraction_divides_by(
    tmp_path: Path,
) -> None:
    """994 receipts in, `prune_lake(keep_runs=200)` run, 994 still there.

    Measured 16 Dec: `observe ingest` pruned 794 of 994 receipt rows and the report's denominator
    fell from 89 sessions to 34 with exit 0 while the append-only JSONL still held all 89. Retention
    bounds what a run *wrote* (hundreds of rows and megabytes of log per suite run); a receipt is
    ~600 bytes and the index of a record nobody prunes.
    """
    from tdt_test_visibility import lake as lake_mod

    conn = a_lake()
    lake_receipts.ingest_receipts(conn, a_lake_file_of(260, tmp_path))  # over the 200-run floor

    pruned = lake_mod.prune_lake(conn)

    stored = conn.execute("SELECT count(*) FROM runs WHERE stage = 'receipt'").fetchone()[0]  # type: ignore[attr-defined]
    assert pruned == 0, "a prune took receipt rows: they are the index of an append-only record"
    assert stored == 260, stored
    assert the_reports_row(conn)["trusted"] == "yes", the_reports_row(conn)
    assert the_reports_row(conn)["sessions"] == "260", the_reports_row(conn)


def test_rows_lost_from_the_lake_after_ingest_refuse_by_name(tmp_path: Path) -> None:
    """The defence behind that policy: if receipt rows *do* go, the page refuses and says how many.

    Deliberately deleting rows is the only way to exercise it once `prune_lake` leaves receipts
    alone -- which is the point: the check has to be there for the day the policy changes, not only
    for the day it was wrong.
    """
    from tdt_test_visibility.tablemd import has_refusal

    conn = a_lake()
    lake_receipts.ingest_receipts(conn, a_lake_file_of(40, tmp_path))
    conn.execute(  # type: ignore[attr-defined]
        "DELETE FROM runs WHERE run_id IN (SELECT run_id FROM runs LIMIT 15)"
    )

    page = reports.run_report("receipt-adoption", conn=conn)
    row = the_reports_row(conn)

    assert has_refusal(page) is True, page
    assert row["trusted"].startswith("REFUSED: 15 indexed row(s) are gone from the lake"), row
    assert row["sessions"] == "—" and row["denominator"] == "—", row
