"""Seeded-lake falsifiers for the product-runtime reports and span ingest.

The product reports answer a different question from the test reports: what a
*reader* waits for. A seeded lake proves the two claims that matter — a route
that got slower than its own prior window ranks above a fast one, and a route
that issues one query per row it returns is named as an N+1 — plus the two
honest empty states (insufficient history, nothing ingested at all).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import duckdb
import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOL_DIR = ROOT / "harness" / "bin"
sys.path.insert(0, str(TOOL_DIR))

from tdt_test_visibility import lake, reports  # noqa: E402

# Shared lake seeding, loaded by path (see test_visibility_reports.py): the
# schema comes from lake.ensure_schema, never a hand-copied DDL.
_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_row = _seedutil.insert_row
seed_conn = _seedutil.seed_conn

SLOW = "/v1/paper/{edition_id}"
FAST = "/healthz"
RARE = "/v1/editions/{edition_id}/cuts"
N_PLUS_ONE = "/v1/notebooks/{notebook_id}"


def _request(
    conn,
    route: str,
    *,
    at: int,
    duration_ms: float,
    query_count: int = 1,
    rows_returned: int = 1,
    response_bytes: int = 100,
    method: str = "GET",
    status: int = 200,
) -> None:
    insert_row(
        conn,
        "product_spans",
        span_id=f"{route}-{at}",
        method=method,
        route=route,
        status=status,
        duration_ms=duration_ms,
        query_count=query_count,
        rows_returned=rows_returned,
        response_bytes=response_bytes,
        ended_unix_ms=at,
    )


def _table_rows(markdown: str) -> list[list[str]]:
    """Body rows of the rendered table, cells split and unescaped."""
    rows = []
    for line in markdown.splitlines():
        if not line.startswith("|") or line.startswith("| ---"):
            continue
        cells = [cell.strip().replace("\\|", "|") for cell in line.strip("|").split("|")]
        rows.append(cells)
    return rows[1:]  # the first row is the header


def _by_route(markdown: str) -> dict[str, list[str]]:
    return {row[0]: row for row in _table_rows(markdown)}


@pytest.fixture()
def window_conn(tmp_path: Path):
    """Two routes with 4 recent + 4 prior requests, plus one seen twice only.

    Recent p95 beats each route's own prior p95; the slow route's prior p95 is
    an order of magnitude lower than its recent one, which is what "my change
    made it worse" looks like in the lake.
    """
    conn = seed_conn(tmp_path / "product.duckdb")
    for offset, duration in enumerate((100, 110, 120, 130)):  # prior window
        _request(conn, SLOW, at=1_000 + offset, duration_ms=duration)
        _request(conn, FAST, at=1_000 + offset, duration_ms=40 + 4 * offset)  # steady
    for offset, duration in enumerate((300, 400, 500, 600)):  # recent window
        _request(conn, SLOW, at=2_000 + offset, duration_ms=duration)
        _request(conn, FAST, at=2_000 + offset, duration_ms=40 + 4 * offset)  # steady
    _request(conn, RARE, at=2_500, duration_ms=5)
    _request(conn, RARE, at=2_501, duration_ms=6)
    yield conn
    conn.close()


def test_product_latency_ranks_worst_route_and_compares_windows(window_conn) -> None:
    md = reports.run_report("product-latency", conn=window_conn, params={"runs_window": 4})
    by_route = _by_route(md)
    assert list(by_route) == [SLOW, FAST, RARE], "worst p95 first"
    slow = by_route[SLOW]
    assert slow[2] == "4"  # requests in the window
    assert slow[4] == "585"  # p95 of 300..600
    assert slow[7] == "4" and slow[8] == "128.5"  # prior requests / prior p95
    assert slow[9] == "4.55"  # 585 / 128.5: the drift a reader feels
    fast = by_route[FAST]
    assert fast[4] == "51.4" and fast[9] == "1"  # unchanged: ratio 1, not \"worse\"


def test_product_latency_names_insufficient_history(window_conn) -> None:
    """A route seen only in the window has no prior p95: say so, keep the row."""
    md = reports.run_report("product-latency", conn=window_conn, params={"runs_window": 4})
    rare = _by_route(md)[RARE]
    assert rare[2] == "2"
    assert rare[7] == "0"  # prior requests
    assert rare[8] == "" and rare[9] == ""  # no invented comparison
    assert "insufficient history" in md


def test_product_latency_empty_lake_says_why(tmp_path: Path) -> None:
    conn = seed_conn(tmp_path / "empty.duckdb")
    try:
        md = reports.run_report("product-latency", conn=conn)
    finally:
        conn.close()
    assert "0 rows matched" in md or "no lake" in md.lower()
    assert "TDT_PERFORMANCE_DIR" in md  # names the switch, not just "no data"


@pytest.fixture()
def n_plus_one_conn(tmp_path: Path):
    conn = seed_conn(tmp_path / "nplus1.duckdb")
    for offset in range(5):  # one query per row returned: the N+1 shape
        _request(
            conn,
            N_PLUS_ONE,
            at=5_000 + offset,
            duration_ms=120.0 + offset,
            query_count=30,
            rows_returned=30,
        )
    for offset in range(5):  # cheap route: no queries at all
        _request(conn, FAST, at=6_000 + offset, duration_ms=0.4, query_count=0, rows_returned=0)
    for offset in range(5):  # one query for 40 rows: the healthy shape
        _request(
            conn,
            SLOW,
            at=7_000 + offset,
            duration_ms=25.0,
            query_count=1,
            rows_returned=40,
            response_bytes=9000,
        )
    _request(conn, RARE, at=8_000, duration_ms=900.0, query_count=50, rows_returned=50)
    yield conn
    conn.close()


def test_n_plus_one_names_the_route_and_its_ratio(n_plus_one_conn) -> None:
    md = reports.run_report("n-plus-one", conn=n_plus_one_conn)
    by_route = _by_route(md)
    assert list(by_route) == [N_PLUS_ONE], "only the route over the threshold"
    row = by_route[N_PLUS_ONE]
    assert row[2] == "5"  # requests
    assert row[3] == "30"  # queries per request
    assert row[5] == "30"  # rows per request
    assert row[6] == "1"  # one round trip per row: the N+1 shape
    assert "queries per request" in md
    assert "insufficient history" in md  # the once-seen route is not flagged


def test_n_plus_one_empty_lake_says_why(tmp_path: Path) -> None:
    conn = seed_conn(tmp_path / "empty.duckdb")
    try:
        md = reports.run_report("n-plus-one", conn=conn)
    finally:
        conn.close()
    assert "TDT_PERFORMANCE_DIR" in md


def test_product_reports_are_registered() -> None:
    listed = reports.list_reports()
    assert "product-latency" in listed and "n-plus-one" in listed


def test_sync_spans_copies_product_spans_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """`observe ingest` must pick request spans up, incrementally, by name."""
    monkeypatch.setenv("TDT_VISIBILITY_HOME", str(tmp_path / "runs"))
    perf = tmp_path / "perf"
    perf.mkdir()
    source_path = perf / "a000000000000001.duckdb"
    source = duckdb.connect(str(source_path))
    # External perf span file (the recorder's own format), not lake seeding:
    # the projection by column name is what this test proves.
    source.execute(
        "CREATE TABLE product_spans (span_id VARCHAR, method VARCHAR, route VARCHAR,"
        " status INTEGER, duration_ms DOUBLE, query_count BIGINT, rows_returned BIGINT,"
        " response_bytes BIGINT, ended_unix_ms BIGINT, PRIMARY KEY (span_id, ended_unix_ms))"
    )
    source.executemany(
        "INSERT INTO product_spans VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            ("a1", "GET", FAST, 200, 1.5, 1, 0, 12, 1000),
            ("a2", "GET", N_PLUS_ONE, 500, 40.0, 30, 0, 0, 2000),
        ],
    )
    source.close()

    conn = lake.connect()
    try:
        assert lake.sync_spans(conn, perf) == 2
        assert lake.sync_spans(conn, perf) == 0  # idempotent
        rows = conn.execute(
            "SELECT span_id, route, status, duration_ms, query_count FROM product_spans"
            " ORDER BY ended_unix_ms"
        ).fetchall()
        assert rows == [("a1", FAST, 200, 1.5, 1), ("a2", N_PLUS_ONE, 500, 40.0, 30)]
        source = duckdb.connect(str(source_path))
        source.execute(
            "INSERT INTO product_spans VALUES ('a3', 'POST', ?, 201, 2.5, 2, 3, 40, 3000)",
            [SLOW],
        )
        source.close()
        assert lake.sync_spans(conn, perf) == 1  # watermark, not a full re-copy
        index = lake._load_ingest_index()
        assert index["_product_spans_max_ended_unix_ms"] == 3000
    finally:
        conn.close()
