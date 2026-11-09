"""The body-cleaning policy, at the experimental composer's boundary."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from composition_workbench.cleaning import CleanPolicy, clean_body, clean_scenario, image_identity
from composition_workbench.experimental.draw import draw_edition
from composition_workbench.experimental.select import compose
from composition_workbench.experimental.verify import check, report
from composition_workbench.model import load_scenario

SCENARIO = Path(__file__).parents[1] / "scenarios/harbour-issue.json"
DUP = "https://example.com/repeated.png"


def _dirty(item, *, link: bool = True):
    """One item with a link stub and two copies of the same image."""
    extra = ({"kind": "image", "url": DUP}, {"kind": "image", "url": DUP})
    return replace(
        item,
        body=(*item.body, *(({"kind": "paragraph", "text": "(Link)"},) if link else ()), *extra),
    )


def _body(*blocks):
    return tuple(blocks)


def test_every_repeated_image_occurrence_is_removed():
    body = _body(
        {"kind": "paragraph", "text": "Before."},
        {"kind": "image", "url": DUP},
        {"kind": "image", "url": DUP + "?w=300"},
        {"kind": "paragraph", "text": "After."},
    )
    kept, removed = clean_body(body, item_id="story")
    assert [block["kind"] for block in kept] == ["paragraph", "paragraph"]
    assert [entry.source_index for entry in removed] == [1, 2]
    assert {entry.rule for entry in removed} == {"repeated_image"}
    assert {entry.params["identity"] for entry in removed} == {image_identity(DUP)}


def test_a_single_image_stays():
    body = _body({"kind": "image", "url": DUP})
    kept, removed = clean_body(body, item_id="story")
    assert kept == body
    assert removed == ()


def test_link_stub_is_removed_but_a_sentence_with_link_is_not():
    body = _body(
        {"kind": "paragraph", "text": "(Link)"},
        {"kind": "paragraph", "text": "A sentence (Link)."},
        {"kind": "quote", "text": "( link )"},
    )
    kept, removed = clean_body(body, item_id="story")
    assert kept == ({"kind": "paragraph", "text": "A sentence (Link)."},)
    assert [entry.source_index for entry in removed] == [0, 2]
    assert {entry.rule for entry in removed} == {"link_stub"}


def test_a_repeated_cover_is_cleared_and_a_unique_cover_is_kept():
    scenario = load_scenario(SCENARIO)
    item = scenario.item("front-lead")
    repeated = replace(
        item,
        body=(*item.body, {"kind": "image", "url": DUP}, {"kind": "image", "url": DUP}),
        image=DUP,
    )
    unique = replace(item, body=(*item.body, {"kind": "image", "url": DUP}))
    cleaned_scenario, audit = clean_scenario(
        replace(scenario, items={**scenario.items, "front-lead": repeated})
    )
    assert cleaned_scenario.item("front-lead").image is None
    assert len(audit.removed) == 2
    cleaned_scenario, audit = clean_scenario(
        replace(scenario, items={**scenario.items, "front-lead": unique})
    )
    assert cleaned_scenario.item("front-lead").image == item.image
    assert audit.removed == ()


def test_cleaning_is_idempotent_and_the_policy_travels_with_the_scenario():
    scenario = load_scenario(SCENARIO)
    item = scenario.item("ferry")
    dirty = replace(
        scenario,
        items={
            **scenario.items,
            "ferry": _dirty(item),
        },
    )
    cleaned, first = clean_scenario(dirty)
    again, second = clean_scenario(cleaned)
    assert len(first.removed) == 3
    assert second.removed == first.removed
    assert cleaned.item("ferry").body == again.item("ferry").body
    assert cleaned.cleaning is not None


def test_the_composer_plans_and_draws_the_cleaned_body():
    scenario = load_scenario(SCENARIO)
    item = scenario.item("ferry")
    dirty = replace(
        scenario,
        items={
            **scenario.items,
            "ferry": _dirty(item),
        },
    )
    plan = compose(dirty)
    assert plan.meta["cleaning"]["removed_count"] == 3
    assert check(dirty, plan) == []
    facts = report(dirty, plan)
    assert facts["removed_blocks"] == 3
    assert facts["coverage"] == facts["source_blocks"]
    html = draw_edition(dirty, plan)
    assert "(Link)" not in html
    assert DUP not in html


def test_a_paper_can_keep_repeated_images():
    scenario = load_scenario(SCENARIO)
    item = scenario.item("ferry")
    dirty = replace(
        scenario,
        items={
            **scenario.items,
            "ferry": _dirty(item),
        },
    )
    kept, _ = clean_scenario(dirty, CleanPolicy(drop_repeated_images=False))
    plan = compose(kept)
    assert plan.meta["cleaning"]["removed_count"] == 1
    html = draw_edition(kept, plan)
    assert "(Link)" not in html
    assert DUP in html
