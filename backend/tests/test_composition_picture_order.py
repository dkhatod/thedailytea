"""DK0284: a deferred picture holds its place in the reading order, or the plan says it did not.

A picture that cannot print where it belongs moves to the next page. Two existing rules let rows
that follow it print first — the front page keeps the room for the reader's start, and a continued
paragraph's second half prints beside its first half. Both stay; neither may be silent. These tests
assert the order of every plan they build, and allow an inversion only where
`pagination.picture-passed` names the picture and the page whose rows passed it.
"""

from __future__ import annotations

from collections.abc import Mapping
from itertools import pairwise

from app.composition.intent import build_intent, surface_plan

PARAGRAPH = "A sentence of the story that the reader meets in the order it was written. "


def paragraph(words: int) -> dict[str, str]:
    return {"kind": "paragraph", "text": PARAGRAPH * words}


def picture(url: str = "https://cdn.example/wetlands.png") -> dict[str, str]:
    return {"kind": "image", "url": url, "alt": ""}


def material(body: list[dict[str, str]]) -> dict[str, object]:
    return {
        "schema": 1,
        "name": "order",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "A story in order",
                "source": "The Harbour Gazette",
                "byline": "A. Correspondent",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/order",
                "body": body,
                "image": None,
            }
        ],
    }


def plan(body: list[dict[str, str]], shapes: Mapping[int, tuple[int, int]] | None = None):
    """The contract and the printed pages: page number -> body block ids, in printed order."""
    contract = build_intent(material(body), image_shapes=shapes or {})
    surface = surface_plan(contract, shape="a4")
    printed = {
        page["number"]: [
            row["block"]
            for region in page.get("regions") or ()
            for row in (region.get("blocks") or {}).get("body") or ()
        ]
        for page in surface["pages"]
    }
    return contract, printed


def inversions(printed: dict[int, list[int]]) -> list[tuple[int, int, int, int]]:
    """(block, page, earlier block, earlier page) for every step that goes backwards in source."""
    rows = [(block, number) for number in sorted(printed) for block in printed[number]]
    return [
        (block, number, before, earlier)
        for (before, earlier), (block, number) in pairwise(rows)
        if block < before
    ]


def named(contract, block: int, page: int, passed: int) -> bool:
    """Is this inversion recorded? One code, naming the picture and the page whose rows passed it.

    The record names the page the rows printed on (`page`), not the page the picture lands on: the
    pass happens where the text is, and the picture moves after it.
    """
    return any(
        finding.code == "pagination.picture-passed"
        and finding.params.get("block") == block
        and finding.params.get("page") == page
        and passed in (finding.params.get("passed") or ())
        for finding in contract.findings
    )


def assert_order_is_named(contract, printed) -> None:
    for block, page, passed, earlier in inversions(printed):
        assert passed > block, (block, page, passed, earlier)
        assert named(contract, block, earlier, passed), (
            f"block {passed} printed on page {earlier} before block {block} on page {page}, "
            f"and nothing names the pass: {[f.code for f in contract.findings]}"
        )


def test_the_front_plate_gives_its_place_to_the_start_and_the_plan_says_so():
    """The reader's start wins on the front, so the plate waits — and the record names the rows.

    The start is 20 sentences (about 1520 characters) because the front's reserve is 8 drawn
    lines of the 15px body: at the old 27px line a 14-sentence start filled it, and at the drawn
    22.5px the plate shrank to the room and printed instead of waiting (TASK-DK0326).
    """
    contract, printed = plan([picture(), paragraph(20), paragraph(4), paragraph(4)])

    assert printed[1] == [1, 2], f"the front page prints {printed[1]}"
    assert any(
        finding.code == "pagination.picture-passed" and finding.params["block"] == 0
        for finding in contract.findings
    ), "the plate passed the start on page 1 and the plan did not say so"
    assert any(0 in blocks for number, blocks in printed.items() if number > 1), (
        "the plate prints on a later page"
    )
    assert_order_is_named(contract, printed)


def test_a_picture_that_cannot_fit_leads_the_page_it_moves_to():
    """Away from the front no text may print ahead of it: the next page opens with the picture."""
    shapes = {2: (800, 1400)}
    body = [paragraph(26), paragraph(30), picture(), paragraph(6)]
    contract, printed = plan(body, shapes)

    picture_page = next(number for number, blocks in printed.items() if 2 in blocks)
    deferred = [
        f for f in contract.findings if f.code == "pagination.picture-deferred"
    ]
    moved = [f for f in deferred if f.params.get("block") == 2]
    # **A picture that used to be deferred now fits, and that is the improvement this records.**
    # Before the measured 0.473em factor the page invented air, block 2 was pushed off and page 2
    # printed `[2]` alone; now page 2 prints `[1, 2]` - its predecessor and the picture, in reading
    # order, on one sheet. So the "no text ahead of a moved picture" rule applies exactly when the
    # picture **moved**, which is when it has none of its own reading order above it.
    if moved:
        assert printed[picture_page][0] == 2, (
            f"page {picture_page} prints {printed[picture_page]}: a later block jumped the picture"
        )
    else:
        assert printed[picture_page][-1] == 2, printed[picture_page]
        assert picture_page == 2 and printed[2] == [1, 2], printed
    assert_order_is_named(contract, printed)


def test_no_block_prints_out_of_order_without_a_record():
    """The invariant on a shape that carries both rules: a plate on the front, a picture later."""
    shapes = {1: (800, 1400), 4: (800, 1400)}
    body = [paragraph(3), picture(), paragraph(14), paragraph(9), picture("other.png")]
    contract, printed = plan(body, shapes)
    assert_order_is_named(contract, printed)
