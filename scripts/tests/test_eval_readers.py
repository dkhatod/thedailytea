"""Falsifiers for the eval store readers (scripts/probes/eval_readers.py)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "probes"))

import eval_sources  # noqa: E402  # pyrefly: ignore[missing-import]


def write_json(path: Path, doc: dict) -> Path:
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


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


def test_read_browser_journeys_and_web_spans(tmp_path: Path) -> None:
    probe = tmp_path / "samples.json"
    write_json(
        probe,
        {
            "schema": "tdt.open_edition.probe.v1",
            "samples": [{"kind": "warm", "status": 200, "ttfb_ms": 55.0}],
        },
    )
    samples = eval_sources.read_browser_journeys(probe)
    assert samples == [{"kind": "warm", "status": 200, "ttfb_ms": 55.0}]
    assert eval_sources.read_browser_journeys(tmp_path / "absent.json") == []
    (tmp_path / "web_spans.jsonl").write_text(
        json.dumps(
            {"route": "/papers/[slug]/editions/[number]", "duration_ms": 42.0, "outcome": "ok"}
        )
        + chr(10)
        + json.dumps(
            {"route": "/papers/[slug]/editions/[number]", "duration_ms": 9.0, "outcome": "error"}
        )
        + chr(10),
        encoding="utf-8",
    )
    web = eval_sources.read_web_spans(tmp_path)
    assert web == [
        {
            "route": "/papers/[slug]/editions/[number]",
            "duration_ms": 42.0,
            "outcome": "ok",
        },
        {
            "route": "/papers/[slug]/editions/[number]",
            "duration_ms": 9.0,
            "outcome": "error",
        },
    ]
    span = eval_sources.Spans([], [], web=web)
    assert span.web_route_values("/papers/[slug]/editions/[number]") == [42.0]
