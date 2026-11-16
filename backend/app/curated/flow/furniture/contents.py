"""The contents: one row a feature in reading order, then the rundown (page kit §5).

Set the way magazine.html sets it: a running head over a rule, then a row a feature with
15 px above it and 16 px under it, its number in a 28 px column, its title, deck and credit
in the middle, and its page number at the right. The rows **fill the page**: the spare height
is spread between them, as the cover spreads its groups, so the page never ends with an empty
lower half.

Every page number comes from `refs` and every count from the plan: the contents prints what
the edition did, never a number a hand typed. Each row carries the item it names and the
plan's `contents:list` group, so the parity rig can read the page without guessing.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..blocks import Part, height_of
from ..pieces import item_words
from .head import head, inset
from .page import own, render, written
from .words import count, edition_words, fact, group_label


def contents_page(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    *,
    n: int = 2,
    refs: Mapping[str, int] | None = None,
    rundown_page: int = 0,
) -> Page:
    """The contents: the features in reading order, then the rundown's groups (§5)."""
    pages = dict(refs or {})
    box = inset(style, frame, "contents")
    read = {feature.item_id for feature in plan.features}
    blocks: list[list[Part]] = []
    owners: list[tuple[str | None, str | None]] = []
    current = 0
    for item_id in plan.order:
        if item_id not in read:
            continue
        current += 1
        item = fact(facts, item_id)
        row = render(
            style,
            "contents-row",
            {
                **item_words(style, item),
                "feature.number": str(current),
                "feature.page": str(pages.get(item_id, 0)),
            },
            frame.content_px,
            cuts,
            item=item,
        )
        blocks.append(row)
        owners.extend(own(row, item_id, "contents:list"))
    index = render(
        style,
        "contents-index",
        {
            **edition_words(style, plan),
            "rundown.page": str(rundown_page),
            "rundown.groups": "   ".join(
                f"{group_label(style, group.group_id)} {count(style, len(group.item_ids))}"
                for group in plan.rundown
            ),
        },
        frame.content_px,
        cuts,
    )
    blocks.append(index)
    owners.extend(own(index, None, "contents:rundown"))
    flow_top = frame.margin_top_px
    parts = _filled(blocks, box.bottom_px - flow_top)
    primitives, _ = written(parts, frame, owners=owners, top_px=flow_top)
    running = head(style, plan, frame, section="In this edition", label=plan.label, cuts=cuts)
    return Page(
        n=n,
        role="contents",
        section="contents",
        slack_px=0,
        primitives=[*running, *primitives],
        refs=dict(pages),
    )


def _filled(blocks: Sequence[Sequence[Part]], room_px: int) -> list[Part]:
    """The rows one under another, with the page's spare height spread between them."""
    heights = [height_of(block) for block in blocks]
    spare = room_px - sum(heights)
    gaps = max(len(blocks) - 1, 1)
    extra = max(spare // gaps, 0)
    out: list[Part] = []
    y = 0
    for index, block in enumerate(blocks):
        if index:
            y += extra
        out.extend(replace(part, y_px=part.y_px + y) for part in block)
        y += heights[index]
    return out
