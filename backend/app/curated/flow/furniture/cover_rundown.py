"""A rundown edition's cover: the masthead, an honest street of rows, and its foot.

This page has no lead to display, so its promise is the rows themselves. The module owns
only that page; the leaded covers stay in `cover.py`. It is a move of the old `_rundown`
helper, so the drawn primitives and its reasons are unchanged.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..block_parts import Part
from ..measure.block_layout import height_of
from ..column_items import item_words
from .cover_air import breathe
from .head import PageBox
from .page_build import blank, own, render, stack, written
from .rows import first_rows
from .page_words import cover_words, fact

#: The page map's key for the rundown (`flow.book.RUNDOWN`), which the cover names.
RUNDOWN_KEY = "_rundown"

#: How many rundown rows a cover may ask for when its page has room: the fit loop cuts back
#: to the measure, so this is a ceiling, not a count (§13: fill comes from the day's material).
RUNDOWN_FILL_ROWS = 12


def rundown_page(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    box: PageBox,
    pages: Mapping[str, int],
    *,
    n: int,
    head: list[Part],
    why: Sequence[Sequence[Part]] = (),
) -> Page:
    """Draw the street of opening rows under the masthead the caller already chose.

    `why` is the edition's one stated art-direction line: even a rundown day says why
    it looks as it does, instead of leaving the reader with an unexplained street.
    """
    why_band = [list(band) for band in why]
    opening = render(
        style,
        "cover-rundown-open",
        cover_words(style, plan),
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    rows: list[list[Part]] = []
    listed: list[str] = []
    asked_ids = first_rows(plan, RUNDOWN_FILL_ROWS)
    lone = len(asked_ids) == 1 and "cover-lone-story" in style.blocks
    for item_id in asked_ids:
        item = fact(facts, item_id)
        words = item_words(style, item)
        if lone:
            words["cover.lone_label"] = style.labels.get("cover.lone_label", "Only story today")
        rows.append(
            render(
                style,
                "cover-lone-story" if lone else "cover-rundown-row",
                words,
                frame.content_px,
                cuts,
                item=item,
                type_scale=frame.type_scale,
            )
        )
        listed.append(item_id)
    more = render(
        style,
        "cover-rundown-more",
        {
            **cover_words(style, plan),
            "contents.page": str(pages[RUNDOWN_KEY]) if RUNDOWN_KEY in pages else "2",
        },
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    minutes = render(style, "cover-minutes", cover_words(style, plan), frame.content_px, cuts)
    parts = stack([head, opening, *why_band, *rows, more, minutes])
    finding: Reason | None = None
    asked = len(rows)
    while rows and height_of(parts) > box.height_px:
        rows.pop()
        listed.pop()
        finding = Reason(
            kind="limit",
            code="fit.cover_rundown_cut",
            params={"rows": len(rows), "asked": asked},
        )
        parts = stack([head, opening, *why_band, *rows, more, minutes])
    breathe(parts, len(head), box.height_px)
    owners = [
        *blank(head),
        *blank(opening),
        *[(None, "cover:why", None)] * sum(len(band) for band in why_band),
        *(
            name
            for row, item_id in zip(rows, listed, strict=False)
            for name in own(row, item_id, "cover:rundown")
        ),
        *blank(more),
        *blank(minutes),
    ]
    primitives, _ = written(parts, frame, owners=owners, top_px=box.top_px)
    return Page(
        n=n,
        role="cover",
        section="cover",
        stock=True,
        air=True,
        slack_px=0,
        primitives=primitives,
        feats=[],
        refs={item_id: pages.get(item_id, 0) for item_id in listed},
        finding=finding,
    )
