"""The cover prints the lead once, as the lead — the `leadrepeat` text rule."""

from __future__ import annotations

from ..reading import group_of
from .rule_finding import Context, RuleRow, _row


def leadrepeat(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `leadrepeat`: the cover prints the lead once, and not in its list (§5).

    A rundown edition has no lead to print (the owner's decision of 16 November): nothing to
    repeat, so nothing to report.
    """
    cover = next((page for page in ctx.plan.pages if page.role == "cover"), None)
    if cover is None:
        return [_row("leadrepeat.no_cover")]
    lead = ctx.editorial.lead
    if lead is None:
        return []
    rows: list[RuleRow] = []
    marked = any(
        box.primitive is not None
        and box.primitive.item_id == lead
        and group_of(box.primitive) in ("cover", "contents", "")
        for box in ctx.boxes(cover)
    )
    if not marked:
        rows.append(_row("leadrepeat.not_marked", cover.n, lead=lead))
    if lead in cover.refs:
        rows.append(_row("leadrepeat.listed", cover.n, lead=lead))
    return rows
