"""DK0291 phase 1: the invariants a multi-item edition must not break.

The edition prints one item today (`long-read` holds three of four). Before the sequence can place
more, the two rules that make one-item composition safe must be pinned, because they are the ones
an edition of several stories is most likely to break:

* a **fold never merges two stories** — the page would print one story under another's head, which
  is the reason the fold is restricted to one piece in the first place;
* a page's **identity is its own piece's**, so a height measured for one page cannot be filed under
  a page that prints two.

The last test records today's behaviour — one item printed, the rest held with a reason — so the
change that prints them is visible in the suite rather than assumed.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.composition.intent import build_intent, surface_plan
from app.composition.intent.folding import candidate_key, earn_pages
from app.composition.intent.geometry import A4
from tests._fold_support import fit_with, folded, stated, thin
from tests._goldens import ONE_ITEM, digest
from tests._multi import day, filling_lead, item

FREEZE = Path(__file__).resolve().parents[2] / "harness-local" / "freeze"


def two_stories() -> dict[int, tuple[str, str, str | None]]:
    """Page 1 holds story A's two blocks, page 2 the thin first block of story B."""
    return {
        0: ("A", "section", "Story A"),
        1: ("A", "section", "Story A"),
        2: ("B", "section", "Story B"),
    }


def test_a_fold_never_merges_two_stories():
    """The invariant: a fold across stories is refused, and the record says why."""
    earned = earn_pages(fit_with((30.0,)), owner=two_stories(), box=A4)

    assert [page.blocks for page in earned.pages] == [(0, 1), (2,)], "two stories stay two pages"
    assert folded(earned) == [], "no page may merge two stories"
    record = thin(earned)[0]
    assert record.params["why"] == (
        "its piece was opened on another page: a fold moves a break mid-story"
    )
    assert record.params["page"] == 2


def test_a_merged_page_of_two_stories_is_not_the_page_either_story_printed():
    """A height filed for one page cannot verify a page that prints two: the keys differ."""
    first = stated((0, 1), head=("A", "", ""))
    second = stated((2,), head=("B", "", ""))

    merged = candidate_key(first.merged_with(second))
    assert merged != candidate_key(first), "the merge is not the page story A printed"
    assert merged != candidate_key(second), "and it is not the page story B printed"



def test_a_one_item_plan_prints_byte_for_byte_what_it_printed():
    """The refactor's proof: `Page.item` changes what a reader resolves, not what a page says."""

    for (snapshot, shape), sha in ONE_ITEM.items():
        path = FREEZE / snapshot / "material.json"
        if not path.exists():
            pytest.skip(f"harness-local/freeze/{snapshot} is absent: no corpus in this checkout")
        frozen = json.loads(path.read_text())
        contract = build_intent({**frozen, "items": [frozen["items"][0]]}, shape=shape)
        plan = surface_plan(contract, shape=shape)
        assert digest(plan) == sha, (
            f"{snapshot} {shape}: the plan changed by more than the item name"
        )
        assert {page.item for page in contract.pages} == {contract.lead.item}, (
            "every page of a one-item edition belongs to that item"
        )








def test_a_non_lead_story_prints_in_one_page_set_and_its_records_name_it():
    """One placement, one envelope: a story's pages, and every page its records name, are its own.

    The defect this pins: a story placed after another was cut at its own page one, so the
    records it earned named pages 1 and 2 — the lead's pages — while the story printed on pages
    5 and 6. The ledger then read a continuation against a page holding another story's block.
    Phone is where it broke, so phone is where it is asserted (TASK-DK0300).
    """
    path = FREEZE / "long-read" / "material.json"
    if not path.exists():
        pytest.skip("harness-local/freeze/long-read is absent: no corpus in this checkout")
    frozen = json.loads(path.read_text())
    # Either shape may print one story: which one does is the page-cost rule's answer, and it
    # moves as the rules do (TASK-DK0300 made the editor hold a story rather than cut it;
    # TASK-DK0314 freed a page's worth of promotion). The boundary is exercised by whichever
    # shape prints two, and the test refuses to pass vacuously.
    exercised = 0
    for shape in ("a4", "phone"):
        contract = build_intent(frozen, shape=shape)
        printed = [page for page in contract.pages if page.blocks]
        stories = dict.fromkeys(page.item for page in printed)
        if len(stories) > 1:
            exercised += 1
            _assert_one_page_set_per_story(contract, printed, stories)
    assert exercised, "some shape prints more than one story: the boundary is exercised"


