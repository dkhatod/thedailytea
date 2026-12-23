"""The once rule: each item is a feature, a pairing line or a row, once."""

from __future__ import annotations

from ..occurrences import scan_placements
from ..reading import edition_candidates, edition_pool
from .rule_finding import Context, RuleRow, _row


def once(ctx: Context) -> list[RuleRow]:
    """One logical placement per item, and the edition accounted for."""
    scan = scan_placements(ctx.plan)
    seen = scan.occurrences
    rows: list[RuleRow] = []
    for item in sorted(seen):
        primary = [mark for mark in seen[item] if mark.continuation_of is None]
        if len(primary) > 1:
            rows.append(
                _row(
                    "once.twice",
                    None,
                    item=item,
                    groups=",".join(sorted({mark.klass for mark in primary})),
                    count=len(primary),
                )
            )
    for item, page in scan.orphan_continuations:
        rows.append(_row("once.continuation", page, item=item))
    required = list(dict.fromkeys(edition_pool(ctx.editorial)))
    placed = set(seen)
    for item in required:
        if item not in placed:
            rows.append(_row("once.missing", None, item=item))
    allowed = edition_candidates(ctx.editorial)
    for item in sorted(placed - set(required) - allowed):
        rows.append(_row("once.foreign", None, item=item))
    return rows
