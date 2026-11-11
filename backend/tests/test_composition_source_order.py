"""Source order across a page break: a picture may wait for the next page, material may not.

Classes at risk: 3 (plan not output) and 6 (boundary off-by-one).

The defect, measured on `long-read` A4 page 6 before this file existed: the page drew the
first story's tail (blocks 20-23), then the one-word mark "Following" (34) and the next story's
title (35), and left block 24 - a wide picture that precedes 34 and 35 in the ledger - to
page 7. A reader met the new story's title above the picture that was meant to end the old one,
and `reconcile` was silent, because `_compare_reading` steps around a deferred block by design.

The fixture carries the same four numbers and the same kinds: a paragraph, a picture wider than
the room the page has left, a one-block section mark, a story title. The picture is a photograph
here, not the cube divider it was: a divider is now deleted wherever it appears (Q24), so it
never reaches the paginator and can no longer be the block that defers.
"""

from __future__ import annotations

import pytest

from app.composition.intent import build_intent, emission_ledger, reconcile, surface_plan
from app.composition.intent.geometry import A4
from app.composition.intent.pagination import Item, paginate


def paragraph(text):
    return {"kind": "paragraph", "text": text}


def picture(url):
    return {"kind": "image", "url": url}


def heading(text):
    return {"kind": "heading", "text": text}


def material(body, *, plate=None):
    return {
        "schema": 1,
        "name": "order",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "The states come for OpenAI",
                "source": "The Harbour Gazette",
                "byline": "A.",
                "deck": "",
                "kind": "article",
                "url": "https://example.invalid/story",
                "body": body,
                "image": {"url": plate} if plate else None,
            }
        ],
    }


PICTURE = "https://cdn.example/images/wide-photo.png"
# 1200 x 800 at the A4 column: 438.4px, more than the 150px the page has left, so it defers to
# the next page rather than printing as a slit (and it is 1.5:1, so it is a picture, never a
# divider: Q24 deletes those wherever they appear).
PICTURE_SHAPE = (1200, 800)


def picture_px(box=A4):
    return box.content_w * PICTURE_SHAPE[1] / PICTURE_SHAPE[0]


# 1. The paginator: a deferral moves the break, not the material --------------------


def test_a_deferred_picture_takes_the_page_break_with_it():
    """The p6/p7 fixture: 23, 24, 34, 35 in that order, drawn in that order.

    The picture does not fit in the room page 2 has left. The page ends there: the mark and
    the title that follow it in the source go to page 3, behind the picture.
    """
    capacity = A4.capacity(2)
    items = [
        Item(0, "paragraph", A4.capacity(1), lines=24, text="A front page, exactly full."),
        Item(20, "paragraph", capacity - 340.0, lines=15, text="The first story's tail begins."),
        Item(23, "paragraph", 190.0, lines=7, text="The last paragraph of the first story."),
        Item(
            24,
            "image",
            picture_px(),
            picture_px=picture_px(),
            aspect=PICTURE_SHAPE[0] / PICTURE_SHAPE[1],
        ),
        Item(34, "heading", 40.0, lines=1, text="Following", keep_with_next=True),
        Item(35, "heading", 40.0, lines=1, text="The OpenAI Saudi spy caper"),
    ]
    assert capacity - (capacity - 340.0) - 190.0 < picture_px(), "the picture really does not fit"
    fit = paginate(items, A4)

    drawn = [block for page in fit.pages for block in page.blocks]
    assert drawn == [0, 20, 23, 24, 34, 35] or drawn == sorted(drawn), (
        "no block is drawn before a block that precedes it in the source"
    )
    assert fit.pages[1].blocks == (20, 23), "the page ends at the gap, not after the mark"
    assert fit.pages[2].blocks == (24, 34, 35), "the picture leads the page it moved to"
    deferred = next(f for f in fit.findings if f.code == "pagination.picture-deferred")
    assert deferred.params["block"] == 24
    assert (deferred.params["from_page"], deferred.params["to_page"]) == (2, 3)
    assert deferred.params["kind"] == "image", "every recorded move names what moved"


