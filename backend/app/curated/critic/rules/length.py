"""Compare actual printed text with the editorial extent, not the planned text."""

from .base import Context, RuleRow, _row

# Brysbaert (2019), the same reading rate used by the facts builder.
READING_WORDS_PER_MINUTE = 238

#: The pages the sitting does not buy words for. The sitting is the reader's minutes:
#: the back (`more`) keeps its own fixed size and is not part of them (owner decision 43),
#: and the colophon is the paper's own record, not reading matter. ADR-0088 amendment 10
#: §2 states the law: the sitting binds the front, not the back.
UNPRICED_SECTIONS = frozenset({"more", "colophon"})


def length(ctx: Context) -> list[RuleRow]:
    """Report printed words beyond 115% of the edition's stated extent."""
    words = sum(
        len(line.text.split())
        for page in ctx.plan.pages
        if page.section not in UNPRICED_SECTIONS
        for primitive in page.primitives
        for line in primitive.lines
    )
    extent = ctx.editorial.extent
    minutes = extent.read + extent.watch + extent.listen
    if words * 100 <= minutes * READING_WORDS_PER_MINUTE * 115:
        return []
    return [_row('length.over_sitting', words=words, extent_minutes=minutes)]
