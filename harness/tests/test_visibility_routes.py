"""Falsifiers for the two report halves joined: product traffic x test evidence.

`product_spans` knows which route is slow or spends a query per row; the
coverage tables know which test touched which source file. Neither knows the
route -> module key, so `route-risk` is only honest if that key is *derived from
the app* and the report is honest about the three states it can see: covered,
no test, and no mapping (a renamed route is not an untested one).

The seeded lake below holds one slow + N+1 + uncovered route, one fast route
with two covering tests (one failing), a route that owns no mapping, and a
mapped route that never received traffic. Each of those is a distinct claim.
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

from tdt_test_visibility import lake, reports, route_map  # noqa: E402

# Shared lake seeding, loaded by path (see test_visibility_product.py): the
# schema comes from lake.ensure_schema, never a hand-copied DDL.
_seed_spec = importlib.util.spec_from_file_location("seedutil", HERE / "seedutil.py")
assert _seed_spec is not None and _seed_spec.loader is not None
_seedutil = importlib.util.module_from_spec(_seed_spec)
_seed_spec.loader.exec_module(_seedutil)
insert_row = _seedutil.insert_row
insert_result = _seedutil.insert_result
insert_run = _seedutil.insert_run
seed_conn = _seedutil.seed_conn

SLOW = "/v1/paper/{edition_id}"
BLIND = "/v1/desks/{desk_id}"
UNMAPPED = "/v1/legacy/{thing}"
FAST = "/v1/me"
NEVER_REQUESTED = "/v1/ghost"

SLOW_MODULE = "backend/app/api/v1/paper.py"
DESK_MODULE = "backend/app/api/v1/desks.py"
FAST_MODULE = "backend/app/api/v1/account.py"

THIS_FILE = "harness/tests/test_visibility_routes.py"


def _request(
    conn,
    route: str,
    *,
    at: int,
    duration_ms: float,
    query_count: int = 1,
    rows_returned: int = 1,
    method: str = "GET",
) -> None:
    insert_row(
        conn,
        "product_spans",
        span_id=f"{route}-{method}-{at}",
        method=method,
        route=route,
        status=200,
        duration_ms=duration_ms,
        query_count=query_count,
        rows_returned=rows_returned,
        response_bytes=100,
        ended_unix_ms=at,
    )


def _owner(conn, route: str, source_file: str, method: str = "GET") -> None:
    insert_row(conn, "route_owners", route=route, method=method, source_file=source_file)


def _table_rows(markdown: str) -> list[list[str]]:
    """Body rows of the rendered table, cells split and unescaped."""
    rows = []
    for line in markdown.splitlines():
        if not line.startswith("|") or line.startswith("| ---"):
            continue
        cells = [cell.strip().replace("\\|", "|") for cell in line.strip("|").split("|")]
        rows.append(cells)
    return rows[1:]  # the first row is the header


@pytest.fixture()
def lake_conn(tmp_path: Path):
    """One slow N+1 uncovered route, one fast covered route, and the edges."""
    conn = seed_conn(tmp_path / "routes.duckdb")
    insert_run(conn, run_id="run-1", started_at="2026-01-01 10:00:00", verdict="red", failed=1)
    # Slow, one query per row, its handler module has no covering test at all.
    for offset, duration in enumerate((300.0, 400.0, 500.0)):
        _request(
            conn, SLOW, at=1_000 + offset, duration_ms=duration, query_count=12, rows_returned=10
        )
    # Fast and covered by two tests, one of which failed in the newest run.
    for offset in range(4):
        _request(conn, FAST, at=2_000 + offset, duration_ms=20.0)
    for nodeid, ranges in (("t_fast_a", [10, 20]), ("t_fast_b", [10, 15])):
        insert_row(
            conn,
            "test_coverage",
            run_id="run-1",
            nodeid=nodeid,
            source_file=FAST_MODULE,
            line_ranges=ranges,
            runner="pytest",
        )
        insert_result(
            conn,
            run_id="run-1",
            nodeid=nodeid,
            file="backend/tests/test_account.py",
            outcome="failed" if nodeid == "t_fast_b" else "passed",
        )
    # Fast but unwatched: the module behind three routes has no covering test.
    _request(conn, BLIND, at=3_000, duration_ms=60.0)
    _request(conn, BLIND, at=3_001, duration_ms=60.0)
    for route, method in (
        (BLIND, "GET"),
        ("/v1/desks", "POST"),
        ("/v1/desks/{desk_id}/items", "GET"),
    ):
        _owner(conn, route, DESK_MODULE, method)
    _owner(conn, SLOW, SLOW_MODULE)
    _owner(conn, FAST, FAST_MODULE)
    # Mapped but never requested: route owners exist, product never saw it.
    _owner(conn, NEVER_REQUESTED, DESK_MODULE)
    # Traffic from a route the current app no longer declares (renamed route).
    _request(conn, UNMAPPED, at=4_000, duration_ms=40.0)
    yield conn
    conn.close()


def _risk_rows(markdown: str) -> dict[str, list[str]]:
    return {row[0]: row for row in _table_rows(markdown)}


def test_route_risk_ranks_slow_uncovered_route_first(lake_conn) -> None:
    md = reports.run_report("route-risk", conn=lake_conn)
    by_route = _risk_rows(md)
    assert list(by_route) == [SLOW, BLIND, UNMAPPED, FAST], (
        "slow+uncovered first, then the fast-but-blind route, then the unmapped "
        "one, then the covered route"
    )
    slow = by_route[SLOW]
    assert slow[2] == "slow,n-plus-one,uncovered"  # risk codes, not prose
    assert slow[3] == "490" and slow[4] == "3"  # p95_ms / requests
    assert slow[5] == "12" and slow[6] == "1.2"  # queries per request / per row
    assert slow[7] == "0" and slow[8] == "0"  # covered_lines / tests_touching
    assert slow[10] == SLOW_MODULE  # the handler module, derived at ingest


def test_route_risk_shows_the_test_side_of_a_covered_route(lake_conn) -> None:
    md = reports.run_report("route-risk", conn=lake_conn)
    fast = _risk_rows(md)[FAST]
    assert fast[2] == "ok"
    assert fast[7] == "11"  # lines 10..20, overlapping ranges counted once
    assert fast[8] == "2"  # two nodeids touch the module
    assert fast[9] == "1"  # one of them failed in the newest run
    assert fast[10] == FAST_MODULE


def test_route_risk_never_invents_coverage_for_an_unmapped_route(lake_conn) -> None:
    """A route missing from route_owners is unknown, never 'uncovered'."""
    md = reports.run_report("route-risk", conn=lake_conn)
    unmapped = _risk_rows(md)[UNMAPPED]
    assert unmapped[2] == "unmapped"
    assert unmapped[7] == "" and unmapped[8] == ""  # no invented zero
    assert unmapped[10] == ""


def test_route_risk_omits_routes_without_product_spans(lake_conn) -> None:
    """This report is about observed traffic; a never-requested route is absent."""
    md = reports.run_report("route-risk", conn=lake_conn)
    assert NEVER_REQUESTED not in md


def test_route_risk_empty_lake_names_the_telemetry_switch(tmp_path: Path) -> None:
    conn = seed_conn(tmp_path / "empty.duckdb")
    try:
        md = reports.run_report("route-risk", conn=conn)
    finally:
        conn.close()
    assert "0 rows matched" in md
    assert "TDT_PERFORMANCE_DIR" in md  # empty means not measured, never "safe"


def test_blind_spots_ranks_modules_by_routes_they_own(lake_conn) -> None:
    md = reports.run_report("blind-spots", conn=lake_conn)
    rows = _table_rows(md)
    assert [row[0] for row in rows] == [DESK_MODULE, SLOW_MODULE]
    desk = rows[0]
    assert desk[1] == "4"  # four route/method pairs, only one ever requested
    assert desk[2] == "2" and desk[3] == "60"  # requests / worst p95 from spans
    assert rows[1][1] == "1" and rows[1][3] == "490"
    assert FAST_MODULE not in md  # covered: not a blind spot


def test_blind_spots_empty_when_every_module_has_a_test(tmp_path: Path) -> None:
    conn = seed_conn(tmp_path / "covered.duckdb")
    try:
        _owner(conn, "/v1/me", FAST_MODULE)
        insert_row(
            conn,
            "test_coverage",
            run_id="run-1",
            nodeid="t_fast",
            source_file=FAST_MODULE,
            line_ranges=[1, 5],
            runner="pytest",
        )
        md = reports.run_report("blind-spots", conn=conn)
    finally:
        conn.close()
    assert "0 rows matched" in md
    assert reports.EMPTY_NOTES["blind-spots"] in md, "the empty page says what empty means"


def test_owners_derives_the_map_from_the_app_passed_in() -> None:
    """The mapping comes from the app object, not a table of strings."""
    from fastapi import APIRouter, FastAPI

    router = APIRouter(prefix="/v1/derived")

    @router.get("/{item_id}")
    def read_item(item_id: str) -> dict[str, str]:
        return {"id": item_id}

    @router.post("")
    def create_item() -> dict[str, str]:
        return {}

    app = FastAPI()
    app.include_router(router)

    assert sorted(route_map.owners(app, ROOT)) == [
        ("/v1/derived", "POST", THIS_FILE),
        ("/v1/derived/{item_id}", "GET", THIS_FILE),
    ]


def test_owners_keeps_one_row_per_route_and_method() -> None:
    """A path declared twice must not violate route_owners' primary key."""
    from fastapi import APIRouter, FastAPI

    first = APIRouter(prefix="/v1/dup")
    second = APIRouter(prefix="/v1/dup")

    @first.get("/thing")
    def read_thing_from_first() -> dict[str, str]:
        return {}

    @second.get("/thing")
    def read_thing_from_second() -> dict[str, str]:
        return {}

    app = FastAPI()
    app.include_router(first)
    app.include_router(second)
    assert route_map.owners(app, ROOT) == [("/v1/dup/thing", "GET", THIS_FILE)]


