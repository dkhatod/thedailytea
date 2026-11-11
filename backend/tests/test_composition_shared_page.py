"""The page that takes the next story's opening: the producer's six falsifiers (TASK-DK0341).

The edition moves in three movements (the owner's ruling): a page that ends short is the room the
next story's head was for, and a page that takes it carries **two placements**. This module is the
first commit that makes a page hold more than one piece, so it asserts the six falsifiers the owner
set, in the owner's order — and it says where one of them cannot hold, with the number.

Falsifier 1 is worded "Σ free across the edition falls". A move cannot do that: Σ free is
`Σ capacity - Σ used`, and a placement moved from one page to another leaves `Σ used` unchanged.
`test_air_moved_and_the_number_says_so` measures it and asserts conservation, then asserts the
number that **does** fall: the pages that could not take an opening. An improvement that costs
something elsewhere is not an improvement; an improvement that is arithmetically impossible is a
wrong falsifier, and the measurement is how a reviewer tells the two apart.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from app.composition.intent import build_intent, furniture, surface_plan
from app.composition.intent.boxes import OverfullPlan, refuse_overfull
from app.composition.intent.contract import Page
from app.composition.intent.geometry import box as page_box
from app.composition.intent.heads import head_digests, printed_head, text_digest
from app.composition.intent.opening import block_px, part_px
from app.composition.intent.placement import grid_of, place_item
from app.composition.intent.voice import plan_shapes
from tests.test_composition_two_items import two_items

FREEZE = Path(__file__).resolve().parents[2] / "harness-local" / "freeze"
SHAPES = ("a4", "phone")


def edition(snapshot: str, shape: str) -> tuple[Any, dict[str, Any]]:
    """The edition this engine prints for a frozen day, with the sequence that names its pages."""
    path = FREEZE / snapshot / "material.json"
    if not path.exists():
        pytest.skip(f"harness-local/freeze/{snapshot} is absent: no corpus in this checkout")
    material = json.loads(path.read_text())
    sequence = plan_shapes(material, (shape,))[shape]
    contract = build_intent(material, shape=shape, sequence=sequence)
    return contract, surface_plan(contract, shape=shape)


def frozen(snapshot: str) -> dict[str, Any]:
    return json.loads((FREEZE / snapshot / "material.json").read_text())


def sigma_free(pages: tuple[Page, ...], box: Any) -> float:
    """`sum(capacity_for(box, role, number) - used_px)` over the pages that carry regions."""
    return sum(
        furniture.capacity_for(box, page.role, page.number) - page.used_px
        for page in pages
        if page.blocks or page.repeats
    )


#: The field a page states each record in, by the record's code: one name per fact.
FIELDS = {
    "page.opening-shared": "opening_shared",
    "page.opening-handed": "opening_handed",
    "page.opening-declined": "opening_refused",
}


def records(plan: dict[str, Any], code: str) -> list[dict[str, Any]]:
    """The pages' own records of the move, each on the page that states it."""
    field = FIELDS[code]
    return [
        page[field]["params"]
        for page in plan["pages"]
        if page.get(field, {}).get("code") == code
    ]


def test_the_share_rule_prices_the_part_that_prints():
    """Turn D: the rule charges the part on the page, never the whole block.

    Two facts, both measured on the real unit, so a future reader cannot re-introduce the
    whole-block charge that refused page 13: a continued paragraph's tail is **less** than its
    block, and a picture is priced at the box the page draws.
    """
    material = frozen("long-read")
    sequence = plan_shapes(material, ("a4",))["a4"]
    item = material["items"][0]
    unit = place_item(
        item, item["body"], material["items"], 0, material, shape="a4", sequence=sequence
    )
    (tail,) = [row.params for row in unit.findings if row.code == "paragraph.continued"][:1]
    block = int(tail["block"])
    whole = block_px(unit, block)
    price, basis = part_px(unit, block, int(tail["to_page"]))
    assert basis == "paragraph-tail", basis
    assert price == pytest.approx(whole - float(tail["height_px"])), (price, whole)
    assert price < whole, "the tail is not the block: this is the charge the rule used to make"
    # A picture prints at the box the page declares for it, not at its source height.
    drawn, drawn_basis = part_px(unit, block, None, ((block, 120.0, 300.0),))
    assert (drawn, drawn_basis) == (120.0, "picture-drawn")


