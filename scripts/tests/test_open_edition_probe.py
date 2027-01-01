"""Falsifiers for the open-edition browser probe (scripts/probes/open_edition_probe.py)."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "probes"))

import open_edition_probe  # noqa: E402  # pyrefly: ignore[missing-import]


def test_default_output_is_the_shared_evidence_data_dir() -> None:
    out = open_edition_probe.DEFAULT_OUT
    assert out.parts[-5:] == (
        "evidence",
        "studies",
        "data",
        "open-edition-eval-1",
        "samples.json",
    )


def test_plan_entry_picks_only_a_plan_request() -> None:
    entries = [
        {"name": "https://x/api/editions/1/plan/a4", "duration": 10.0},
        {"name": "https://x/api/items/search", "duration": 99.0},
    ]
    found = open_edition_probe.pick_plan_entry(entries)
    assert found is not None and found["name"].endswith("/plan/a4")
    assert open_edition_probe.pick_plan_entry([{"name": "https://x/health"}]) is None


def test_validate_samples_rejects_a_missing_plan_or_non_200() -> None:
    good = {
        "status": 200,
        "ttfb_ms": 10.0,
        "first_sheet_ms": 100.0,
        "plan_transfer_bytes": 1000,
        "plan_gzip_bytes": 800,
        "plan_decoded_bytes": 4000,
        "dom_nodes": 100,
    }
    assert open_edition_probe.validate_samples({"samples": [good]}) == []
    no_plan = {**good, "plan_transfer_bytes": None}
    problems = open_edition_probe.validate_samples({"samples": [no_plan]})
    assert any("plan" in problem for problem in problems)
    not_open = {**good, "status": 404}
    assert any(
        "status" in problem
        for problem in open_edition_probe.validate_samples({"samples": [not_open]})
    )
    assert open_edition_probe.validate_samples({"samples": []}) == ["no samples"]


def test_sql_delta_counts_only_new_product_spans() -> None:
    before = [
        {"span_id": "a", "ended_unix_ms": 1, "route": "/v1/old", "status": 200, "query_count": 4}
    ]
    after = [
        *before,
        {
            "span_id": "b",
            "ended_unix_ms": 2,
            "route": "/v1/editions/{edition_id}",
            "status": 200,
            "query_count": 2,
        },
        {
            "span_id": "c",
            "ended_unix_ms": 3,
            "route": "/v1/editions/{edition_id}/plan",
            "status": 200,
            "query_count": 3,
        },
    ]
    delta = open_edition_probe.sql_delta(before, after)
    assert delta == {"api_calls": 2, "sql_queries": 5}


def test_parser_defaults_are_a_warm_open_and_record_to_records_data() -> None:
    args = open_edition_probe.parser().parse_args(
        ["--base-url", "http://127.0.0.1:3000", "--route", "/papers/demo/editions/42"]
    )
    assert args.runs == 10
    assert args.warmup == 1
    assert Path(args.out) == open_edition_probe.DEFAULT_OUT
    assert args.kind == "warm"