def _assert_one_page_set_per_story(contract, printed, stories) -> None:
    """A story prints on one run of pages, and every record it earned names its own."""
    for story_item in stories:
        numbers = [page.number for page in printed if page.item == story_item]
        assert numbers == list(range(numbers[0], numbers[0] + len(numbers))), (
            f"{story_item} prints on one run of pages, not a set: {numbers}"
        )

    # Every continuation names two pages, and those are the two pages its block prints on, in one
    # story: a block index belongs to one body, so a pair that crosses stories names another
    # story's block (the defect). The ledger asks the same question of the plan (TASK-DK0300).
    by_number = {page.number: page for page in printed}
    continuations = [f for f in contract.findings if f.code == "paragraph.continued"]
    assert continuations, "the corpus continues a paragraph: the record exists to be checked"
    for finding in continuations:
        block = finding.params["block"]
        first = by_number[finding.params["from_page"]]
        second = by_number[finding.params["to_page"]]
        assert first.item == second.item, f"block {block}: one continuation, one story"
        assert block in first.blocks and block in second.blocks, (
            f"block {block}: it prints on both pages the record names, "
            f"{first.blocks} and {second.blocks}"
        )
        asserts = [
            page.number
            for page in printed
            if page.item == first.item and block in page.blocks
        ]
        assert asserts == [first.number, second.number], (
            f"block {block} prints on exactly the pair named: {asserts}"
        )


def test_a_devices_range_is_inside_its_own_items_body():
    """The invariant `devices.BlockRange` promises: a device cites its own item's blocks."""
    from app.composition.intent.contract import check_contract

    material = day(item("b", blocks=6), item("a", blocks=1))
    contract = build_intent(material)

    for name, devices in contract.item_devices.items():
        body = next(row["body"] for row in material["items"] if row["id"] == name)
        for device in devices.values():
            span = getattr(device.payload, "range", None)
            if span is not None:
                assert 0 <= span.start < len(body), (name, device, span)
    assert check_contract(contract, material) == []


def test_a_two_item_day_prints_item_as_first_paragraph_under_item_as_head():
    """The corruption case, live: the *text* is resolved through `Page.item`."""
    from app.composition.intent.contract import check_contract, reconciled
    from app.composition.intent.plan import _blocks

    material = day(item("b", blocks=6), item("a", blocks=1))
    contract = build_intent(material)

    (page,) = [row for row in contract.pages if row.item == "item-a"]
    assert [row["text"] for row in _blocks(page, contract)] == [
        item("a", blocks=1)["body"][0]["text"]
    ]
    assert page.head[0] == "Story a"
    assert check_contract(contract, material) == [], "the ranges are A's own"
    assert reconciled(contract, plan=surface_plan(contract)) == [], "and so is the ledger"


def test_a_story_that_does_not_fit_whole_is_held_with_its_cost():
    """Falsifier 4: a story too long to finish is never the lead, and is held with its numbers.

    The cap-and-tail rule is gone (TASK-DK0300): a lead that cannot finish is not a lead, so the
    next-ranked story takes the head and the long one is held with the pages it needed.
    """
    contract = build_intent(day(filling_lead(), item("next", blocks=2)))

    assert contract.lead.item == "item-next", "the story that fits whole takes the head"
    (held,) = contract.held
    assert held.reason.code == "held.needs-block", held.reason.code
    assert held.reason.params["pages"] > held.reason.params["budget"]
    assert held.reason.params["remaining"] >= 0
    assert {page.item for page in contract.pages if page.role != "close"} == {"item-next"}


def test_a_thin_day_says_it_is_thin_instead_of_repeating_stories():
    """A day under the floor is named, not padded."""
    contract = build_intent(day(item("thin", blocks=1)))

    assert "edition.under-floor" in [finding.code for finding in contract.findings]
    assert len(contract.pages) < 4, "nothing was invented to reach the floor"


def test_an_item_whose_first_block_is_a_picture_prints_it_under_its_own_head():
    """The picture opens its item's page, below that item's head."""
    pictures = item("pics", blocks=3)
    pictures["body"] = [
        {"kind": "image", "url": "https://i.example/pics.jpg", "alt": ""},
        *pictures["body"],
    ]
    contract = build_intent(day(item("lead", blocks=8), pictures))

    opening = next(page for page in contract.pages if page.item == "item-pics")
    assert opening.blocks[0] == 0, "the item's own first block is the picture"
    assert opening.head[0] == "Story pics"
    assert opening.role != "front", "only page one is the front"


def test_every_page_states_the_blocks_of_its_own_item():
    """A page's indices index ONE item: every block is inside the body the page declares.

    The half of this guard that can fail here is the bound: the plan and the contract state the
    same page's blocks, and every index must be inside the body of the page's own item. The other
    half - the stated set against a drawing's `data-block` set - cannot be tested against a DOM a
    test writes from the plan, because it agrees by construction; the identity test in
    `test_slice_build_cache` is what caught the class, on digests rather than ids.
    """
    from app.composition.intent.contract import check_contract

    material = day(item("b", blocks=6), item("a", blocks=1))
    contract = build_intent(material)
    bodies = {str(row["id"]): list(row.get("body") or ()) for row in material["items"]}

    assert len({page.item for page in contract.pages}) > 1, "the case needs a multi-item plan"
    for page in contract.pages:
        if not page.blocks:
            continue
        own = bodies[page.item or contract.lead.item]
        assert max(page.blocks) < len(own), (page.number, page.item, page.blocks, len(own))
    assert check_contract(contract, material) == [], "each page's indices are its own item's"