def test_a_page_that_cannot_pay_its_own_last_part_still_refuses():
    """The other direction: the refusal names both stories and the part's own price."""
    _contract, plan = edition("long-read", "a4")
    refused = [page for page in plan["pages"] if page.get("opening_refused")]
    share_rule = [
        page
        for page in refused
        if page["opening_refused"]["params"]["why"].endswith("own last part")
    ]
    assert share_rule, [page["number"] for page in refused]
    for page in share_rule:
        said = page["opening_refused"]["params"]
        assert said["next_item"] and said["next_item"] != page["item"], said
        assert said["own_last_px"] > 0 and said["own_last_basis"] in {
            "picture-drawn",
            "paragraph-tail",
            "whole",
        }, said
        room_after = said["free_px"] - said["needed_px"]
        assert room_after < said["own_last_px"], "it refused because the room did not pay the part"


def test_one_page_takes_the_next_storys_opening():
    """The producer's premise: on `long-read` A4, page 6 ends 437.0 short and takes the opening."""
    contract, plan = edition("long-read", "a4")
    mixed = [page for page in contract.pages if page.extra]
    assert len(mixed) == 1, [page.number for page in mixed]
    (sharing,) = mixed
    assert sharing.number == 6, sharing.number
    (opening,) = sharing.extra
    assert opening.item != sharing.item, "the opening is another story's material"
    assert opening.opens, "a piece that opens here opens here"
    assert opening.blocks and opening.ranges, "it carries words, and the ranges that name them"
    row = next(page for page in plan["pages"] if page["number"] == sharing.number)
    assert [placed["item"] for placed in row["placements"]] == [sharing.item, opening.item]


def test_both_pages_state_the_move():
    """Falsifier 2: the page that hands air and the page that takes it each say so."""
    _contract, plan = edition("long-read", "a4")
    (shared,) = records(plan, "page.opening-shared")
    (handed,) = records(plan, "page.opening-handed")
    assert shared["page"] == 6 and shared["next_item"] == handed["item"]
    assert handed["page"] == 7 and handed["to_page"] == 6
    assert handed["blocks"] == shared["blocks"], "both records name the rows that moved"
    assert shared["free_px"] > shared["free_after_px"] > 0, "the foot it left, and what it kept"
    assert handed["px"] == shared["used_px"], "one number for the move, on both pages"


def test_the_refusal_carries_its_four_numbers():
    """Falsifier 3: a page that could not take the opening says what it needed and what it had.

    **Re-fixtured, and the defect that moved it.** This read `long-read` A4, where p13 used to
    decline with 683.1px free and now *takes* the opening: charging the front's display head
    (180.0px where 45 was reserved) and the measured 0.473em factor removed the invented air that
    made the decline necessary, so that day states no refusal at all and the assertion had no
    witness. `image-heavy` A4 has both halves, and they are the two different refusals:
    p8 declines with the room rule and states its four numbers on `opening_refused`, and p11 ends
    1004.5px short of the capacity it was given with a story after it and states them on `step`.
    """
    _contract, plan = edition("image-heavy", "a4")
    steps = [
        page for page in plan["pages"]
        if (page.get("step") or {}).get("code") == "page.next-story-refused"
    ]
    assert steps, "the day has a page that ends short with another story after it"
    for page in steps:
        step = page["step"]
        assert step["needed_px"] > 0, step
        assert step["room_px"] > step["free_px"] >= 0, step
        assert 0 <= step["share"] <= 1, step
        assert step["next_item"] and step["next_item"] != page["item"], step
    assert [page["number"] for page in steps] == [11], [page["number"] for page in steps]
    declined = [page for page in plan["pages"] if (page.get("opening_refused") or {}).get("params")]
    assert [page["number"] for page in declined] == [8], [page["number"] for page in declined]
    told = declined[0]["opening_refused"]["params"]
    assert told["needed_px"] > 0 and told["free_px"] >= 0 and told["own_last_px"] > 0
    assert told["next_item"] != declined[0]["item"]
    assert told["why"].startswith("the room would not pay the opening")


