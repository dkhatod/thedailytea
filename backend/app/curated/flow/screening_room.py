"""The Screening Room: the Watching desk printed as a cinema program (r10, the owner's plan).

The desk is not a news grid. It is a program: a **marquee** and a **slate**.

**The marquee.** The desk's rank 1 item leads, whatever else the day holds. Its still draws
across the measure at its own aspect, with the play mark and the length the item states, and the
title sets at the display size under it (`watch-marquee`). A rank 1 whose still the pipeline
refuses (`contracts.facts.has_still`) or whose still is a pillarboxed vertical short takes the
**type marquee** (`watch-marquee-type`) instead: the reader's top pick is never demoted to show
someone else's picture, and a still taller than it is wide would take the page.

**The slate.** Every other item prints as one numbered row across the measure
(`watch-program-row`): `02 · the title, never cut · the creator · its length`. A video never
enters a brief block. r9's Watch pages paired a 306 px still with a `brief-row` whose standfirst a
video does not state, and a 200 px hole opened beside every thumbnail. A slate row is one cell
the width of the page: there is no neighbour to fall short beside it, and the number is the
desk's rank, which is what a program sells.

**The stage.** The marquee page is drawn on the Look's own ground (`palette.stock`), which is
what makes one law print two papers: the House Look stages it on its dark green stock, the
Daylight Look on its own paper tint, and the reader sets the type in the ground's own ink
(`palette.chalk`). The stage is one page per edition — the desk's first — and it never closes the
paper, because a stock page beside the back cover reads as two covers.

Both shapes are poured, not composed band by band: a watch page is one full-measure column, so a
row never stands beside a hole. `deskflow` prints the two sections; this module builds them.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.facts import ItemFacts, has_still
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .column_items import block_item, item_words, picture_aspect
from .columns import Item

#: The style's three program blocks. A second style states its own program words under the same
#: names; the shape (a marquee, a numbered row) is the format's, the words are the style's.
MARQUEE_BLOCK = "watch-marquee"
TYPE_BLOCK = "watch-marquee-type"
SLATE_BLOCK = "watch-program-row"

#: The least width-over-height a lead still needs to draw across the measure: 646 x 363 at 16:9.
#: A pillarboxed vertical short would draw taller than the page's room and take it, so it takes
#: the type marquee instead. The floor is the one `templates.HERO` sets for a still across the
#: measure: a zone that draws a still at the content width refuses a portrait one.
MARQUEE_ASPECT = 1.3


def card_still(item: ItemFacts) -> bool:
    """Whether this item states a usable still a watch-grid card draws, not a marquee still.

    The card block is the style's `watch-grid-cell` (picture 260-306 px). A still narrower
    than `MARQUEE_ASPECT` cannot hold the full-measure marquee, and a card is where a portrait
    cover belongs; a refused file or an unmeasured capacity is no still at all.
    """
    picture = item.picture
    if picture is None or not (picture.url or "").strip() or not has_still(item):
        return False
    capacity = of(picture).capacity
    if capacity.px_w is None or capacity.px_h is None:
        return False
    return picture_aspect(item) < MARQUEE_ASPECT


def marquee_block(item: ItemFacts) -> str:
    """The block the rank 1 item prints in: the still's marquee, or the type marquee.

    The question is the material's, and it is asked once: a still the pipeline refuses, or one
    whose shape no full-measure frame can hold, prints type. Never a second item's picture.
    """
    if not has_still(item) or picture_aspect(item) < MARQUEE_ASPECT:
        return TYPE_BLOCK
    return MARQUEE_BLOCK


def marquee(
    style: Style,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None = None,
    desk_id: str = "",
) -> Item | None:
    """The desk's rank 1 item as its marquee, or None when the desk has nothing to lead with."""
    item_id = next((one for one in ids if one in facts), None)
    if item_id is None:
        return None
    item = facts[item_id]
    return block_item(
        style,
        marquee_block(item),
        {
            **item_words(style, item),
            "watch.number": "01",
        },
        width,
        cuts,
        item=item,
        item_id=item_id,
        group_id=f"rundown:desk:{desk_id}:{item_id}",
        type_scale=type_scale,
    )


def slate(
    style: Style,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None = None,
    desk_id: str = "",
    first: int = 2,
) -> list[Item]:
    """The rest of the desk as numbered program rows, in the plan's own rank order.

    A row states where it stands (`watch.number`), so the reader reads a program and not a list;
    the number counts the rows the program prints, so nothing it states is skipped. The title is
    never cut: a slate row states the item's whole title, and the row's own height follows its
    words.
    """
    out: list[Item] = []
    # The number is where the row prints, not where its item stood: a rank that another shape
    # already printed (the cover's lead, a pairing) leaves no gap in the program.
    printed = [one for one in ids if one in facts]
    for place, item_id in enumerate(printed, first):
        item = facts[item_id]
        out.append(
            block_item(
                style,
                SLATE_BLOCK,
                {
                    **item_words(style, item),
                    "watch.number": f"{place:02d}",
                },
                width,
                cuts,
                item=item,
                item_id=item_id,
                group_id=f"rundown:desk:{desk_id}:{item_id}",
                type_scale=type_scale,
            )
        )
    return out
