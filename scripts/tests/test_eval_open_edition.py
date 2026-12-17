"""Falsifiers for the open-edition browser_journey rows (scripts/probes/eval_sources.py)."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "probes"))

import eval_sources  # noqa: E402  # pyrefly: ignore[missing-import]

EMPTY_BENCH = {"n": 5, "compose_p50_ms": 3000.0, "compose_ms": [], "families": {}}


def test_product_span_measures_the_real_open_sub_waits_not_cuts() -> None:
    registry = eval_sources.load_registry()
    product = [
        {
            "method": "GET",
            "route": "/v1/editions/{edition_id}",
            "status": 200,
            "duration_ms": 120.0,
        },
        {
            "method": "GET",
            "route": "/v1/editions/{edition_id}/plan",
            "status": 200,
            "duration_ms": 42.0,
        },
        {
            "method": "GET",
            "route": "/v1/editions/{edition_id}/cuts",
            "status": 200,
            "duration_ms": 3.0,
        },
        {
            "method": "GET",
            "route": "/v1/editions/{edition_id}",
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
    assert by_id["open_edition"]["measured"] is False
    assert by_id["open_edition"]["why"]
    assert by_id["open_edition.detail"]["measured"] is True
    assert by_id["open_edition.detail"]["p50_ms"] == 120.0
    assert by_id["open_edition.plan_api"]["measured"] is True
    assert by_id["open_edition.plan_api"]["p50_ms"] == 42.0


def test_browser_journey_measures_open_edition_from_probe_samples() -> None:
    registry = eval_sources.load_registry()
    samples = [
        {
            "kind": "warm",
            "status": 200,
            "ttfb_ms": 120.0,
            "first_sheet_ms": 800.0,
            "lcp_ms": 900.0,
            "plan_ms": 30.0,
            "plan_gzip_bytes": 4500,
            "plan_transfer_bytes": 4700,
            "plan_decoded_bytes": 9000,
            "dom_nodes": 1200,
            "api_calls": 4,
            "sql_queries": 16,
        },
        {
            "kind": "warm",
            "status": 200,
            "ttfb_ms": 140.0,
            "first_sheet_ms": 1000.0,
            "lcp_ms": 1100.0,
            "plan_ms": 40.0,
            "plan_gzip_bytes": 4700,
            "plan_transfer_bytes": 4900,
            "plan_decoded_bytes": 9200,
            "dom_nodes": 1300,
            "api_calls": 4,
            "sql_queries": 16,
        },
        {
            "kind": "cold",
            "status": 200,
            "ttfb_ms": 900.0,
            "first_sheet_ms": 5000.0,
            "lcp_ms": 5100.0,
            "plan_ms": 500.0,
            "plan_gzip_bytes": 9900,
            "plan_transfer_bytes": 10100,
            "plan_decoded_bytes": 20000,
            "dom_nodes": 1300,
            "api_calls": 4,
            "sql_queries": 16,
        },
    ]
    rows = eval_sources.measure(
        registry["row"],
        {"n": 5, "compose_p50_ms": 3000.0, "compose_ms": [], "families": {}},
        eval_sources.Spans([], [], journeys=samples),
    )
    by_id = {row["id"]: row for row in rows}
    assert by_id["open_edition"]["measured"] is True
    assert by_id["open_edition"]["p50_ms"] == 900.0
    assert by_id["open_edition.ttfb"]["p50_ms"] == 130.0
    assert by_id["open_edition.lcp"]["p50_ms"] == 1000.0
    assert by_id["open_edition.plan"]["p50_ms"] == 35.0
    assert by_id["open_edition.plan_bytes"]["unit"] == "bytes"
    assert by_id["open_edition.plan_bytes"]["p50_bytes"] == 4600.0
    assert by_id["open_edition"]["n"] == 2
    assert by_id["open_edition"]["target"] == 1000
    assert by_id["open_edition.ttfb"]["target"] == 200
    assert by_id["open_edition.plan_bytes"]["target"] == 45000


def test_browser_journey_snapshot_pins_bytes_separately_from_ms(tmp_path: Path) -> None:
    registry = eval_sources.load_registry()
    bench = dict(EMPTY_BENCH)
    samples = [
        {
            "kind": "warm",
            "status": 200,
            "ttfb_ms": 100.0,
            "first_sheet_ms": 700.0,
            "lcp_ms": 800.0,
            "plan_ms": 20.0,
            "plan_gzip_bytes": 4200,
            "dom_nodes": 900,
        },
        {
            "kind": "warm",
            "status": 200,
            "ttfb_ms": 110.0,
            "first_sheet_ms": 710.0,
            "lcp_ms": 810.0,
            "plan_ms": 21.0,
            "plan_gzip_bytes": 4300,
            "dom_nodes": 910,
        },
    ]
    rows = eval_sources.measure(
        registry["row"], bench, eval_sources.Spans([], [], journeys=samples)
    )
    doc = eval_sources.snapshot(
        rows=rows,
        bench=bench,
        registry=registry,
        pin=None,
        commit="c" * 40,
        command="make eval",
    )
    assert doc["journeys"]["open_edition_p50_ms"] == 705.0
    assert doc["bytes"]["open_edition_plan_gzip_bytes"] == 4250.0


def test_registry_open_edition_names_real_routes_not_cuts() -> None:
    registry = eval_sources.load_registry()
    by_id = {row["id"]: row for row in registry["row"]}
    assert by_id["open_edition"]["source"] == "browser_journey"
    assert by_id["open_edition.detail"]["source"] == "product_span"
    assert by_id["open_edition.detail"]["route"] == "/v1/editions/{edition_id}"
    assert by_id["open_edition.plan_api"]["route"] == "/v1/editions/{edition_id}/plan"
    assert by_id["open_edition.web"]["source"] == "web_span"
    assert by_id["open_edition.web"]["route"] == "/papers/[slug]/editions/[number]"
    for row in registry["row"]:
        assert "/cuts" not in str(row.get("route", ""))
