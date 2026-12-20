"""Rhythm: a page's grid has no empty cell, and no two neighbours are one page printed twice.

The grid rule is the judge's eighth check (`empty_cells_of`). The second is ADR-0113 §4's
finding: two neighbouring reading pages with one shape signature are one page repeated, and
the reader feels it before they can name it. The signature is stated on the plan
(`contracts/page_signature`), so this rule compares data the flow already wrote.
"""

from __future__ import annotations

from itertools import pairwise

from app.curated.contracts.page_signature import READING

from ..grid import empty_cells_of
from .rule_finding import Context, RuleRow, _row


def rhythm(ctx: Context) -> list[RuleRow]:
    """The grid's empty-cell finding, then the repeat of a shape between neighbours."""
    return [*empty_cells_of(ctx), *repeat(ctx)]


def repeat(ctx: Context) -> list[RuleRow]:
    """One finding per neighbouring pair of reading pages that share a shape.

    Furniture pages (the cover, the contents, More) are not reading pages: two of them may
    share a structure and no reader is asked to turn two identical pages. Only a body page
    that repeats the body page before it is the fault ADR-0113 names.
    """
    rows: list[RuleRow] = []
    pages = ctx.plan.pages
    for earlier, page in pairwise(pages):
        if page.role != "body" or earlier.role != "body":
            continue
        if page.shape is None or earlier.shape is None or page.shape != earlier.shape:
            continue
        rows.append(
            _row(
                "rhythm.repeat",
                page.n,
                number=page.n,
                previous=earlier.n,
                shape=page.shape,
                primitive=page.shape.split("|", 1)[0] or READING,
            )
        )
    return rows


__all__ = ["repeat", "rhythm"]
