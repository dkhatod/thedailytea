"""The printed measure (characters per line) against the style's readable range.

Stated, never charged: this rule is not in `RULES`, so it never enters `badness`.
"""

from __future__ import annotations

from app.curated.contracts.common import Reason

from .rule_finding import Context, RuleRow


def measure_off(ctx: Context) -> list[RuleRow]:
    """A body column whose measure (characters per line) leaves the style's readable range.

    **Stated, never charged** (the editorial-quality scout's Adopt-now list): this reading
    is not in `RULES`, so it never enters `badness` and never enters the walk. It reads the
    lines the composer already broke (`Primitive.lines`) on a story's own body primitive;
    one finding per page and column width, carrying the widest line's character count, the
    style's range, and the column's drawn width.
    """
    floor = ctx.style.tokens.measure_floor_chars
    ceil = ctx.style.tokens.measure_ceil_chars
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        seen: set[tuple[int, int]] = set()
        for box in ctx.texts(page):
            primitive = box.primitive
            if primitive is None or primitive.role != "body" or primitive.item_id is None:
                continue
            if len(primitive.lines) < 2:
                continue
            measure = max(len(line.text.strip()) for line in primitive.lines)
            if floor <= measure <= ceil:
                continue
            column = (page.n, primitive.w_px)
            if column in seen:
                continue
            seen.add(column)
            rows.append(
                RuleRow(
                    Reason(
                        kind="critic",
                        code="critic.measure_off",
                        params={
                            "cpl": measure,
                            "floor": floor,
                            "ceil": ceil,
                            "column_px": primitive.w_px,
                        },
                    ),
                    page.n,
                )
            )
    return rows
