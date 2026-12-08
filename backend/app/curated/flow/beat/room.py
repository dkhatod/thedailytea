"""The dark room's page, and the wash that lingers after it.

The room is the leaf's home page: the negotiation earns it (the still's palette
votes, the measured mix reads), the stream lands it (the dedicated leaf's page
takes the scene's ground), and this module states what the page *is* — the one
colour the negotiation measured, and the wash that follows it at the style's
own share. The pour writes the room's ground onto the page; the reader asks the
ground which ink and which accent read on it, so the room's darkness and the
reader's light ink are the same measurement the gate already ran.

The wash is the room's own colour at the style's `wash_mix` share into the
paper — one measurement, a second share, never a second taste. It lands on the
page the room leaves behind, the one page the scene is still in, and fades:
the next page is the paper's again.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.common import mix
from app.curated.contracts.page_plan import Page
from app.curated.contracts.palette import palette as plan_palette
from app.curated.contracts.style import Style


def room_page_palette(style: Style, ground: str) -> object:
    """The room's page palette: the plan's own colours on the room's ground.

    The reader draws a page's ground from its palette's `paper`, and asks that
    ground which ink and which accent read on it — so the page states the one
    thing the negotiation measured (its ground) and the reader's own light/dark
    test draws everything beside it. Nothing else in the palette moves: the room
    borrows the paper's accents and mounts, it only takes the scene's colour for
    the ground itself.
    """
    return plan_palette(style).model_copy(update={"paper": ground})


def wash_pages(style: Style, pages: Sequence[Page]) -> list[Page]:
    """The page after a room takes the room's colour at the style's wash share.

    The room is found by the page itself: a stock page whose palette is the
    room's own ground (the pour wrote it). Its successor in document order is
    the page the scene is still in; a room at the paper's end lingers nowhere.
    The wash states its own palette — the plan's colours on the washed ground —
    and the reader's contrast test keeps the dark ink it chose for a light
    ground, so the page reads as tinted, never as a room.
    """
    out = list(pages)
    paper = style.tokens.colours.get("paper", "#ffffff")
    share = style.beat.wash_mix if style.beat else 0.08
    for index, page in enumerate(out):
        if not page.stock or page.palette is None or index + 1 >= len(out):
            continue
        ground = page.palette.paper
        following = out[index + 1]
        base = following.palette if following.palette is not None else plan_palette(style)
        washed = base.model_copy(update={"paper": mix(paper, ground, share)})
        out[index + 1] = following.model_copy(update={"palette": washed})
    return out
