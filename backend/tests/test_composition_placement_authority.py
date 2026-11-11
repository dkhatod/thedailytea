"""The sequence's placement is the edition's contents (`TASK-DK0347`).

Two authors wrote what is in the edition. The sequence shaped roles and placed stories on pages;
`build_intent` then paginated the **whole** material, so a story the day placed nowhere still
printed — and a pin naming it printed it inside a paper the sequence did not plan. They agreed only
while the sequence placed everything, and it does not: the search spends one of the day's sheets on
the close page, so a thin day has one content page per sheet and leaves a story out.

These falsifiers are the ones the brief names, in its order, and the numbers are these fixtures':

* a story the sequence placed nowhere does not print, and the edition records it as held with a
  code and a reason — on a day that genuinely cannot place it (four thin stories, three to a
  briefs sheet);
* a pin naming it refuses with both names, rather than printing it anyway;
* a pin naming a story the day **did** place still leads and still prints;
* the plan the worker writes still equals the slice's, field by field
  (`test_compose_intent_sequence_db.py`: 12 pages, 0 differing leaves).

**The allowance is arithmetic about the material, not about the item count** (`pages_for`): one
sheet per `MIN_PAGE_BLOCKS` of blocks, capped at the edition's ceiling, with the index and the close
reserved out of it. Before that fix a two-item day was given two sheets however much it carried, so
a 206-block day had one content sheet and its second story was placed nowhere — the placement was
authoritative and wrong. Those two cases are pinned below.
"""

from __future__ import annotations

import inspect
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from app.composition.intent import furniture
from app.composition.intent.contract import build_intent
from app.composition.intent.pages import pages_for, plan_sequence
from app.composition.intent.pin import Pin, PinRefused
from app.composition.intent.plan import surface_plan
from app.composition.intent.profile import profile_material
from app.composition.intent.voice import plan_shapes
from app.composition.stance import ARCHETYPES, STANCE_DIR, load_stance

ALL_PAGES = replace(load_stance(STANCE_DIR / "broadside.toml"), pages=tuple(ARCHETYPES))
AT = "2026-11-11"
FIXTURES = Path(__file__).resolve().parents[2] / "scripts" / "slice" / "fixtures"
FREEZE = Path(__file__).resolve().parents[2] / "harness-local" / "freeze"


def paragraph(text: str) -> dict[str, Any]:
    return {"kind": "paragraph", "text": text}


def story(ident: str, blocks: int) -> dict[str, Any]:
    return {
        "id": ident,
        "title": f"Story {ident}",
        "source": "A Source",
        "byline": "A Source",
        "deck": "",
        "kind": "article",
        "url": f"https://example.invalid/{ident}",
        "body": [
            paragraph(f"Block {n} of {ident}, long enough to be a real paragraph of prose.")
            for n in range(blocks)
        ],
    }


def material(*items: dict[str, Any]) -> dict[str, Any]:
    return {"schema": 1, "name": "test", "blurb": "", "sections": [], "items": list(items)}


def unplaced_day() -> tuple[dict[str, Any], Any]:
    """A day whose fifth story is placed on no page: five thin stories.

    Page one is the front and takes one story; the second sheet is a briefs page and takes three
    (`archetypes.MAX_ITEMS_PER_PAGE`), and the close is the third. The fifth story has nowhere to
    go. This is a placement the day really cannot make — not a story that could have printed and
    was left out.
    """
    day = material(*(story(f"thin{index}", 2) for index in range(5)))
    sequence = plan_shapes(day, ("a4",))["a4"]
    assert sequence.unplaced == ("thin4",), "the premise: the day places 'thin4' on no page"
    return day, sequence


def printed(plan: dict[str, Any], item: str) -> list[dict[str, Any]]:
    """The pages that print `item`, by the plan's own record of which item a page carries."""
    return [page for page in plan["pages"] if page.get("item") == item and page.get("regions")]


# --- 1. A story the sequence placed nowhere does not print -------------------------------------


