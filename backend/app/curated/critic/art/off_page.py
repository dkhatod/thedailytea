"""Ink past the foot: a page whose lowest block stands below the paper's own bottom edge.

`docs/art-direction.md` §6 and the page kit: a page is a box, and nothing prints outside it.
The cover composer gives every page a foot (`Frame.height_px`); a block that reaches past it
is set where the reader cannot see all of it — the press proof shows a headline running for
250 lines off a phone page (1 December 2026, the two services reds' own day).

This rule REPORTS, it does not refuse. ORDER.md Layer 2 and D40 put the refusal after the
page-shapes fit law (BRIEF-B1b): until a shape that does not fit falls to the next rung, one
overflowing stack would kill a whole edition over a layout, which is the wrong trade. When
the fit law lands, this finding becomes the refusal by flipping one word in
`styles/magazine/art.json` — the severity row `"off_page": "error"` — because every art
finding already travels to the plan and to the review page (C2).

A block that is itself taller than the page is a different fact: no rung can print it, so the
composer's own boundary refuses it (`services/curated_compose.py::_refuse_unsettable`,
`page_unsettable`). This rule names the whole page's overhang, refusal or not.
"""

from __future__ import annotations

from ..geometry import deepest_ink
from ..rules.rule_finding import Context, RuleRow
from .art_finding import row


def off_page(ctx: Context) -> list[RuleRow]:
    """One finding per page whose ink stands below the page's own foot."""
    foot = ctx.frame.height_px
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        over = [part for part in page.primitives if part.y_px + part.h_px > foot]
        if not over:
            continue
        bottom = deepest_ink(over)
        rows.append(
            row(
                ctx,
                "off_page.past_foot",
                page.n,
                bottom_px=round(bottom, 1),
                foot_px=foot,
                over_px=round(bottom - foot, 1),
                blocks=len(over),
                tallest_px=round(max(part.h_px for part in over), 1),
                roles=",".join(sorted({str(part.role) for part in over})),
            )
        )
    return rows


__all__ = ["off_page"]