def test_both_heads_on_a_mixed_page_name_their_own_item():
    """Falsifier 4: per placement, never per page. Neither head may name the other's story."""
    contract, plan = edition("long-read", "a4")
    titles = {str(row["id"]): str(row.get("title") or "") for row in contract.source["items"]}
    row = next(page for page in plan["pages"] if len(page.get("placements") or ()) > 1)
    mine, opening = row["placements"][0], row["placements"][1]
    # The page's own head names its own piece where it opens one, and its running title always
    # does; neither may name the story that starts later on the same sheet.
    assert row["regions"][0]["blocks"]["title"] in ("", titles[mine["item"]])
    assert row["running_title"] != titles[opening["item"]]
    assert opening["head"][0] == titles[opening["item"]], opening["head"]
    assert opening["head"][0] != titles[mine["item"]]
    assert opening["item"] != mine["item"]


def test_a_page_handed_an_opening_states_that_opening_head():
    """Gate A: the page that prints a story's title is the page that names it.

    The measured round compares a page's head with the head the browser drew, and the browser reads
    the first head drawn on the sheet: for `long-read` A4 page 6 that is `item-09`'s title, drawn
    in the region the handed opening prints. The page stated the empty digest instead — it said it
    *opened* nothing, which was true of its own piece and false of the page — so the round could
    not bind the page it had drawn (`plan ['e3b0c442…']` against `drawn ['0fe238a1…']`).

    The falsifier is in two directions, and both are here: a page that carries a handed opening
    states **that** opening's head, and a page whose opening was handed **away** claims nothing it
    no longer prints.
    """
    contract, plan = edition("long-read", "a4")
    titles = {str(row["id"]): str(row.get("title") or "") for row in contract.source["items"]}
    rows = {page["number"]: page for page in plan["pages"]}
    receiving = next(page for page in contract.pages if page.extra)
    (opening,) = receiving.extra
    stated = rows[receiving.number]["head"]
    # The head the page states is the head its own second region draws, and the browser's first
    # drawn head is the same three words: one statement, two readers.
    assert stated == [titles[opening.item], "", ""], stated
    assert stated[0] == rows[receiving.number]["regions"][1]["blocks"]["title"]
    assert head_digests(*stated)[0] == text_digest(titles[opening.item])
    assert receiving.head == ("", "", ""), "the page's own piece is a continuation: it prints none"
    # The page that gave the opening away continues a story whose head printed before it.
    giving = next(page for page in contract.pages if page.opening_handed)
    given = giving.opening_handed.params
    assert (given["page"], given["to_page"]) == (giving.number, receiving.number)
    assert "head" not in rows[giving.number], rows[giving.number].get("head")
    assert giving.head == ("", "", "") and not giving.opens


def test_the_head_rule_reads_the_first_head_the_placements_print():
    """`printed_head` is the one statement of which of a page's two heads it prints."""
    contract, _plan = edition("long-read", "a4")
    for page in contract.pages:
        stated = printed_head(page.placements)
        opens = [placed for placed in page.placements if placed.opens]
        assert stated == (opens[0].head if opens else ("", "", "")), page.number
        if not page.extra:
            # A one-piece page is the rule it always was: its own head where it opens a piece.
            assert stated == page.head, page.number