def test_a_story_the_sequence_placed_nowhere_is_held_and_not_printed() -> None:
    """Falsifier 1: the fourth thin story has no sheet, so it does not print and it is recorded."""
    day, sequence = unplaced_day()
    plan = surface_plan(build_intent(day, shape="a4", sequence=sequence), shape="a4")

    assert printed(plan, "thin4") == [], "the paginator does not print what the day did not place"
    for placed in ("thin0", "thin1", "thin2", "thin3"):
        assert printed(plan, placed), f"{placed} is placed and prints"

    (held,) = [row for row in plan["held"] if row["item"] == "thin4"]
    assert held["reason"]["code"] == "held.not-in-this-edition", "held, with a product code"
    params = held["reason"]["params"]
    assert params["blocks"] == 2, "the number of blocks the story carries"
    assert params["why"] == "placed on no page", "and why it is not in the edition"
    assert params["pages"] == len(sequence.pages), "against the sheets the day planned"
    # The close page is where a held story is stated: the record reaches the reader's paper.
    close = next(page for page in plan["pages"] if page["role"] == "close")
    assert any(row.get("title") == "Story thin4" for row in close["list"]), (
        "the story the edition does not carry is named on its last page"
    )


def test_the_hold_states_the_placement_and_not_only_that_it_did_not_fit() -> None:
    """The reason is the day's, not the paginator's.

    Before this fix the paginator measured stories the sequence had never placed and held them for
    length (`held.needs-block`, a page cost against a budget) — the cost was a symptom of the
    placement. The code says which cause it was.
    """
    day, sequence = unplaced_day()
    plan = surface_plan(build_intent(day, shape="a4", sequence=sequence), shape="a4")

    (held,) = [row for row in plan["held"] if row["item"] == "thin4"]
    assert held["reason"]["code"] == "held.not-in-this-edition"
    assert "needs-block" not in str(held), "the fit of a story the day never placed is not a reason"


# --- 2. A pin resolves against the sequence's items -------------------------------------------


@pytest.mark.parametrize("what", ["lead", "must-print"])
def test_a_pin_naming_a_story_the_sequence_placed_nowhere_refuses_with_both_names(
    what: str,
) -> None:
    """Falsifier 2: never printed anyway. Both names: the story, and the stories that offer."""
    day, sequence = unplaced_day()
    pin = Pin(lead="thin4", at=AT) if what == "lead" else Pin(must_print=("thin4",), at=AT)

    with pytest.raises(PinRefused) as refused:
        build_intent(day, shape="a4", sequence=sequence, pin=pin)

    params = refused.value.params
    assert params["pin"] == {"what": what, "value": "thin4", "at": AT}, "the pin names itself"
    assert params["story"]["title"] == "Story thin4", "the story, by the name a reader knows"
    assert params["story"]["source"] == "A Source"
    assert params["offered"] == {"placed": ["thin0", "thin1", "thin2", "thin3"]}, (
        "and what the edition could print: the stories the day placed"
    )
    assert "Story thin4" in str(refused.value), "the refusal reads as a sentence"


# --- 3. A pin naming a placed story still leads, and still prints ------------------------------


def test_a_pin_naming_a_story_the_day_places_still_leads_and_still_prints() -> None:
    """Falsifier 4, both directions, on the same day: the pin decides, and nothing is dropped."""
    day = material(
        story("long", 60),
        story("mid", 14),
        story("third", 18),
        story("thin1", 3),
        story("short", 2),
    )
    sequence = plan_sequence(profile_material(day), ALL_PAGES, pages=5)
    placed = {item for page in sequence.pages for item in page.items}
    assert {"long", "mid", "thin1"} <= placed, "the premise: the day places every story here"

    contract = build_intent(day, shape="a4", sequence=sequence, pin=Pin(lead="mid", at=AT))
    plan = surface_plan(contract, shape="a4")

    assert plan["lead"]["item"] == "mid", "a pin naming a placed story still leads"
    assert printed(plan, "mid"), "and it prints: the pin is not honoured by a head alone"
    assert plan["held"] == [], "a day that places everything holds nothing"
    assert printed(plan, "long"), "the story the sequence opened on still prints too"


def test_no_pin_and_no_unplaced_story_prints_what_it_printed() -> None:
    """The inert case: a day the sequence places whole is untouched by this fix."""
    day = material(
        story("long", 60),
        story("mid", 14),
        story("third", 18),
        story("thin1", 3),
        story("short", 2),
    )
    sequence = plan_shapes(day, ("a4",))["a4"]
    assert sequence.unplaced == (), "the premise: this day places every story"

    plan = surface_plan(build_intent(day, shape="a4", sequence=sequence), shape="a4")

    assert plan["held"] == []
    assert {page["item"] for page in printed(plan, "long") + printed(plan, "mid")} == {
        "long",
        "mid",
    }


# --- The allowance is arithmetic about the material, not about the item count ------------------