def test_the_room_a_deferred_picture_did_not_use_is_not_spent_behind_it():
    """The page that gives up a picture ends at the gap; it does not fill behind it."""
    capacity = A4.capacity(2)
    items = [
        Item(0, "paragraph", A4.capacity(1), lines=24, text="A front page, exactly full."),
        Item(20, "paragraph", capacity - 340.0, lines=15, text="The first story's tail begins."),
        Item(23, "paragraph", 190.0, lines=7, text="The last paragraph of the first story."),
        Item(
            24,
            "image",
            picture_px(),
            picture_px=picture_px(),
            aspect=PICTURE_SHAPE[0] / PICTURE_SHAPE[1],
        ),
        Item(34, "paragraph", 60.0, lines=2, text="A short paragraph, which would have fit."),
    ]
    fit = paginate(items, A4)
    assert fit.pages[1].blocks == (20, 23)
    assert fit.pages[1].reason.code == "break.picture-deferred"
    assert fit.pages[2].blocks == (24, 34)


# 2. The ledger names the pair, on the plan and on the drawn page -------------------


def deferring_body():
    """Two paragraphs that leave the page 150px, then a 438px picture: it defers."""
    return [
        paragraph("A front page, exactly full."),
        paragraph("The first story's tail begins here."),
        paragraph("The last paragraph of the first story."),
        picture(PICTURE),
        paragraph("What happened: the next story starts here, after the picture."),
        paragraph("And it continues for a second paragraph, long enough to be a sentence."),
    ]


HEIGHTS = {0: A4.capacity(1), 1: A4.capacity(2) - 340.0, 2: 190.0, 4: 60.0, 5: 60.0}


def contract_with_a_deferred_picture():
    contract = build_intent(
        material(deferring_body()), heights=HEIGHTS, image_shapes={3: PICTURE_SHAPE}
    )
    return contract, emission_ledger(contract), surface_plan(contract)


def rows_of(page):
    return [
        row for region in page.get("regions") or () for row in region.get("blocks", {}).get("body")
    ]


def test_the_plan_draws_the_picture_before_the_paragraph_that_follows_it():
    _, _, plan = contract_with_a_deferred_picture()
    assert [[row["block"] for row in rows_of(page)] for page in plan["pages"]] == [
        [0],
        [1, 2],
        [3, 4, 5],
        [],
    ], "the picture opens the page after the one it could not fit on"


def test_the_ledger_names_a_page_whose_picture_is_drawn_behind_the_next_paragraph():
    """Put the measured defect back on purpose: 34 and 35 on page 6, the picture on page 7."""
    _, ledger, plan = contract_with_a_deferred_picture()
    clean = [f for f in reconcile(ledger, plan=plan) if "order-across-pages" in f.code]
    assert clean == [], "the paginator's own order is not a finding"

    second, third = plan["pages"][1], plan["pages"][2]
    picture_row = next(row for row in rows_of(third) if row["block"] == 3)
    moved = [row for row in rows_of(third) if row["block"] != 3]
    third["regions"][0]["blocks"]["body"] = [picture_row]
    second["regions"][0]["blocks"]["body"] = rows_of(second) + moved

    refusals = [f for f in reconcile(ledger, plan=plan) if "order-across-pages" in f.code]
    assert len(refusals) == 1, "one jump, one entry"
    assert refusals[0].code == "ledger.order-across-pages"
    assert refusals[0].params["block"] == 3, "the block that was drawn too late"
    assert refusals[0].params["page"] == 3
    assert refusals[0].params["before_block"] == 5, "the block it was drawn behind"
    assert refusals[0].params["before_page"] == 2


def test_the_ledger_names_the_same_jump_in_the_drawn_document():
    """Class 3: the check reads the printed rows, not the plan that asked for them."""
    _, ledger, plan = contract_with_a_deferred_picture()
    drawn = {
        "pages": [
            {"id": f"page-{page['number']}", "blocks": rows_of(page)} for page in plan["pages"]
        ]
    }
    assert [f for f in reconcile(ledger, drawn=drawn) if "order-across-pages" in f.code] == []

    drawn["pages"][1]["blocks"].extend(drawn["pages"][2]["blocks"][1:])
    drawn["pages"][2]["blocks"] = drawn["pages"][2]["blocks"][:1]
    refusals = [f for f in reconcile(ledger, drawn=drawn) if "order-across-pages" in f.code]
    assert [f.code for f in refusals] == ["ledger.drawn.order-across-pages"]
    assert refusals[0].params["block"] == 3
    assert (refusals[0].params["before_block"], refusals[0].params["before_page"]) == (5, 2)


