"""The reel's route witness reads decisions; it knows no route names.

A route id that appears only in a form mark or a structured reason must appear in
the witness. A refusal with no routes must still say why. The fixture keeps the
bundle shape the reel composes, with a vendor route id the code has never heard of.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

from routes_fired import routes_report  # noqa: E402


def bundle() -> dict:
    return {
        "frames": [
            {
                "frame": {"frame_id": "a4"},
                "refusal": None,
                "plan": {
                    "findings": [
                        {
                            "kind": "layout",
                            "code": "arrangement.chosen",
                            "params": {"name": "news:brief_band", "score": 0.2},
                        }
                    ],
                    "pages": [
                        {
                            "n": 1,
                            "rids": ["i1"],
                            "primitives": [
                                {"type": "text", "role": "title", "item_id": "i1"},
                                {
                                    "type": "picture",
                                    "role": "band",
                                    "item_id": "i1",
                                    "form": {"route_id": "vendor.new_form", "form": "brand_new"},
                                },
                            ],
                        }
                    ],
                },
            }
        ],
        "findings": [],
        "editorial": {"features": []},
    }


def test_an_unknown_route_in_a_form_mark_is_reported() -> None:
    report = routes_report(bundle(), "a4")
    assert {route["route_id"] for route in report["routes"]} == {"vendor.new_form"}
    assert report["routes"][0]["forms"] == ["brand_new"]


def test_reason_codes_stay_structured() -> None:
    document = bundle()
    document["frames"][0]["plan"]["findings"].append(
        {
            "kind": "editor",
            "code": "route.selected",
            "params": {"route_id": "vendor.other", "rung": 2, "form": "other_form"},
        }
    )
    report = routes_report(document, "a4")
    route = next(route for route in report["routes"] if route["route_id"] == "vendor.other")
    assert "route.selected" in route["reason_codes"]
    assert all(set(reason) >= {"kind", "code", "params"} for reason in report["reasons"])


def test_the_editors_chosen_route_and_form_are_reported() -> None:
    document = bundle()
    document["editorial"]["art"] = {
        "route": {
            "route_id": "anime.grid",
            "reasons": [
                {
                    "kind": "editor",
                    "code": "route.selected",
                    "params": {"route_id": "anime.grid", "rung": 3},
                }
            ],
        },
        "forms": [
            {
                "route_id": "anime.grid",
                "form": "watch_grid",
                "reasons": [{"kind": "art", "code": "art.form_plane", "params": {}}],
            }
        ],
        "fallback": None,
    }
    report = routes_report(document, "a4")
    route = next(route for route in report["routes"] if route["route_id"] == "anime.grid")
    assert set(route["reason_codes"]) >= {"route.selected", "art.form_plane"}
    assert route["forms"] == ["watch_grid"]


def test_a_fallback_on_a_composed_page_is_an_explicit_refused_row() -> None:
    """A page that composes after route selection fell back must still name the refusal."""
    document = copy.deepcopy(bundle())
    document["frames"][0]["plan"]["pages"][0]["primitives"][1].pop("form")
    document["editorial"]["art"] = {
        "route": None,
        "forms": [],
        "fallback": {
            "kind": "limit",
            "code": "route.fallback",
            "params": {"shape": "story", "routes": 2},
        },
    }
    report = routes_report(document, "a4")
    assert len(report["routes"]) == 1
    row = report["routes"][0]
    assert row["route_id"] == "route.fallback"
    assert row["status"] == "refused"
    assert "route.fallback" in row["reason_codes"]
    assert report["refusal"]["code"] == "route.fallback"


def test_a_refusal_names_its_reason_without_routes() -> None:
    document = copy.deepcopy(bundle())
    document["frames"][0]["refusal"] = {"code": "compose.no_room"}
    document["frames"][0]["plan"]["pages"][0]["primitives"][1].pop("form")
    document["frames"][0]["plan"]["findings"] = [
        {"kind": "limit", "code": "route.fallback", "params": {"shape": "programme"}}
    ]
    report = routes_report(document, "a4")
    assert report["routes"] == []
    assert report["refusal"]["code"] == "compose.no_room"
    assert "route.fallback" in report["refusal_reasons"]