def test_a_page_that_took_the_opening_is_not_a_page_that_refused_one():
    """Falsifier 5's half that can hold before the `movement` row exists (turn C)."""
    _contract, plan = edition("long-read", "a4")
    # **The code this reads changed, and the transition is the fact.** A page that took an opening
    # used to state it inside its `step` code, `page.opening-carried`; the move is now its own
    # record on both pages, `page.opening-shared` (with `page.opening-handed` on the page that gave
    # the rows up). Asserting the retired code would be a test of the previous paper. The teeth are
    # the same: a page that took an opening must not also claim it refused one.
    took = [page for page in plan["pages"] if len(page.get("placements") or ()) > 1]
    assert took, "the day has a page that takes the next story's opening"
    for page in took:
        shared = page.get("opening_shared") or {}
        step = page.get("step") or {}
        assert shared.get("code") == "page.opening-shared", step
        assert shared["params"]["next_item"] in {placed.item for placed in page["placements"][1:]}
        assert (page.get("opening_refused") or {}).get("code") != "page.opening-declined"
        assert step.get("code") != "page.laid-out-short" or len(page.get("placements") or ()) == 1


def test_air_moved_and_the_number_says_so():
    """Falsifier 1, measured: Σ free is **conserved** by a move, and the refusals fall.

    Σ free = Σ capacity - Σ used, and the placement that moved keeps its words. So the arithmetic
    is the point of the test: an owner who wants air removed needs a page removed, and the producer
    that only moves air must not be called a failure for a number no correct producer can move.
    What does move is the count of pages that end short **and could not take the opening**: two on
    this day before the producer, one after it, and the one that gave up the air is a page that
    printed the next story's head instead of white.
    """
    contract, plan = edition("long-read", "a4")
    chosen = grid_of(page_box("a4"), contract.sequence)
    after = sigma_free(contract.pages, chosen)
    (shared,) = records(plan, "page.opening-shared")
    (handed,) = records(plan, "page.opening-handed")
    px = shared["used_px"]
    receiving = next(page for page in contract.pages if page.number == shared["page"])
    giving = next(page for page in contract.pages if page.number == handed["page"])
    # Undo the move on the same pages, and the air is exactly where it was.
    undone = tuple(
        replace(page, used_px=page.used_px - px, extra=())
        if page.number == receiving.number
        else replace(page, used_px=page.used_px + px)
        if page.number == giving.number
        else page
        for page in contract.pages
    )
    assert sigma_free(undone, chosen) == pytest.approx(after), "air moved, and none was removed"
    refused = [
        page
        for page in plan["pages"]
        if (page.get("step") or {}).get("code") == "page.next-story-refused"
    ]
    assert len(refused) == 1, "one page still ends short with another story after it"
    assert shared["free_px"] == pytest.approx(437.0, abs=0.2), shared
    assert shared["free_after_px"] == pytest.approx(437.0 - px, abs=0.2), shared


def test_a_sheet_states_its_movement():
    """Turn C: one movement per sheet, and a showcase that carries nothing says why."""
    _contract, plan = edition("long-read", "a4")
    movements = {page["number"]: page["movement"] for page in plan["pages"]}
    assert set(movements.values()) <= {"showcase", "deeper", "quiet", "close"}, movements
    assert movements[plan["pages"][-1]["number"]] == "close"
    showcase = [number for number, kind in movements.items() if kind == "showcase"]
    carrying = [page["number"] for page in plan["pages"] if len(page.get("placements") or ()) > 1]
    assert carrying == [6], carrying
    assert 6 in showcase, showcase
    for page in plan["pages"]:
        if page["movement"] != "showcase" or len(page.get("placements") or ()) > 1:
            continue
        reason = page["showcase_reason"]
        # Two kinds of showcase, and both say why: one **wanted** an opening and could not pay
        # it, the other is the index, whose job is breadth (TASK-DK0340).
        assert reason["code"] in {"no-opening-to-carry", "page.index"}, reason
        assert reason["note"], "the day's own words, not a code alone"
    deeper = [page for page in plan["pages"] if page["movement"] == "deeper"]
    assert deeper, "a deep page is the paper reading, and this day has one"