def test_a_two_story_day_of_two_hundred_and_six_blocks_earns_the_sheets_it_needs() -> None:
    """`pages_for` is bounded by blocks, not by the item count: two long stories are not two pages.

    The formula was `min(len(printable), ceil(blocks / MIN_PAGE_BLOCKS), EDITION_PAGES_MAX)`.
    Bounded by the item count, a two-item day got **2** sheets however much it carried; the close
    spends one, so one content sheet held 206 blocks of story and the other story was placed
    nowhere.
    """
    day = material(story("lede", 200), story("second", 6))
    profiles = profile_material(day)

    assert pages_for(profiles) >= 13, "14 content sheets plus the close, not 2"
    sequence = plan_shapes(day, ("a4",))["a4"]
    assert sequence.unplaced == (), "every story of this day is placed"
    plan = surface_plan(build_intent(day, shape="a4", sequence=sequence), shape="a4")
    assert printed(plan, "lede") and printed(plan, "second"), "and both print"


def test_a_two_story_day_of_twelve_blocks_still_earns_a_small_edition() -> None:
    """The floor and the cap behave: a sparse day is small, and it is not padded to fill the cap."""
    day = material(story("a", 6), story("b", 6))
    profiles = profile_material(day)

    # The floor is the smallest edition: a front and one page after it, plus the close the plan
    # states — `MIN_EDITION_PAGES - 1`. One content sheet would be a front page and nothing else.
    assert pages_for(profiles) == 3, "two content sheets plus the close: the floor, not the cap"
    sequence = plan_shapes(day, ("a4",))["a4"]
    assert len(sequence.pages) <= 4, "a sparse day's plan is a sheet or two, not a padded paper"
    plan = surface_plan(build_intent(day, shape="a4", sequence=sequence), shape="a4")
    assert len([page for page in plan["pages"] if page.get("regions")]) <= 3
    assert printed(plan, "a") and printed(plan, "b"), "and both thin stories still print"


# --- The front is page one, and the charge follows the role, not the number --------------------


def mixed_day() -> tuple[Any, dict[str, Any]]:
    """The tracked fixture the audit reads, through the call the slice and the worker make."""
    source = json.loads((FIXTURES / "mixed-day.json").read_text())
    sequence = plan_shapes(source, ("a4",))["a4"]
    contract = build_intent(source, shape="a4", sequence=sequence)
    return contract, surface_plan(contract, shape="a4")


def snapshot_material(name: str) -> dict[str, Any] | None:
    """A corpus day from the private freeze, or `None` when this checkout has no corpus."""
    path = FREEZE / name / "material.json"
    return json.loads(path.read_text()) if path.exists() else None


def test_the_front_is_page_one_and_page_one_is_the_front() -> None:
    """Falsifier A, on the day the audit read: its front sat on page **two**.

    `mixed-day` A4 printed page 1 as a `reading` page (364.5px) and labelled page 2 — the page the
    deferred plate moved the item's first block to — the `front`, where a one-column front's room
    of 424.6px was set against 1324.4px of reading ink. A plan has one front, and it is the sheet
    the paper opens on.
    """
    _contract, plan = mixed_day()

    assert plan["pages"][0]["role"] == "front", "the paper opens on its front"
    assert [page["number"] for page in plan["pages"] if page["role"] == "front"] == [1], (
        "one front, and it is page one"
    )
    # The head the reader draws for the opening is on that page, at the display step it charges.
    assert plan["pages"][0]["regions"][0]["head"]["step"] == "display"


def test_every_paper_of_the_corpus_opens_on_its_front_page() -> None:
    """Falsifier A over the four snapshots, both shapes: `directory` and `sparse` had no front."""
    checked = 0
    for name in ("long-read", "image-heavy", "directory", "sparse"):
        source = snapshot_material(name)
        if source is None:
            continue
        for shape in ("a4", "phone"):
            plan = surface_plan(
                build_intent(source, shape=shape, sequence=plan_shapes(source, (shape,))[shape]),
                shape=shape,
            )
            roles = [page["role"] for page in plan["pages"]]
            assert roles[0] == "front", (name, shape, roles[:3])
            assert roles.count("front") == 1, (name, shape, "one front per paper")
            assert "front" not in roles[1:], (name, shape, roles)
            checked += 1
    if not checked:
        pytest.skip("harness-local/freeze is absent: no corpus in this checkout")


