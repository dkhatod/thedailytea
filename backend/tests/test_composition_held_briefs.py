"""A story too long to print still reaches the reader, as one brief (`TASK-DK0297`).

The owner's ruling: *"if a story is that long and will never be shown otherwise, it can be shown in
a brief to showcase it - and can be clicked and opened in the reader."* Before this, an edition that
could not fit the day's biggest story held it with a reason and printed nothing: the reader never
learned it existed.

Five falsifiers, and the one that keeps the feature honest is the first: every word a brief carries
is a word the source already stated.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

from app.composition.intent import build_intent, surface_plan, voice
from app.composition.intent.briefs import LENGTH_HELD, held_briefs, held_rows
from app.composition.intent.contract import Held

ROOT = Path(__file__).resolve().parents[2]
FREEZE = ROOT / "harness-local" / "freeze"


def _long_read():
    """The snapshot the owner read: its held-for-length stories are the whole point."""
    path = FREEZE / "long-read" / "material.json"
    if not path.exists():
        return None
    frozen = json.loads(path.read_text())
    schedule = voice.plan_shapes(frozen, ("a4",))
    contract = build_intent(frozen, shape="a4", sequence=schedule["a4"])
    return frozen, contract, surface_plan(contract, shape="a4")


def _briefs_of(plan) -> dict[str, dict]:
    return {brief["item"]: brief for page in plan["pages"] for brief in page.get("briefs", [])}


def _items(frozen) -> dict[str, dict]:
    return {row["id"]: row for row in frozen["items"]}


# --- 1. exactly one brief, its own title and the source's own words ---------------------------


def test_a_story_held_for_length_is_one_brief_with_its_own_words() -> None:
    built = _long_read()
    if built is None:
        return
    frozen, contract, plan = built
    items = _items(frozen)
    held = [row for row in contract.held if row.reason.code in LENGTH_HELD]
    assert held, "the premise: this snapshot holds stories for length"

    briefs = _briefs_of(plan)
    assert sorted(briefs) == sorted(row.item for row in held), "one brief per held-for-length story"
    for row in held:
        brief = briefs[row.item]
        item = items[row.item]
        assert brief["title"] == item["title"], "the source's own title"
        # Verbatim: the only transformation is the feed's HTML-entity decoding.
        assert brief["summary"] == html.unescape(item["deck"]).strip()
        assert brief["summary"] in html.unescape(item["deck"]), "a substring of the source"


def test_a_story_the_source_does_not_summarise_says_so() -> None:
    held = [Held(item="item-x", title="A story", reason=_length_reason())]
    material = {"items": [{"id": "item-x", "title": "A story", "url": "https://example.invalid/x"}]}
    (brief,) = held_briefs(held, material)
    assert brief["summary"] is None and brief["summary_absent"] is True
    assert brief["url"] == "https://example.invalid/x", "the door still opens"


# --- 2. the link is the item's own, and the plan states it -----------------------------------


def test_the_brief_carries_the_items_own_link() -> None:
    built = _long_read()
    if built is None:
        return
    frozen, _contract, plan = built
    items = _items(frozen)
    for item, brief in _briefs_of(plan).items():
        assert brief["url"] == items[item]["url"], "the item's own URL, nothing invented"
        assert brief["url"].startswith("https://")


# --- 3. printing a brief is not printing the story -------------------------------------------


def test_the_held_record_is_unchanged_by_its_brief() -> None:
    built = _long_read()
    if built is None:
        return
    _frozen, contract, plan = built
    stated = {row["item"]: row for row in plan["held"]}
    for row in contract.held:
        assert stated[row.item]["reason"] == row.reason.as_dict(), "the hold stands"
        assert stated[row.item]["reason"]["code"] == "held.needs-block"
    # And no page prints the item: a brief is a door, not a print. The held story's title appears
    # nowhere in a page's own furniture, and the block count the ledger states is the pages'.
    heads = [
        (region.get("blocks") or {}).get("title")
        for page in plan["pages"]
        for region in page.get("regions", ())
    ]
    assert any(heads), "the premise: pages state heads"
    for item, brief in _briefs_of(plan).items():
        assert brief["title"] not in heads, f"{item} is briefed and also printed as a page"


# --- 4. the close page still says what it says, and a head still names its piece -------------


def test_the_close_page_keeps_its_ledger_and_its_counts() -> None:
    built = _long_read()
    if built is None:
        return
    _frozen, contract, plan = built
    close = next(page for page in plan["pages"] if page["role"] == "close")
    assert close["list"] == held_rows(contract.held), "the ledger line per held story"
    assert close["counts"]["held"] == len(contract.held)
    assert [brief["item"] for brief in close["briefs"]] == [row.item for row in contract.held]


def test_a_page_head_still_names_the_piece_it_opens() -> None:
    built = _long_read()
    if built is None:
        return
    _frozen, contract, plan = built
    opening = [
        page
        for page, source in zip(plan["pages"], contract.pages, strict=False)
        if source.opens and page.get("regions")
    ]
    assert opening, "the premise: some page opens a piece"
    for page in opening:
        title = page["regions"][0]["blocks"]["title"]
        assert title, f"page {page['number']} opens a piece and states no head"


# --- The cost: no new page, and the close page still fits -----------------------------------


def test_the_briefs_cost_no_page() -> None:
    built = _long_read()
    if built is None:
        return
    _frozen, contract, plan = built
    assert len(plan["pages"]) == len(contract.pages), "a brief is a row, not a page"
    close = next(page for page in plan["pages"] if page["role"] == "close")
    assert len(close["briefs"]) == len(contract.held)


def _length_reason():
    """The reason a story held for length carries, as the contract states it."""
    from app.composition.intent.contract import Reason

    return Reason(kind="held", code="held.needs-block", params={"pages": 11, "budget": 16})