def test_a_deeper_page_is_not_a_hole():
    """Falsifier 5, second half: the deep pages read, and the plan does not call that a hole."""
    _contract, plan = edition("long-read", "a4")
    for page in plan["pages"]:
        code = (page.get("step") or {}).get("code")
        if page["movement"] == "deeper":
            assert code != "page.laid-out-short", page["number"]
        if code == "page.deeper":
            assert page["movement"] == "deeper", page["number"]


def test_the_page_states_the_head_step_and_the_nameplate_rows():
    """A reader stops inventing 38px, and stops a silent `mastheadRows: 0`."""
    _contract, plan = edition("long-read", "a4")
    assert plan["pages"][0]["head_px"] > 0
    assert plan["pages"][0]["masthead_rows"] > 0, "the front page reserves its nameplate"
    for page in plan["pages"]:
        # One step per **role**, not one for the paper: a front leads at the display step and an
        # inside page at the title step, and each page states its own box (`head`). Charging 45 for
        # every page was a font size drawn as a height (TASK-DK0352).
        step = furniture.head_step(_contract.box, page["role"])
        assert page["head_px"] == round(step[1], 1), (page["role"], page["head_px"])
        # The box is the region's: `pages[].head` is the three words a sheet prints.
        for region in page.get("regions") or ():
            assert region["head"]["px"] == page["head_px"]
            assert region["head"]["lines"] >= 1
        if page["role"] != "front":
            assert page["masthead_rows"] == 0, page["number"]


def test_the_monotony_record_still_counts_one_shape_and_says_why():
    """Turn C's third leg, measured: the run is **unchanged**, and the producer cannot move it.

    `monotone_runs` reads a page's **grid** — columns and span — and a page that takes the next
    story's opening keeps its grid: the second placement is drawn inside the same two columns. So
    the record is still `{shape: [2, 12], pages: [2..15]}`: fourteen consecutive two-column pages,
    one more than the thirteen the task recorded. Only a page that changes its columns or its span
    can move this number, and that is a stance or a device decision, not a placement.
    """
    _contract, plan = edition("long-read", "a4")
    runs = plan["review"]["monotone"]
    assert runs == [{"shape": [2, 12], "pages": list(range(2, 16))}], runs
    mixed = next(page for page in plan["pages"] if len(page.get("placements") or ()) > 1)
    assert mixed["movement"] == "showcase" and mixed["grid"]["columns"] == 2, mixed["grid"]


def _every_shape() -> list[tuple[str, dict[str, Any]]]:
    """The eight builds: three frozen days on both papers, and the two-item one on both."""
    material = two_items()
    builds: list[tuple[str, dict[str, Any]]] = []
    for snapshot in ("long-read", "image-heavy", "sparse"):
        for shape in SHAPES:
            path = FREEZE / snapshot / "material.json"
            if not path.exists():
                continue
            builds.append((f"{snapshot} {shape}", {**frozen(snapshot), "shape": shape}))
    for shape in SHAPES:
        builds.append((f"two-items {shape}", {**material, "shape": shape}))
    return builds


def test_no_page_is_over_its_box_in_eight_shapes():
    """Falsifier 6: `overflow_px == 0` on every page, and the refusal fires on a doctored plan."""
    checked = 0
    for name, material in _every_shape():
        shape = str(material.pop("shape"))
        many = len(material["items"]) > 2
        sequence = plan_shapes(material, (shape,))[shape] if many else None
        plan = surface_plan(build_intent(material, shape=shape, sequence=sequence), shape=shape)
        over = [
            (page["number"], page["overflow_px"])
            for page in plan["pages"]
            if page["overflow_px"] > 0
        ]
        assert over == [], f"{name}: {over}"
        refuse_overfull(plan)
        checked += 1
    assert checked == 8, checked
    # The refusal is not dead code: a plan whose page states more than its room is refused by name.
    doctored = {"pages": [{"number": 3, "role": "reading", "overflow_px": 12.0}]}
    with pytest.raises(OverfullPlan):
        refuse_overfull(doctored)