def test_owners_maps_every_route_of_the_real_app_to_a_source_file() -> None:
    """A FastAPI upgrade that breaks the walk fails here, not silently at ingest."""
    app = route_map.load_app(ROOT)
    owners = route_map.owners(app, ROOT)
    assert ("/healthz", "GET", "backend/app/main.py") in owners
    assert len(owners) >= 80, "the real app has ~100 route/method pairs"
    missing = sorted({source for _, _, source in owners if not (ROOT / source).is_file()})
    assert missing == []
    assert {source for _, _, source in owners} <= {
        source for _, _, source in owners if source.startswith("backend/")
    }  # every endpoint module lives under backend/, where coverage lives


def test_load_app_survives_the_tools_own_tdt_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`observe ingest` runs with `VISIBILITY_HOME` and the tool's own `TDT_*` names set."""
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "vis"))
    monkeypatch.setenv("TDT_TOOL_ONLY_TYPO", "1")
    app = route_map.load_app(ROOT)
    assert ("/healthz", "GET", "backend/app/main.py") in route_map.owners(app, ROOT)


def test_load_app_never_touches_the_operators_telemetry(monkeypatch, tmp_path: Path) -> None:
    """`observe ingest` usually runs with TDT_PERFORMANCE_DIR set; a report helper
    that builds the app must not attach the request recorder or create a file."""
    perf = tmp_path / "perf"
    monkeypatch.setenv("TDT_PERFORMANCE_DIR", str(perf))
    app = route_map.load_app(ROOT)
    names = [getattr(entry.cls, "__name__", "") for entry in app.user_middleware]
    assert not any("HttpSpan" in name for name in names)
    assert not perf.exists()


