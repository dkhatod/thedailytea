"""A teaser is a pointer: the story still prints in full, once.

The study adds one policy to the calm weights: an unstarted story prints a clipped
brief in the margin beside a continuation. That is a *summary* placement, excluded
from source coverage, because counting it would report the opening as printed
twice. These tests hold the pointer to its promise.
"""

from __future__ import annotations

import json
from pathlib import Path

from composition_workbench.experiments import editorial_candidates as editorial
from composition_workbench.model import load_scenario
from composition_workbench.results import coverage_problems, page_ref


def _para(words: int) -> dict:
    return {"kind": "paragraph", "text": " ".join(["word"] * words)}


def _long_story(tmp_path: Path) -> Path:
    """One story long enough to continue, and two that have not started."""
    data = {
        "schema": 1,
        "name": "teaser-study",
        "blurb": "A continuation with somewhere else to look.",
        "sections": [
            {
                "key": "s1",
                "title": "Front",
                "blocks": [{"key": "stories", "style": "story", "items": ["a", "b", "c"]}],
            }
        ],
        "items": [
            {
                "id": item_id,
                "title": f"A headline for {item_id}",
                "source": "X",
                "deck": "A deck.",
                "byline": "R. Writer",
                "kind": "article",
                "body": [_para(300), _para(300), _para(300)],
            }
            for item_id in ("a", "b", "c")
        ],
    }
    path = tmp_path / "teaser.json"
    path.write_text(json.dumps(data))
    return path


def _compose(path: Path, profile_name: str):
    scenario = load_scenario(path)
    profile = next(p for p in editorial.PROFILES if p.name == profile_name)
    return scenario, editorial.compose(scenario, profile)


def test_a_teaser_never_stands_in_for_the_story(tmp_path: Path) -> None:
    scenario, result = _compose(_long_story(tmp_path), "study-teaser")
    assert result.status != "refused", result.warnings
    assert coverage_problems(result, scenario) == [], "every block still prints exactly once"
    for item_id in ("a", "b", "c"):
        printed = [
            index
            for page in result.pages
            for segment in page.segments
            if segment.item_id == item_id and not segment.summary
            for index in range(segment.block_start, segment.block_end + 1)
        ]
        assert printed == list(range(len(scenario.item(item_id).body))), (
            f"{item_id} prints every block once, in order"
        )


def test_a_teaser_appears_once_per_page_and_never_twice(tmp_path: Path) -> None:
    _scenario_obj, result = _compose(_long_story(tmp_path), "study-teaser")
    teasers = [
        (page.number, segment.item_id)
        for page in result.pages
        for segment in page.segments
        if segment.summary
    ]
    assert teasers, "the fixture must produce at least one teaser"
    per_page: dict[int, int] = {}
    for number, _item in teasers:
        per_page[number] = per_page.get(number, 0) + 1
    assert max(per_page.values()) == 1, f"one teaser per page: {per_page}"
    assert len({item for _number, item in teasers}) == len(teasers), (
        f"a story is teased once: {teasers}"
    )


def test_the_teaser_records_why_it_is_there(tmp_path: Path) -> None:
    _scenario_obj, result = _compose(_long_story(tmp_path), "study-teaser")
    reasons = [decision for decision in result.decisions if "teaser for" in decision]
    assert reasons, result.decisions[:5]
    assert "rows" in reasons[0] and "in full" in reasons[0], reasons[0]


def test_the_wide_study_has_no_margin_to_tease_in(tmp_path: Path) -> None:
    _scenario_obj, result = _compose(_long_story(tmp_path), "study-wide")
    assert not any(segment.summary for page in result.pages for segment in page.segments)
    continuation_spans = {
        segment.span
        for page in result.pages[1:]
        for segment in page.segments
        if segment.role == "story"
    }
    assert continuation_spans == {12}, continuation_spans


def test_the_control_offers_no_teaser(tmp_path: Path) -> None:
    _scenario_obj, result = _compose(_long_story(tmp_path), "editorial-calm")
    assert not any(segment.summary for page in result.pages for segment in page.segments)


def test_a_pointer_never_points_at_the_page_that_starts_the_story(tmp_path: Path) -> None:
    """Page C56 carried a teaser and the same story's full opening.

    A teaser is a later-story pointer, not a same-page contents device: the full
    opening already does that job, so the margin stays air.
    """
    _scenario_obj, result = _compose(_long_story(tmp_path), "study-teaser")
    for page in result.pages:
        starting = {
            segment.item_id for segment in page.segments if not segment.summary
        }
        teased = {segment.item_id for segment in page.segments if segment.summary}
        assert not (starting & teased), (
            f"page {page.number} teases a story it also starts: {sorted(starting & teased)}"
        )


def test_every_pointer_resolves_to_a_later_page_that_prints_the_story(tmp_path: Path) -> None:
    _scenario_obj, result = _compose(_long_story(tmp_path), "study-teaser")
    first_full: dict[str, int] = {}
    for page in result.pages:
        for segment in page.segments:
            if not segment.summary:
                first_full.setdefault(segment.item_id, page.number)
    pointers = [
        (page.number, segment)
        for page in result.pages
        for segment in page.segments
        if segment.summary
    ]
    assert pointers, "the fixture must produce a pointer"
    for page_number, segment in pointers:
        target = first_full.get(segment.item_id)
        assert target is not None, f"{segment.item_id} is teased but never prints"
        assert target > page_number, f"{segment.item_id}: pointer to its own page"
        assert segment.pointer == page_ref(target), (segment.pointer, page_ref(target))


def test_a_pointer_records_a_structured_reason(tmp_path: Path) -> None:
    _scenario_obj, result = _compose(_long_story(tmp_path), "study-teaser")
    reasons = [
        choice["reason"]
        for choice in result.metrics["page_choices"]
        if choice["reason"]["code"] == "summary_pointer"
    ]
    assert reasons, "a pointer must say why it is there, as {kind, code, params}"
    for reason in reasons:
        assert reason["kind"] == "layout"
        assert {"item", "page", "span", "rows", "resolves_on_page"} <= reason["params"].keys()


def test_a_pointer_targets_a_story_that_prints_whole(tmp_path: Path) -> None:
    """Not merely "a non-summary segment exists": the story must print complete.

    A pointer promises the reader the whole story elsewhere. A printing that stops
    early, or that starts after the page the pointer names, breaks that promise.
    """
    scenario, result = _compose(_long_story(tmp_path), "study-teaser")
    pages_of = {page.number: page for page in result.pages}
    for page in result.pages:
        for segment in page.segments:
            if not segment.summary:
                continue
            body = scenario.item(segment.item_id).body
            printed = [
                (later.number, later_segment)
                for later in result.pages
                for later_segment in later.segments
                if later_segment.item_id == segment.item_id and not later_segment.summary
            ]
            assert printed, f"{segment.item_id}: teased but never printed"
            first_page, first_segment = printed[0]
            assert first_segment.block_start == 0, (
                f"{segment.item_id}: the full printing starts at "
                f"{first_segment.block_start}, not at the headline"
            )
            covered = [
                index
                for _number, part in printed
                for index in range(part.block_start, part.block_end + 1)
            ]
            assert covered == list(range(len(body))), (
                f"{segment.item_id}: the printing is not the whole story: {covered}"
            )
            assert segment.pointer == page_ref(first_page), (
                f"{segment.item_id}: the pointer names {segment.pointer}, "
                f"the story starts on {page_ref(first_page)}"
            )
            assert segment.pointer in [page_ref(number) for number in pages_of]
