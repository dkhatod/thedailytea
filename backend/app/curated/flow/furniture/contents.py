"""The contents: one row a feature in reading order, then the rundown (page kit §5).

Every page number comes from `refs` and every count from the plan: the contents prints what
the edition did, never a number a hand typed. Each row carries the item it names and the
plan's `contents:list` group, so the parity rig can read the page without guessing.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .page import blank, own, render, stack, written
from .words import count, edition_words, fact, group_label, item_words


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
    read = {feature.item_id for feature in plan.features}
    head = render(style, "contents-head", edition_words(style, plan), frame.content_px, cuts)
    blocks = [head]
    owners = blank(head)
    number = 0
    for item_id in plan.order:
        if item_id not in read:
            continue
        number += 1
        item = fact(facts, item_id)
        row = render(
            style,
            "contents-row",
            {
                **item_words(style, item),
                "feature.number": str(number),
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
    primitives, _ = written(stack(blocks), frame, owners=owners)
    return Page(
        n=n,
        role="contents",
        section="contents",
        slack_px=0,
        primitives=primitives,
        refs=dict(pages),
    )
