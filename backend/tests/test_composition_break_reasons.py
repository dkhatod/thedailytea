"""A page that breaks because the next block cannot fit alone: `break.block-too-tall`.

The page's `reason` is printed in its folio, so a page that ends because a block is taller than a
page must say *that* — not `break.capacity`, which is the reason a page ends because it is full.
The distinction is what a reader uses to know the page is not padded, and what a reviewer uses to
tell a layout defect from a page that simply ran out of material.

Two falsifiers, one code: the page that breaks on an oversized block carries this reason and names
the block; a page that ends because the source ran out carries `break.source-exhausted` instead.
"""

from __future__ import annotations

from app.composition.intent.geometry import A4
from app.composition.intent.pagination import Item, paginate

TALL = A4.capacity(1) * 1.6


def test_a_page_that_breaks_on_an_oversized_block_carries_that_reason():
    """The page holds a paragraph, then meets a block that cannot fit even alone, and says so.

    The block is *not* placed on the page it was met on: `break.block-too-tall` is the reason the
    page ends, and the record names the block (`next`), so the folio and a reviewer name the same
    block the reader never got.
    """
    fit = paginate(
        [Item(0, "paragraph", 40.0, lines=3), Item(1, "paragraph", TALL, lines=40)],
        A4,
    )
    first = fit.pages[0]

    assert first.blocks == (0,), "the page keeps what fitted and does not clip the tall block"
    assert first.reason.code == "break.block-too-tall", first.reason.code
    assert first.reason.params["next"] == 1, "the reason names the block that could not fit"
    assert first.reason.params["height_px"] == round(TALL, 1)
    assert fit.pages[1].blocks == (1,), "and it prints alone on the page after"


def test_a_page_that_ends_because_the_source_ran_out_says_that_instead():
    """The negative: material ending is not a block that will not fit.

    Without this the code could be satisfied by any page break, and the folio would tell a reader
    "too tall" about a page that simply finished the story.
    """
    fit = paginate([Item(0, "paragraph", 40.0, lines=3)], A4)

    assert fit.pages[0].blocks == (0,)
    assert fit.pages[0].reason.code != "break.block-too-tall", (
        "a page that finished its material is not a page that could not fit it"
    )
