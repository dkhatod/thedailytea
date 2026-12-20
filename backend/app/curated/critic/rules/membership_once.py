"""The once rule: each item is a feature, a pairing line or a row, once."""

from __future__ import annotations

from ..reading import edition_candidates, edition_pool, printed
from .rule_finding import Context, RuleRow, _row


def once(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `once`: each item is a feature, a pairing line or a row, once (§9)."""
    seen = printed(ctx.plan)
    required = set(edition_pool(ctx.editorial))
    rows: list[RuleRow] = []
    for item, mark in sorted(seen.items()):
        if len(mark.groups) > 1:
            rows.append(_row("once.twice", None, item=item, groups=",".join(sorted(mark.groups))))
    missing = sorted(required - set(seen))
    if missing:
        rows.append(_row("once.missing", None, count=len(missing), item=missing[0]))
    foreign = sorted(set(seen) - required - edition_candidates(ctx.editorial))
    if foreign:
        rows.append(_row("once.foreign", None, count=len(foreign), item=foreign[0]))
    return rows
