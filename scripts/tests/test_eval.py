"""Falsifiers for `make eval`: the registry, the readers, the scorecard and the raw-sample JSON.

Fixtures live in temp dirs: a synthetic bench JSON and, where a real query is needed, one real
DuckDB telemetry segment. The tests prove the table is derived from raw samples, that warm-build
is the job's measured wall (never a sum of p50s), that every registry row is measured or says
NOT MEASURED with a reason, and that the ladder / share / status arithmetic is honest.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "probes"))

import eval as eval_cli  # noqa: E402  # pyrefly: ignore[missing-import]
import eval_sources  # noqa: E402  # pyrefly: ignore[missing-import]

POOL = "a" * 64
FAMILIES = (
    "compose.facts",
    "compose.editorial",
    "compose.templates",
    "compose.arrangements",
    "compose.crowns",
    "compose.axes_trials",
    "compose.settle_pinned",
    "compose.critic",
)


def bench_doc() -> dict:
    medians = {
        "compose.facts": 300.0,
        "compose.editorial": 150.0,
        "compose.templates": 1500.0,
        "compose.arrangements": 450.0,
        "compose.crowns": 150.0,
        "compose.axes_trials": 300.0,
        "compose.settle_pinned": 300.0,
        "compose.critic": 450.0,
    }
    compose = [1000.0, 2000.0, 3000.0, 4000.0, 5000.0]
    issues = [
        {"compose_ms": ms, "stage_ms": {stage: med for stage, med in medians.items()}}
        for ms in compose
    ]
    return {
        "schema": "tdt.bench.v2",
        "label": "test",
        "commit": "c" * 40,
        "n": 5,
        "compose_ms": compose,
        "compose_p50_ms": 3000.0,
        "families": {
            stage: {
                "measured": True,
                "n": 5,
                "median_ms": med,
                "share_pct": round(100.0 * med / 3000.0, 1),
            }
            for stage, med in medians.items()
        },
        "issues": issues,
        "pool_sha": POOL,
        "pool": {"sources": 16, "items": 726},
        "profile": "laptop-shared",
        "workers": 2,
        "cores": 18,
        "warmup": 0,
    }


def span(job: str, stage: str, ms: float, *, source: str | None = None, outcome: str = "ok") -> dict:
    return {
        "job_id": job,
        "stage": stage,
        "duration_ms": ms,
        "outcome": outcome,
        "source_id": source,
        "ended_unix_ms": 1,
    }


def write_json(path: Path, doc: dict) -> Path:
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def test_registry_rows_have_known_sources_and_a_parent_that_exists() -> None:
    registry = eval_sources.load_registry()
    rows = registry["row"]
    kinds = {"journey", "stage", "family", "source"}
    sources = {
        "bench",
        "bench_family",
        "span_job",
        "span_job_first",
        "span_stage",
        "span_source",
        "source_rows",
        "product_span",
    }
    ids = {row["id"] for row in rows}
    for row in rows:
        assert row["kind"] in kinds, row["id"]
        assert row["source"] in sources, row["id"]
        assert row["parent"] == "" or row["parent"] in ids, row["id"]
        if row["kind"] == "family":
            assert row["parent"] == "compose"
    by_id = {row["id"]: row for row in rows}
    for journey in ("warm_build", "compose", "grab", "cold_first", "open_edition"):
        assert journey in by_id
        assert by_id[journey]["kind"] == "journey"
    assert registry["tolerance"]["profiles"]["laptop-shared"] > 1.0
    assert "pool_sha" in registry["tolerance"]["basis"]["laptop-shared"]


def test_every_registry_row_is_measured_or_says_not_measured() -> None:
    registry = eval_sources.load_registry()
    empty_bench = {"n": 0, "compose_p50_ms": None, "compose_ms": [], "families": {}}
    rows = eval_sources.measure(registry["row"], empty_bench, eval_sources.Spans([], []))
    assert len(rows) == len(registry["row"])
    for row in rows:
        if row["measured"]:
            assert row["p50_ms"] is not None
        else:
            assert row["why"], f"{row['id']} is NOT MEASURED with no reason"


def test_bench_rows_carry_raw_samples_and_shares() -> None:
    registry = eval_sources.load_registry()
    bench = bench_doc()
    rows = eval_sources.measure(registry["row"], bench, eval_sources.Spans([], []))
    doc = eval_sources.snapshot(
        rows=rows,
        bench=bench,
        registry=registry,
        pin=None,
        commit="d" * 40,
        command="make eval --json",
    )
    by_id = {row["id"]: row for row in doc["rows"]}
    compose = by_id["compose"]
    assert compose["p50_ms"] == 3000.0
    assert compose["samples_ms"] == [1000.0, 2000.0, 3000.0, 4000.0, 5000.0]
    assert compose["p95_ms"] == 4800.0
    templates = by_id["compose.templates"]
    assert templates["p50_ms"] == 1500.0
    assert templates["share_pct"] == 50.0
    assert templates["samples_ms"] == [1500.0] * 5
    assert doc["journeys"]["compose_p50_ms"] == 3000.0
    assert doc["family_share_pct"]["compose.templates"] == 50.0
    assert doc["tools"]["python"]
    assert doc["machine"]["platform"]
    assert doc["owner"] and doc["why"]


def test_warmup_issues_are_dropped_from_the_raw_samples() -> None:
    bench = bench_doc()
    bench["warmup"] = 1
    warm = {"compose_ms": 99999.0, "stage_ms": {stage: 999.0 for stage in FAMILIES}}
    bench["issues"] = [warm, *bench["issues"]]
    registry = eval_sources.load_registry()
    rows = eval_sources.measure(registry["row"], bench, eval_sources.Spans([], []))
    by_id = {row["id"]: row for row in rows}
    assert by_id["compose.templates"]["samples_ms"] == [1500.0] * 5
    assert by_id["compose"]["samples_ms"] == [1000.0, 2000.0, 3000.0, 4000.0, 5000.0]


def test_warm_build_is_the_measured_job_wall_not_a_sum_of_p50s() -> None:
    registry = eval_sources.load_registry()
    spans = [
        span("1", "job", 320.0),
        span("1", "refresh", 100.0),
        span("1", "compose", 200.0),
        span("1", "persist", 5.0),
        span("1", "fetch", 80.0, source="s1"),
        span("1", "store", 15.0, source="s1"),
        span("1", "fetch", 10.0, source="s2"),
        span("2", "job", 5000.0),
        span("2", "pictures", 100.0),
        span("2", "refresh", 400.0),
        span("2", "compose", 4400.0),
        span("2", "persist", 5.0),
    ]
    view = eval_sources.Spans(spans, [])
    rows = eval_sources.measure(
        registry["row"],
        {"n": 5, "compose_p50_ms": 3000.0, "compose_ms": [], "families": {}},
        view,
    )
    by_id = {row["id"]: row for row in rows}
    assert by_id["warm_build"]["p50_ms"] == 320.0  # job wall, not 100+200+5
    assert by_id["warm_build"]["samples_ms"] == [320.0]
    assert by_id["cold_first"]["p50_ms"] == 5000.0
    assert by_id["grab"]["p50_ms"] == statistics.median([100.0, 400.0])
    assert by_id["grab.fetch"]["p50_ms"] == 45.0
    assert by_id["grab.store"]["p50_ms"] == 15.0
    source_rows = [row for row in rows if row["id"].startswith("source.")]
    assert len(source_rows) == 2
    assert {row["source_id"] for row in source_rows} == {"s1", "s2"}
    assert by_id["open_edition"]["measured"] is False
    assert by_id["open_edition"]["why"]


def test_product_span_measures_open_edition() -> None:
    registry = eval_sources.load_registry()
    product = [
        {
            "method": "GET",
            "route": "/v1/editions/{edition_id}/cuts",
            "status": 200,
            "duration_ms": 120.0,
        },
        {
            "method": "GET",
            "route": "/v1/editions/{edition_id}/cuts",
            "status": 500,
            "duration_ms": 9999.0,
        },
    ]
    rows = eval_sources.measure(
        registry["row"],
        {"n": 5, "compose_p50_ms": 3000.0, "compose_ms": [], "families": {}},
        eval_sources.Spans([], product),
    )
    by_id = {row["id"]: row for row in rows}
    assert by_id["open_edition"]["measured"] is True
    assert by_id["open_edition"]["p50_ms"] == 120.0


def test_read_spans_reads_a_real_duckdb_segment(tmp_path: Path) -> None:
    duckdb = pytest.importorskip("duckdb")
    path = tmp_path / "seg.duckdb"
    con = duckdb.connect(str(path))
    con.execute(
        "CREATE TABLE spans (job_id VARCHAR, stage VARCHAR, duration_ms DOUBLE,"
        " outcome VARCHAR, source_id VARCHAR, ended_unix_ms BIGINT)"
    )
    con.execute(
        "INSERT INTO spans VALUES ('1','compose',1200.0,'ok',NULL,10),"
        " ('1','fetch',300.0,'ok','s1',11)"
    )
    con.execute(
        "CREATE TABLE product_spans (span_id VARCHAR, method VARCHAR, route VARCHAR,"
        " status INTEGER, duration_ms DOUBLE, query_count BIGINT, rows_returned BIGINT,"
        " response_bytes BIGINT, ended_unix_ms BIGINT)"
    )
    con.execute(
        "INSERT INTO product_spans VALUES ('p1','GET','/v1/editions/{edition_id}/cuts',"
        " 200, 42.0, 1, 1, 10, 12)"
    )
    con.close()
    spans = eval_sources.read_spans(tmp_path)
    assert {(row["job_id"], row["stage"]) for row in spans} == {("1", "compose"), ("1", "fetch")}
    product = eval_sources.read_product_spans(tmp_path)
    assert product == [
        {
            "method": "GET",
            "route": "/v1/editions/{edition_id}/cuts",
            "status": 200,
            "duration_ms": 42.0,
        }
    ]


def test_median_interval_and_outliers_are_honest() -> None:
    five = [10.0, 20.0, 30.0, 40.0, 50.0]
    assert eval_sources._median_ci95(five) == [10.0, 50.0]
    ten = [float(v) for v in range(1, 11)]
    assert eval_sources._median_ci95(ten) == [3.0, 8.0]
    assert eval_sources._outliers(five) == []
    flagged = [10.0, 11.0, 12.0, 13.0, 1000.0]
    assert eval_sources._outliers(flagged) == [1000.0]


def test_status_says_not_significant_when_the_interval_straddles_the_baseline() -> None:
    row = {
        "id": "compose",
        "label": "compose",
        "kind": "journey",
        "parent": "",
        "pin": "compose_p50_ms",
        "stage": "",
        "n": 5,
        "p50_ms": 95.0,
        "p95_ms": 110.0,
        "median_ci95_ms": [80.0, 110.0],
        "samples_ms": [80.0, 90.0, 95.0, 100.0, 110.0],
        "measured": True,
        "why": "",
    }
    pin = {"journeys": {"compose_p50_ms": 100.0}, "family_share_pct": {}}
    scored = eval_sources.share_and_status([row], pin, 1.5)
    assert scored[0]["status"] == "not significant"
    assert scored[0]["share_pct"] == 100.0
    assert scored[0]["x_baseline"] == 0.95
    assert scored[0]["x_10x"] == 9.5


def test_cli_json_prints_the_raw_snapshot_and_record_writes_eval_json(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    bench_path = write_json(tmp_path / "bench.json", bench_doc())
    eval_path = tmp_path / "eval.json"
    monkeypatch.setattr(eval_sources, "EVAL_JSON", eval_path)
    monkeypatch.setattr(eval_sources, "PIN_JSON", tmp_path / "missing_pin.json")
    argv = [
        "--bench-json",
        str(bench_path),
        "--perf-dir",
        str(tmp_path / "no-perf"),
        "--json",
    ]
    assert eval_cli.main(argv) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["schema"] == "tdt.eval.v1"
    assert doc["journeys"]["compose_p50_ms"] == 3000.0
    rows = {row["id"]: row for row in doc["rows"]}
    assert rows["compose"]["samples_ms"] == [1000.0, 2000.0, 3000.0, 4000.0, 5000.0]
    assert rows["cold_first"]["status"] == "NOT MEASURED"

    assert eval_cli.main([*argv[:-1], "--record"]) == 0
    capsys.readouterr()
    recorded = json.loads(eval_path.read_text(encoding="utf-8"))
    assert recorded["journeys"]["compose_p50_ms"] == 3000.0
    assert recorded["family_share_pct"]["compose.templates"] == 50.0
    assert recorded["tolerance_basis"]


def test_cli_fast_cannot_be_recorded(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert eval_cli.main(["--fast", "--record"]) == 2
    assert "NOT MEASURED" in capsys.readouterr().err


def test_cli_prints_scorecard_leaderboard_and_ladder(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    bench_path = write_json(tmp_path / "bench.json", bench_doc())
    eval_path = tmp_path / "eval.json"
    monkeypatch.setattr(eval_sources, "EVAL_JSON", eval_path)
    monkeypatch.setattr(eval_sources, "PIN_JSON", tmp_path / "missing_pin.json")
    assert eval_cli.main(["--bench-json", str(bench_path), "--perf-dir", str(tmp_path / "none")]) == 0
    out = capsys.readouterr().out
    assert "row" in out and "p50 ms" in out and "×10x" in out
    assert "bottleneck leaderboard" in out
    assert "10x ladder" in out
    assert "baseline 3,000 ms → 2x 1,500 → 5x 600 → 10x 300 ms" in out
    assert "NOT MEASURED cold-first" in out
    assert "NOT MEASURED open-edition" in out


def test_cli_refuses_a_missing_bench_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert eval_cli.main(["--bench-json", str(tmp_path / "absent.json")]) == 2
    assert "NOT MEASURED" in capsys.readouterr().err