def test_capacity_is_the_roles_and_no_number_can_contradict_it() -> None:
    """Falsifier B: the grid's authors are the role and the stance's candidates, and nothing else.

    The number is gone from the signature rather than merely ignored, because a parameter a caller
    can pass is an author a caller can pick: `capacity_for(box, "front", 2)` charged a front 424.6px
    and the page it named drew a reading page's 1324.4px (`TASK-DK0347`).
    """
    for function in (furniture.capacity_for, furniture.page_grid, furniture.grid_columns):
        assert "number" not in inspect.signature(function).parameters, function.__name__

    contract, _plan = mixed_day()
    front = furniture.capacity_for(contract.box, "front")
    reading = furniture.capacity_for(contract.box, "reading")
    assert front < reading, "a front is one wide column; a reading page is the stance's count"
    assert furniture.capacity_for(contract.box, "front") == front, "and no number can move it"


def test_every_page_prints_inside_the_room_its_own_role_charges() -> None:
    """Falsifier B, as the audit asks it: the ink of a page against the charge for its role.

    This is `79bc097e`'s finding written as an assertion: `p2 (front) uses 1324.4 of 424.6`. On the
    day the audit read, every page now fits; the one page that states no regions (the index sheet)
    is not asked.
    """
    contract, plan = mixed_day()
    checked = 0
    for page in plan["pages"]:
        if not page.get("regions"):
            continue
        capacity = furniture.capacity_for(contract.box, page["role"])
        assert page["used_px"] <= capacity, (
            f"p{page['number']} ({page['role']}) uses {page['used_px']} of {capacity}"
        )
        checked += 1
    assert checked >= 6, "the premise: the day prints pages"


# --- The page's own unit, and the crown it keeps ----------------------------------------------


def plans_of_the_corpus() -> list[tuple[str, str, Any, dict[str, Any]]]:
    """Every corpus paper: (snapshot, shape, contract, plan). Empty with no corpus."""
    made = []
    for name in ("long-read", "image-heavy", "directory", "sparse"):
        source = snapshot_material(name)
        if source is None:
            continue
        for shape in ("a4", "phone"):
            sequence = plan_shapes(source, (shape,))[shape]
            contract = build_intent(source, shape=shape, sequence=sequence)
            made.append((name, shape, contract, surface_plan(contract, shape=shape)))
    return made


