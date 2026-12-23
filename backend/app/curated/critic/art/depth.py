"""Type in depth: a figure may cross a title's box, but it may not swallow the title.

`docs/art-direction.md` §9's "type in depth" puts a title or a numeral *behind* the figure — the
look of the cover and of the atelier page. ADR-0122 makes that a stated stack (`z` on every
primitive, the cut-out above the text). The law that keeps it readable is one measurement: a
figure drawn above a title may cover at most `art.title_cover_share` of the title's own box
(owner, D217). Past it the words are a texture, not a title.

The share is measured on the two boxes the plan states (a title's, and a clipped figure's
`drawn_box`), so it costs one pass and reads nothing the reader would have to re-measure. A
per-letter measurement would be finer; the plan carries line boxes, not glyph boxes, and the box
share is the conservative read (it counts the air between letters as covered).
"""

from __future__ import annotations

from app.curated.contracts.page_boxes import drawn_box
from app.curated.contracts.page_plan import Primitive

from ..piece import TITLE_ROLES
from ..rules.rule_finding import Context, RuleRow
from .art_finding import row


def _area(box: tuple[int, int, int, int]) -> int:
    return max(0, box[2]) * max(0, box[3])


def _overlap(one: tuple[int, int, int, int], other: tuple[int, int, int, int]) -> int:
    left = max(one[0], other[0])
    top = max(one[1], other[1])
    right = min(one[0] + one[2], other[0] + other[2])
    bottom = min(one[1] + one[3], other[1] + other[3])
    return max(0, right - left) * max(0, bottom - top)


def title_covered(ctx: Context) -> list[RuleRow]:
    """Every title a figure draws over more than the style's own share of."""
    rows: list[RuleRow] = []
    limit = ctx.art.title_cover_share
    for page in ctx.plan.pages:
        figures: list[tuple[int, Primitive]] = []
        for one in page.primitives:
            if one.clip is not None and one.z is not None:
                figures.append((one.z, one))
        for title in page.primitives:
            if title.type not in ("text", "rows") or title.role not in TITLE_ROLES:
                continue
            box = drawn_box(title)
            area = _area(box)
            if area <= 0:
                continue
            covered = 0
            for z, figure in figures:
                if z <= (title.z if title.z is not None else 0):
                    continue
                covered += _overlap(box, drawn_box(figure))
            share = min(1.0, covered / area)
            if share > limit:
                rows.append(
                    row(
                        ctx,
                        "depth.title_covered",
                        page.n,
                        item=title.item_id or "",
                        role=title.role,
                        share=round(share, 3),
                        limit=limit,
                    )
                )
    return rows


__all__ = ["title_covered"]