def test_a_missing_page_number_is_an_error_not_an_empty_check():
    """Class 3's sibling: the wrong key must fail loudly. `page_balance` read `number` on a
    document the probe writes as `id` and measured nothing on all 84 rows."""
    _, ledger, plan = contract_with_a_deferred_picture()
    drawn = {"pages": [{"number": 1, "blocks": rows_of(plan["pages"][0])}]}
    with pytest.raises(KeyError):
        reconcile(ledger, drawn=drawn)


# 3. The one recorded move that reorders: the front page's reader's start ----------


def test_a_front_picture_that_waits_behind_the_readers_start_is_not_a_reorder():
    """`image-heavy` phone p1: the plate defers 1 → 2 and the start stays. It is recorded."""
    body = [
        picture(PICTURE),
        paragraph(
            "This is a column about AI, and it starts here on the front page. It goes on for a "
            "while, because the reader's own start is the reason the plate has to wait."
        ),
        paragraph(
            "The second paragraph of the start, long enough to be a sentence of it, and long "
            "enough that a page break may legally cut it: seven lines at the drawn column is "
            "the floor, so this is a paragraph of prose rather than a line of it. It carries "
            "on for another clause, and another, because the fixture needs a paragraph the "
            "Q10 rule will split instead of moving whole."
        ),
    ]
    contract = build_intent(
        material(body, plate=PICTURE),
        shape="phone",
        heights={1: 400.0, 2: 300.0},
        image_shapes={0: (2000, 1333)},
    )
    ledger = emission_ledger(contract)
    plan = surface_plan(contract, shape="phone")
    deferred = [f for f in contract.findings if f.code == "pagination.picture-deferred"]
    assert deferred and deferred[0].params["reserved_px"] > 0, (
        "the front said how much room the reader's start needed"
    )
    # The start prints first; the paragraph behind it continues onto the next page (item 4) and
    # the plate waits *behind its tail*: two halves of one sentence keep nothing between them
    # (Q20), so the picture yields rather than print inside the paragraph.
    assert [row["block"] for row in rows_of(plan["pages"][0])] == [1, 2], "the start prints first"
    assert [f.params["block"] for f in contract.findings if f.code == "paragraph.continued"] == [2]
    assert [row["block"] for row in rows_of(plan["pages"][1])] == [2, 0], (
        "the tail prints first on the page it continues on, and the picture follows it"
    )
    assert [f for f in reconcile(ledger, plan=plan) if "order-across-pages" in f.code] == []
    assert [f for f in reconcile(ledger, plan=plan) if "continued-interrupted" in f.code] == []

    # And it is still a move: the picture prints on the page the record names.
    assert 0 in [row["block"] for row in rows_of(plan["pages"][1])]


# 4. The boundary, at the first and the last page pair -----------------------------


@pytest.mark.parametrize("pair", [(0, 1), (1, 2)])
def test_a_jump_is_named_at_the_first_and_the_last_page_pair(pair):
    """Class 6: the pair is compared wherever the break falls, not only in the middle."""
    _, ledger, plan = contract_with_a_deferred_picture()
    pages = plan["pages"]
    first, second = pages[pair[0]], pages[pair[1]]
    rows = (rows_of(first), rows_of(second))
    if not rows[0] or not rows[1]:
        pytest.skip("this fixture has no material on that pair")
    # A block that follows the break drawn behind the one before it: the second page's last
    # row is drawn on the first page, after a block it comes after in the source.
    jumped = rows[1].pop()
    rows[0].append(jumped)
    first["regions"][0]["blocks"]["body"] = rows[0]
    second["regions"][0]["blocks"]["body"] = rows[1]
    refusals = [f for f in reconcile(ledger, plan=plan) if "order-across-pages" in f.code]
    assert refusals, f"the pair {pair} is compared"
    assert any(
        f.params["page"] == second["number"] and f.params["before_page"] == first["number"]
        for f in refusals
    ), "the entry names the block and the page on each side of the break"
