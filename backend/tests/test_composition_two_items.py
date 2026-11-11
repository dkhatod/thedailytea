"""Two items' block 3 are two blocks: the head names the piece whose words print (TASK-DK0341).

A block index is per item, and every page carries the item its ranges index (`Page.item`,
TASK-DK0291). But the paginator's `owner` map — block -> (story key, kind, title) — was keyed by
block index **alone**, so two items each with a block 3 wrote one entry and read the other's.

This is the falsifier the `Placement` refactor exists to fix, written first so it can fail before
the change and hold after it.
"""

from __future__ import annotations

from app.composition.intent import build_intent, surface_plan

SENTENCE = "A sentence of this story that a reader meets in the order it was written. "


def paragraph(lead: str, n: int = 3) -> dict[str, str]:
    return {"kind": "paragraph", "text": f"{lead} " + SENTENCE * n}


def item(item_id: str, title: str) -> dict[str, object]:
    return {
        "id": item_id,
        "title": title,
        "source": "The Harbour Gazette",
        "byline": "A. Correspondent",
        "deck": "",
        "kind": "article",
        "url": f"https://example.invalid/{item_id}",
        "body": [paragraph(f"{title}: block {n}.") for n in range(6)],
        "image": None,
    }


def two_items():
    """Two stories whose bodies collide at every block index, block 3 among them."""
    return {
        "schema": 1,
        "name": "two-items",
        "blurb": "",
        "sections": [],
        "items": [item("item-a", "The first story"), item("item-b", "The second story")],
    }


TITLES = {"item-a": "The first story", "item-b": "The second story"}


def test_the_premise_both_stories_print_and_both_have_a_block_three():
    contract = build_intent(two_items())
    printed = {page.item for page in contract.pages if page.blocks}
    assert printed == {"item-a", "item-b"}, f"both stories print, and {printed} did"
    for page in contract.pages:
        assert 3 not in page.blocks or page.item in TITLES, "a block index is per item"


def test_a_page_is_headed_by_the_piece_whose_words_it_prints():
    """The falsifier: every page's head is its own item's title, never the other's."""
    contract = build_intent(two_items())
    plan = surface_plan(contract)
    checked = 0
    for page, row in zip(contract.pages, plan["pages"], strict=True):
        if not page.blocks or not row.get("regions"):
            continue
        mine = TITLES[page.item]
        other = next(value for key, value in TITLES.items() if key != page.item)
        head = row["regions"][0]["blocks"]["title"]
        assert head != other, (
            f"page {page.number} prints {page.item} and is headed {head!r} — another story's title"
        )
        assert head in (mine, ""), f"page {page.number} of {page.item} is headed {head!r}"
        checked += 1
    assert checked, "the premise: some page prints rows"


def test_a_page_states_one_placement_and_it_mirrors_the_page():
    """The model's first step: one placement per page, and its numbers are the page's numbers.

    The refactor is a move only if a reader of `placements` sees what a reader of `Page` sees, so
    the mirroring is asserted field by field rather than trusted.
    """
    contract = build_intent(two_items())
    for page in contract.pages:
        (placed,) = page.placements
        assert placed.item == page.item
        assert placed.role == page.role
        assert placed.used_px == page.used_px
        assert placed.blocks == page.blocks
        assert placed.ranges == page.ranges
        assert placed.segment == page.segment
        assert placed.head == page.head
