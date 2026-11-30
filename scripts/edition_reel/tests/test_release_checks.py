"""Falsifiers for the release-page checks the art director's loop prints.

Each test names a defect a check must catch and a valid page that must pass.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

from release_checks import release_rows  # noqa: E402


def plan_document() -> dict:
    return {
        "pages": [
            {
                "n": 1,
                "role": "body",
                "section": "watch_grid",
                "stock": True,
                "primitives": [
                    {
                        "type": "picture",
                        "role": "picture",
                        "group_id": "franchise:anilist:195604:plate",
                        "src": "https://example.test/cover.jpg",
                        "x_px": 0,
                        "y_px": 0,
                        "w_px": 460,
                        "h_px": 652,
                    },
                    {
                        "type": "text",
                        "role": "numeral",
                        "group_id": "franchise:anilist:195604:numeral",
                        "src": "https://example.test/banner.jpg",
                        "x_px": 350,
                        "y_px": 350,
                        "w_px": 400,
                        "h_px": 286,
                        "lines": [{"text": "08"}],
                    },
                    {
                        "type": "text",
                        "role": "title",
                        "group_id": "franchise:anilist:195604:title",
                        "x_px": 496,
                        "y_px": 190,
                        "w_px": 246,
                        "h_px": 92,
                        "lines": [{"text": "Black Clover"}],
                    },
                    {
                        "type": "text",
                        "role": "label",
                        "group_id": "franchise:anilist:195604:meta",
                        "x_px": 496,
                        "y_px": 290,
                        "w_px": 246,
                        "h_px": 15,
                        "lines": [{"text": "Ep 08 · Sat 21 Nov · 14:00"}],
                    },
                    {
                        "type": "rule",
                        "role": "rule",
                        "x_px": 24,
                        "y_px": 1000,
                        "w_px": 746,
                        "h_px": 1,
                        "lines": [],
                    },
                    {
                        "type": "text",
                        "role": "credit",
                        "x_px": 24,
                        "y_px": 1051,
                        "w_px": 746,
                        "h_px": 10,
                        "lines": [{"text": "Art: AniList"}],
                    },
                ],
            }
        ]
    }


def rows_by_check(document: dict, day: str = "watching-2026-11-28-watching-grab") -> dict:
    return {row["check"]: row for row in release_rows(document, day, 1123)}


def test_a_valid_release_page_passes_every_check() -> None:
    rows = rows_by_check(plan_document())
    assert rows, "no release checks printed"
    assert all(row["status"] == "PASS" for row in rows.values()), rows


def test_a_routed_show_without_a_printed_title_fails() -> None:
    document = plan_document()
    document["pages"][0]["primitives"] = [
        primitive
        for primitive in document["pages"][0]["primitives"]
        if primitive["role"] != "title"
    ]
    row = rows_by_check(document)["routed_titles_print"]
    assert row["status"] == "FAIL" and "1" in row["detail"]


def test_a_numeral_from_another_band_fails() -> None:
    document = plan_document()
    document["pages"][0]["primitives"][3]["lines"] = [{"text": "Ep 09 · Fri 27 Nov"}]
    row = rows_by_check(document)["numeral_matches_band"]
    assert row["status"] == "FAIL"


def test_overlapping_text_fails() -> None:
    document = plan_document()
    title = document["pages"][0]["primitives"][2]
    title["y_px"] = 292
    row = rows_by_check(document)["release_text_no_overlap"]
    assert row["status"] == "FAIL"


def test_a_real_batch_range_binds_the_numeral_to_its_last_episode() -> None:
    document = plan_document()
    document["pages"][0]["primitives"][3]["lines"] = [{"text": "Ep 07\u201308 \u00b7 Fri 20 Nov"}]
    row = rows_by_check(document)["numeral_matches_band"]
    assert row["status"] == "PASS", row


def test_a_section_head_numeral_is_not_a_band_episode() -> None:
    document = plan_document()
    document["pages"][0]["primitives"].append(
        {
            "type": "text",
            "role": "numeral",
            "group_id": "head:page",
            "lines": [{"text": "Watching"}],
        }
    )
    row = rows_by_check(document)["numeral_matches_band"]
    assert row["status"] == "PASS", row


def test_a_scenario_day_uses_the_edition_id_as_its_date_oracle() -> None:
    document = plan_document()
    document["edition_id"] = "scenario:watch-wall-13 2026-11-28"
    row = rows_by_check(document, "scenario-watch-wall-13")["no_future_episode"]
    assert row["status"] == "PASS" and "2026-11-28" in row["detail"], row


def test_a_large_empty_field_fails() -> None:
    document = plan_document()
    document["pages"][0]["primitives"] = [
        part for part in document["pages"][0]["primitives"] if part.get("role") != "rule"
    ]
    row = rows_by_check(document)["release_foot_field"]
    assert row["status"] == "FAIL" and "25%" in row["detail"]


def test_a_future_episode_date_fails() -> None:
    document = plan_document()
    document["pages"][0]["primitives"][3]["lines"] = [{"text": "Ep 08 · Mon 30 Nov"}]
    row = rows_by_check(document)["no_future_episode"]
    assert row["status"] == "FAIL"