def test_every_page_states_the_unit_it_is_measured_and_drawn_in() -> None:
    """Falsifier A: `row_px` and `font_px` on the page row, and one unit per paper.

    A reader that inferred its row from the edition's type spec drew a different paper than the
    paginator priced; the page states its own. The pair is `furniture.page_unit`'s, so a role that
    draws at another size changes one function and this test follows it.
    """
    made = plans_of_the_corpus()
    if not made:
        pytest.skip("harness-local/freeze is absent: no corpus in this checkout")
    for _name, _shape, contract, plan in made:
        units = {(page["font_px"], page["row_px"]) for page in plan["pages"]}
        assert len(units) == 1, "one paper, one unit: the plan states a pair, not a page's guess"
        font, row = units.pop()
        assert row == round(font * contract.box.line_h, 2), (
            "the row is the font the role draws at times the paper's leading factor"
        )
        for page in plan["pages"]:
            if not page.get("regions"):
                continue
            # The rows the page's own capacity allocates, in its own unit: the ink never exceeds
            # them by a row. `long-read` A4 p1 is the arithmetic the brief asks about — 405.9px of
            # ink over **18** allocated rows is 22.55, this page's own 22.5, and the audit's 24.0
            # came from dividing by the *drawn* ink (816.2 = 34 rows of body **plus** the crown's
            # 180px and the head), not by a row unit.
            rows = int(furniture.capacity_for(contract.box, page["role"]) // row)
            assert page["used_px"] <= rows * row + row, (
                f"{_name} {_shape} p{page['number']} ({page['role']}): {page['used_px']}px of ink "
                f"into {rows} rows of {row}"
            )


def test_the_crown_is_the_nameplate_and_the_dateline_and_the_reserve_pays_it() -> None:
    """Falsifier B: the crown's rows come from the crown, not from a difference of reserves.

    The two reserves are a difference, and a reading page has no crown, so the difference is the
    nameplate **and** the dateline while the reserve held only the first: `mixed-day` A4 drew its
    crown 187.6px against a 173.1px reserve and the dateline sat 7.6px into the body. The crown's
    own number is `furniture.crown_px` — the difference plus the caption line — and the front's
    reserve now charges that line.
    """
    contract, plan = mixed_day()
    box = contract.box
    front = plan["pages"][0]

    assert box.dateline_px > 0, "the premise: this paper's stance states a caption step"
    crown = furniture.crown_px(box)
    assert crown == pytest.approx(
        (box.furniture_front - box.furniture_reading) + box.dateline_px
    ), "the nameplate and the dateline, not their difference"
    assert crown > box.furniture_front - box.furniture_reading, (
        "a crown that equals the difference omits the dateline: 188.1 against 173.1 here"
    )
    # The reserve pays for the crown, so no part of it shares a row with the body's first line.
    assert furniture.reserve(box, "front") - box.furniture_front >= box.dateline_px - 1e-6
    # The rows the plan states hold the crown, rounding up: a reserve that rounds down overlaps.
    assert front["masthead_rows"] * front["row_px"] >= crown - 0.5
    assert front["masthead_px"] == round(front["masthead_rows"] * front["row_px"], 1)
    assert front["masthead_rows"] >= 8, "one more row than the difference gave: 9 against 8"
    # No page but the front has a crown at all.
    assert [page["masthead_rows"] for page in plan["pages"][1:]] == [0] * (len(plan["pages"]) - 1)


# --- The index names the sheets whose regions open the piece ----------------------------------


def index_openings(plan: dict[str, Any]) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    """(the sheets whose regions open a piece, the (item, page) the index lists), from the rows."""
    from app.composition.intent.contract import EDITION_PAGES

    opens: list[tuple[int, str]] = []
    seen: set[str] = set()
    for page in plan["pages"]:
        if page["role"] in EDITION_PAGES:
            continue
        for region in page.get("regions") or ():
            title = str((region.get("blocks") or {}).get("title") or "")
            item = str(region.get("item") or "")
            if title and item and item not in seen:
                seen.add(item)
                opens.append((int(page["number"]), item))
    listed = [(int(row["page"]), str(row["item"])) for row in plan["index"]["inside"]]
    return opens, listed


def test_every_listing_names_a_sheet_whose_region_opens_that_piece() -> None:
    """Falsifier (a): the folio is derived from the page rows, never from the index itself.

    `mixed-day` A4 prints item-01's opening as a **region** at the foot of page 3, while page 3's
    own `segment` is item-00's. Read from the segments, the index listed pages 1, 4, 5, 6 — every
    folio after the lead one late — so this derives the answer from the regions and compares.
    """
    _contract, plan = mixed_day()
    opens, listed = index_openings(plan)

    assert listed == opens, f"the index lists {listed}, the sheets open {opens}"
    by_page = {page["number"]: page for page in plan["pages"]}
    for page, item in listed:
        titles = [
            str((region.get("blocks") or {}).get("title") or "")
            for region in by_page[page].get("regions") or ()
            if str(region.get("item") or "") == item
        ]
        assert any(titles), f"page {page} names {item} and its regions print no title for it"


def test_the_index_lists_every_opening_sheet_and_no_other() -> None:
    """Falsifier (b): the count is the openings, on every paper of the corpus."""
    made = plans_of_the_corpus()
    if not made:
        pytest.skip("harness-local/freeze is absent: no corpus in this checkout")
    for name, shape, _contract, plan in made:
        if not any(page["role"] == "index" for page in plan["pages"]):
            continue
        opens, listed = index_openings(plan)
        assert len(listed) == len(opens), (name, shape, listed, opens)
        assert [page for page, _item in listed] == [page for page, _item in opens], (name, shape)


def test_renumbering_moves_every_folio_with_its_sheet() -> None:
    """Falsifier (c): insert a sheet, reflow the folios, and no row keeps an old number.

    The numbers are the sheets' own, so a page inserted at the front moves every listing by one and
    the index never names a sheet that does not open the piece it lists.
    """
    from app.composition.intent.contents import attach

    contract, plan = mixed_day()
    pages = [dict(page) for page in plan["pages"]]
    # A sheet inserted after page 1: every sheet after it is renumbered, and every folio with them.
    pages.insert(1, {**pages[0], "number": 2, "role": "reading", "regions": [], "index": None})
    for offset, page in enumerate(pages):
        page["number"] = offset + 1
    record = attach(pages, contract)

    moved = {int(row["page"]) for row in record["inside"]}
    _opens, listed = index_openings({**plan, "pages": pages, "index": record})
    assert listed == _opens, "every listing names the sheet whose region opens it, after the reflow"
    assert min(moved) == 1 and max(moved) >= 4, moved
    # And the numbers are the sheets' own: no listing names the inserted sheet, which opens nothing.
    assert 2 not in moved, "the inserted sheet opens no piece, so nothing lists it"
