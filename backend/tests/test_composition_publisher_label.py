"""A kept promo does not print under the article's title (TASK-DK0288).

The defect: `long-read` item-0 blocks 46-49 are the newsletter's recommendations for other
articles. The per-block rule cannot prove they are furniture, so they print — and the closing
run that keeps them took the item's title, so the paper said the article wrote them.

The rule here is a **label**, not a classification: a closing run that keeps a block nothing
proves is the item's *text* takes no title, and `LABELS[KIND_CLOSING]` says whose material it is.
It never says what the block is, and nothing is excluded, so what prints is unchanged.

Falsifiers, one test each: the kept blocks are labelled; the label is not used where it does not
apply; a run whose kept block is the item's photograph is still the item's; excluded blocks still
do not print; and the words have one home.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.composition.intent import build_intent, surface_plan
from app.composition.intent.segments import KIND_CLOSING, LABELS, own_title, region_label

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "scripts" / "slice" / "fixtures"
FROZEN = ROOT / "harness-local" / "freeze"


def corpus(snapshot: str) -> dict:
    """The material, from the owner's freeze when it is here, else the tracked fixture."""
    for path in (FROZEN / snapshot / "material.json", CORPUS / f"{snapshot}.json"):
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    pytest.skip(f"no material for {snapshot}: the private corpus is not in this checkout")


def lead_item(material: dict, item_id: str = "item-00") -> dict:
    """The material with one item, so the item under test is the lead."""
    item = next(row for row in material["items"] if row["id"] == item_id)
    return {**material, "items": [item]}


def closing_runs(contract) -> list:
    return [row for row in contract.segmentation.segments if row.kind == KIND_CLOSING]


def page_blocks(page: dict) -> set[int]:
    spans = page.get("ranges") or ()
    return {index for span in spans for index in range(span["start"], span["end"])}


def test_the_run_that_keeps_the_recommendations_does_not_take_the_item_title():
    """Falsifier 1: blocks 46-49 print under the publisher's label, not the article's name."""
    material = lead_item(corpus("long-read"))
    item_title = str(material["items"][0]["title"])
    contract = build_intent(material)
    holder = next(
        run for run in closing_runs(contract) if {46, 47, 48, 49} <= set(run.blocks)
    )
    assert own_title(holder) == LABELS[KIND_CLOSING], "the run is named by the publisher's label"
    assert own_title(holder) != item_title, "and never by the article it did not write"
    assert region_label(holder) == LABELS[KIND_CLOSING], "so the page prints it as a chip"
    # The words are the publisher's, and the label does not claim to know what they are.
    assert "promo" not in LABELS[KIND_CLOSING].lower()
    assert "advert" not in LABELS[KIND_CLOSING].lower()
    # Stated where the block starts, so the reader meets it even on a page the item heads.
    plan = surface_plan(contract)
    rows = {
        row["block"]: row
        for page in plan["pages"]
        for region in page.get("regions") or ()
        for row in (region.get("blocks") or {}).get("body") or ()
    }
    assert rows[46].get("material_label") == LABELS[KIND_CLOSING], "named at the block"
    assert not rows[47].get("material_label"), "and not once per paragraph of the same run"


def test_no_page_headed_with_the_items_name_prints_those_blocks_unlabelled():
    """Falsifier 1, at the page: the head above a publisher's block is never the item's."""
    material = lead_item(corpus("long-read"))
    item_title = str(material["items"][0]["title"])
    contract = build_intent(material)
    plan = surface_plan(contract)
    unproven = {46, 47, 48, 49}
    carried_pages = [page for page in plan["pages"] if page_blocks(page) & unproven]
    assert carried_pages, "the blocks print: this task labels them, it does not exclude them"
    for page in carried_pages:
        for region in page.get("regions") or ():
            head = str(region["blocks"]["title"])
            assert head != item_title, (
                page["number"],
                "the article's title over the publisher's words",
            )
            if page_blocks(page) <= unproven:
                assert region["blocks"]["label"] == LABELS[KIND_CLOSING], (
                    page["number"],
                    "a page that is only this run states whose words they are",
                )


def test_a_page_that_mixes_the_run_with_the_item_text_prints_no_chip():
    """Falsifier 2: one chip over two kinds of material would claim the page for one of them."""
    material = lead_item(corpus("long-read"))
    contract = build_intent(material)
    plan = surface_plan(contract)
    mixed = [
        page
        for page in plan["pages"]
        if page_blocks(page) & {46, 47, 48, 49} and not page_blocks(page) <= {46, 47, 48, 49}
    ]
    for page in mixed:
        for region in page.get("regions") or ():
            blocks = region.get("blocks") or {}
            assert blocks.get("label") is None, (page["number"], "a mixed page claims nothing")


def test_a_run_that_keeps_the_items_own_photograph_is_still_the_items():
    """Falsifier 2: DK0270's ratified case — a proven picture keeps the item's name."""
    material = lead_item(corpus("long-read"))
    item = material["items"][0]
    pictures = [index for index, row in enumerate(item["body"]) if row.get("kind") == "image"]
    assert pictures, "the corpus carries the item's photograph"
    contract = build_intent(material)
    holder = next(
        run for run in closing_runs(contract) if set(run.blocks) & set(pictures) and run.title
    )
    assert own_title(holder) == str(item["title"]), "the item's own picture prints as the item"
    assert region_label(holder) is None, "and the page prints no publisher chip"


def test_a_run_with_nothing_kept_prints_nothing_and_states_nothing():
    """Falsifier 2: the label is not used where there is no kept block to carry it."""
    material = lead_item(corpus("long-read"))
    contract = build_intent(material)
    plan = surface_plan(contract)
    for page in plan["pages"]:
        for region in page.get("regions") or ():
            blocks = region.get("blocks") or {}
            body = [row["block"] for row in blocks.get("body") or ()]
            if not body:
                assert blocks.get("label") is None, page["number"]


def test_the_excluded_blocks_still_do_not_print():
    """Falsifier 3: the label changed what is said, not what prints."""
    material = lead_item(corpus("long-read"))
    contract = build_intent(material)
    printed = {
        index
        for page in surface_plan(contract)["pages"]
        for index in page_blocks(page)
    }
    assert not ({43, 44, 45} & printed), "the prompts do not print"
    assert {46, 47, 48} <= printed, "and the blocks the rules could not read do"


def test_the_words_have_one_home():
    """Falsifier 4: the plan's chip is the constant, so two homes cannot disagree."""
    material = lead_item(corpus("long-read"))
    contract = build_intent(material)
    stated = {
        (region.get("blocks") or {}).get("label")
        for page in surface_plan(contract)["pages"]
        for region in page.get("regions") or ()
        if (region.get("blocks") or {}).get("label") is not None
    }
    allowed = set(LABELS.values())
    assert stated <= allowed, (stated - allowed, "a label no home defines")
    # Every chip a page prints is a word from LABELS, including the publisher's.
    titles = {
        str(region["title"])
        for page in surface_plan(contract)["pages"]
        for region in (page.get("segment"),)
        if region
    }
    assert all(
        page.get("running_title") in ("", *LABELS.values(), str(material["items"][0]["title"]))
        or page.get("running_title") in titles
        for page in surface_plan(contract)["pages"]
    ), "a page is headed with a title a source states, or a label"
