"""Tests for measured, explainable editorial page candidates."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from composition_workbench.emit import edition_document
from composition_workbench.experiments.editorial_candidates import EXPERIMENTS, _facts
from composition_workbench.model import load_scenario, scenario_from_dict
from composition_workbench.results import REFUSED, Page, Rect, Segment, check

SCENARIO = Path(__file__).resolve().parents[1] / "scenarios" / "harbour-issue.json"


def scenarios():
    original = json.loads(SCENARIO.read_text())
    text_only = copy.deepcopy(original)
    text_only["name"] = "harbour-text-only"
    for item in text_only["items"]:
        item.pop("image", None)
        item["body"] = [block for block in item["body"] if block["kind"] != "image"]
    return [load_scenario(SCENARIO), scenario_from_dict(text_only, origin="synthetic")]


def test_candidates_are_repeatable_complete_and_explain_their_page_choices():
    for scenario in scenarios():
        for experiment in EXPERIMENTS.values():
            result = experiment.compose(scenario)
            assert result == experiment.compose(scenario)
            assert result.status != REFUSED, result.warnings
            assert check(result, scenario) == []
            assert not result.omissions
            # One scored choice per page, plus the pointer reasons a page may also
            # hold: a page explains its shape, and separately says why a teaser
            # sits in its margin.
            scored = [
                choice
                for choice in result.metrics["page_choices"]
                if choice["reason"]["code"] == "candidate_score"
            ]
            assert {choice["page"] for choice in scored} == {
                page.number for page in result.pages
            }
            for choice in result.metrics["page_choices"]:
                assert choice["reason"]["kind"] == "layout"
            for choice in scored:
                assert {"selected", "candidates", "profile"} <= choice["reason"]["params"].keys()
            for page in result.pages:
                for segment in page.segments:
                    body = scenario.item(segment.item_id).body
                    assert body[segment.block_end]["kind"] != "heading"


def test_rendered_briefs_do_not_hide_words_or_nonparagraph_blocks():
    scenario = load_scenario(SCENARIO)
    for experiment in EXPERIMENTS.values():
        result = experiment.compose(scenario)
        doc = edition_document(result, scenario, rows_per_page=39)
        for entry in doc["items"]:
            brief = entry["display"].get("brief")
            if brief and not entry["display"].get("summary"):
                # A brief that stands for a story prints it whole. A *pointer* (a
                # teaser) may clip: the story it names prints in full later.
                assert not brief["truncated"], entry["item_id"]
                assert len(entry["body"]) == 1 and entry["body"][0]["kind"] == "paragraph"
                assert brief["text"] == entry["body"][0]["text"]


def test_profiles_can_choose_different_measured_arrangements():
    scenario = load_scenario(SCENARIO)
    signatures = {
        tuple((p.shape, p.segments) for p in exp.compose(scenario).pages)
        for exp in EXPERIMENTS.values()
    }
    assert len(signatures) >= 2


def test_brief_headlines_and_lower_continuations_are_counted_as_competing_entries():
    scenario = load_scenario(SCENARIO)
    page = Page(
        number=2,
        segments=(
            Segment("city-hall", 0, 1, "solver-story", role="story", rect=Rect(0, 0, 8, 10)),
            Segment("front-lead", 3, 4, "solver-story", role="lead", rect=Rect(10, 0, 8, 10)),
            Segment("ferry", 0, 0, "support-brief", role="brief", rect=Rect(0, 8, 4, 8)),
        ),
    )
    facts = _facts(page, scenario, 39)
    assert facts["competing_heads"] == 2
    assert facts["brief_entries"] == 1
    assert facts["lower_continuations_with_new_story"] == 1


def test_an_unplaceable_story_is_refused_instead_of_printing_a_clipped_block():
    raw = {
        "schema": 1,
        "name": "oversize",
        "items": [
            {
                "id": "big",
                "title": "Big",
                "source": "S",
                "body": [{"kind": "paragraph", "text": "word " * 20000}],
            }
        ],
        "sections": [
            {
                "key": "front",
                "title": "Front",
                "blocks": [{"key": "lead", "style": "lead", "items": ["big"]}],
            }
        ],
    }
    scenario = scenario_from_dict(raw, origin="synthetic")
    for experiment in EXPERIMENTS.values():
        result = experiment.compose(scenario)
        assert result.status == REFUSED
        assert not result.pages
        assert result.warnings
