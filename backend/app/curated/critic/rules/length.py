"""Compare actual printed text with the editorial extent, not the planned text."""

from .base import Context, RuleRow, _row

# Brysbaert (2019), the same reading rate used by the facts builder.
READING_WORDS_PER_MINUTE = 238


def length(ctx: Context) -> list[RuleRow]:
    """Report printed words beyond 115% of the edition's stated extent."""
    words = sum(
        len(line.text.split())
        for page in ctx.plan.pages
        for primitive in page.primitives
        for line in primitive.lines
    )
    extent = ctx.editorial.extent
    minutes = extent.read + extent.watch + extent.listen
    if words * 100 <= minutes * READING_WORDS_PER_MINUTE * 115:
        return []
    return [_row('length.over_sitting', words=words, extent_minutes=minutes)]
