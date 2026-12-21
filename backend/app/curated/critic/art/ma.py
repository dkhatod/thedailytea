"""Unplanned air: an empty region over its share of the page that no shape declared as air.

`docs/art-direction.md` §6: "Air is designed or it is waste. White space is allowed only where
the shape states it … A column that stops short, a band of empty paper at a page foot or a
picture floating in a field is an error, not air." `curated-edition-design.md` §13 states the
number: "a page other than the paper's last is never more than 25 % empty".

The plan declares air in one place: `Page.air`, which the composer sets only for the pages
that breathe by shape (the cover and the lead's opener, page kit §9). So this rule measures
the largest empty rectangle inside the page's own content box and states the finding when the
rectangle is over `art.air_share` of that box and over `art.air_min_px` — the second number
keeps a wide gutter from being called a void.

The 1 December 2026 paper had pages 7, 8, 12 and 14 mostly empty (the manager's morning
review, `harness-local/review/morning-2026-12-01/index.md`): this is the rule that had to see
them, so those four pages are its real falsifier.
"""

from __future__ import annotations

from ..geometry import BACK_ROLE, largest_hole, page_content
from ..rules.rule_finding import Context, RuleRow
from .art_finding import row


def ma(ctx: Context) -> list[RuleRow]:
    """Every page an undeclared empty region makes waste, with the region it measured."""
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        if page.air or page.role == BACK_ROLE or page.n == ctx.last_page:
            continue
        content = page_content(ctx.frame, page)
        area = max(1, content.w * content.h)
        found = largest_hole(ctx.boxes(page), content, content.bottom)
        if found.w * found.h < ctx.art.air_min_px:
            continue
        share = (found.w * found.h) / area
        if share <= ctx.art.air_share:
            continue
        rows.append(
            row(
                ctx,
                "ma.unplanned",
                page.n,
                share=round(share, 3),
                allowed=ctx.art.air_share,
                w=found.w,
                h=found.h,
                slack_px=page.slack_px,
                declared=page.finding is not None,
            )
        )
    return rows


__all__ = ["ma"]
