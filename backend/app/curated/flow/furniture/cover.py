"""The cover: the page that breathes (page kit §5, §8).

It is a whole page, so it is drawn as a whole: the blocks are rendered, stacked, and the
spare height is spread evenly between their parts rather than left as one gap at the foot.
When the page cannot hold every other feature, the list stops at the foot and the page says
so as a structured finding: a cover that silently drops a feature is a defect, and so is
one that overflows.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..blocks import Part, height_of
from .page import blank, other_features, own, render, room, stack, written
from .words import edition_words, fact, item_words


def cover_page(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    *,
    n: int = 1,
    refs: Mapping[str, int] | None = None,
) -> Page:
    """The cover: the lead once, the other features with their pages, the minutes (§5)."""
    lead = fact(facts, plan.lead)
    pages = dict(refs or {})
    head = render(style, "cover-head", edition_words(style, plan), frame.content_px, cuts)
    body = render(style, "cover-lead", item_words(style, lead), frame.content_px, cuts, item=lead)
    tail = render(style, "cover-end", edition_words(style, plan), frame.content_px, cuts)
    lines = []
    kept_ids = []
    for item_id in other_features(style, plan):
        kept_ids.append(item_id)
        item = fact(facts, item_id)
        lines.append(
            render(
                style,
                "cover-line",
                {
                    "item.title": item.title,
                    "item.length": item_words(style, item)["item.length"],
                    "item.page": str(pages.get(item_id, 0)),
                },
                frame.content_px,
                cuts,
                item=item,
            )
        )
    kept, finding = _fitting(head, body, tail, lines, room(frame))
    parts = stack([head, body, *kept, tail])
    spread(parts, room(frame))
    kept_ids = kept_ids[: len(kept)]
    listed = [
        name
        for line, item_id in zip(kept, kept_ids, strict=True)
        for name in own(line, item_id, "cover:list")
    ]
    owners = [*blank(head), *own(body, plan.lead, "cover:lead"), *listed, *blank(tail)]
    primitives, _ = written(parts, frame, owners=owners)
    return Page(
        n=n,
        role="cover",
        section="cover",
        stock=True,
        air=True,
        slack_px=0,
        primitives=primitives,
        feats=[],
        refs={plan.lead: pages.get(plan.lead, 0)},
        finding=finding,
    )


def spread(parts: list[Part], available_px: int) -> None:
    """Give the cover its spare height, evenly between its parts (page kit §8)."""
    spare = available_px - height_of(parts)
    if spare <= 0 or len(parts) < 2:
        return
    extra = spare // len(parts)
    for index, part in enumerate(parts):
        parts[index] = replace(part, y_px=part.y_px + extra * index)


def _fitting(
    head: Sequence[Part],
    body: Sequence[Part],
    tail: Sequence[Part],
    lines: Sequence[Sequence[Part]],
    available_px: int,
) -> tuple[list[list[Part]], Reason | None]:
    """As many feature lines as fit above the foot, and why if some are cut (§5)."""
    kept = [list(line) for line in lines]
    while kept and height_of(stack([head, body, *kept, tail])) > available_px:
        kept.pop()
    if len(kept) == len(lines):
        return kept, None
    return kept, Reason(
        kind="limit",
        code="fit.cover_list_cut",
        params={"listed": len(kept), "features": len(lines)},
    )