def test_refresh_replaces_stale_rows_and_keeps_them_when_empty(tmp_path: Path) -> None:
    from fastapi import FastAPI

    conn = seed_conn(tmp_path / "refresh.duckdb")
    try:
        _owner(conn, "/stale", "backend/app/api/v1/gone.py")
        route_map.refresh(conn, ROOT, app=FastAPI())  # nothing to derive
        kept = conn.execute("SELECT route, source_file FROM route_owners").fetchall()
        assert kept == [("/stale", "backend/app/api/v1/gone.py")], (
            "a broken derivation must not wipe the map into 'everything untested'"
        )
        route_map.refresh(conn, ROOT, app=route_map.load_app(ROOT))
        rows = conn.execute("SELECT count(*) FROM route_owners WHERE route = '/stale'").fetchone()
        assert rows[0] == 0, "a real derivation replaces the map wholesale"
        assert conn.execute("SELECT count(*) FROM route_owners").fetchone()[0] >= 80
    finally:
        conn.close()


def test_route_risk_calls_absent_coverage_unknown_not_uncovered(tmp_path: Path) -> None:
    """No coverage ingested anywhere: blank, never 'uncovered' (not measured)."""
    conn = seed_conn(tmp_path / "no-coverage.duckdb")
    try:
        _request(conn, "/v1/me", at=1_000, duration_ms=500.0)
        _owner(conn, "/v1/me", FAST_MODULE)
        md = reports.run_report("route-risk", conn=conn)
        row = _risk_rows(md)["/v1/me"]
    finally:
        conn.close()
    assert row[2] == "slow,no-coverage"
    assert row[7] == "" and row[8] == "" and row[9] == ""
    assert "no coverage" in md


def test_blind_spots_needs_coverage_in_the_lake_to_name_a_blind_spot(tmp_path: Path) -> None:
    """A lake with no coverage rows cannot tell 'untested' from 'not collected'."""
    conn = seed_conn(tmp_path / "no-coverage.duckdb")
    try:
        _owner(conn, "/v1/me", FAST_MODULE)
        md = reports.run_report("blind-spots", conn=conn)
    finally:
        conn.close()
    assert "0 rows matched" in md
    assert FAST_MODULE not in md


def test_route_reports_are_registered() -> None:
    assert {"route-risk", "blind-spots"} <= set(reports.REPORTS)
    listing = reports.list_reports()
    assert "route-risk" in listing and "blind-spots" in listing


def test_route_map_refreshes_only_when_the_lake_has_product_spans(
    lake_conn, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The app import belongs to the product-telemetry path, not every ingest."""
    calls: list[int] = []
    monkeypatch.setattr(
        route_map, "refresh", lambda conn, repo_root=None: calls.append(id(conn)) or 1
    )
    route_map.refresh_if_observed(lake_conn)
    assert len(calls) == 1, "product spans present: the map is refreshed"

    calls.clear()
    off = seed_conn(tmp_path / "telemetry-off.duckdb")
    monkeypatch.setenv("VISIBILITY_HOME", str(tmp_path / "runs"))
    perf = tmp_path / "perf"
    perf.mkdir()
    try:
        route_map.refresh_if_observed(off)  # no spans: nothing to explain
        segment = duckdb.connect(str(perf / "a000000000000001.duckdb"))
        segment.execute(
            "CREATE TABLE spans (job_id VARCHAR, stage VARCHAR, duration_ms BIGINT,"
            " outcome VARCHAR, source_id VARCHAR, ended_unix_ms BIGINT)"
        )
        segment.execute("INSERT INTO spans VALUES ('1', 'compose', 10, 'ok', NULL, 1000)")
        segment.close()
        lake.sync_spans(off, perf)  # job spans only, no request ever recorded
    finally:
        off.close()
    assert calls == []


def test_a_broken_route_map_never_fails_the_ingest(
    lake_conn, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def explode(conn, repo_root=None):
        raise RuntimeError("app import failed")

    monkeypatch.setattr(lake.route_map, "refresh", explode)
    route_map.refresh_if_observed(lake_conn)  # must not raise
    err = capsys.readouterr().err
    assert "route map skipped: RuntimeError" in err
    assert "app import failed" not in err  # a settings error can echo env values
