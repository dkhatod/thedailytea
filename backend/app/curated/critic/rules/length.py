"""Compare actual printed text with the editorial extent, not the planned text."""

from app.curated.contracts.minutes import printed_reading_words

from .rule_finding import Context, RuleRow, _row

# Brysbaert (2019), the same reading rate used by the facts builder.
READING_WORDS_PER_MINUTE = 238


def length(ctx: Context) -> list[RuleRow]:
    """Report the ledger's item words beyond 115% of the edition's stated extent.

    A' (24 Nov): the old rule counted every text primitive, including cover teasers
    and contents labels, so a quarter-minute rundown was called over the sitting for
    printing 216 glyphs of which only 58 were reading. `contracts.minutes` now owns
    one definition of printed reading words; this rule only reads it, with the ledger's
    priced item ids when the edition carries them.
    """
    priced_ids = {
        key[len("item.") : -len(".printed")]
        for key in ctx.editorial.ledger.numbers
        if key.startswith("item.") and key.endswith(".printed")
    }
    words = printed_reading_words(ctx.plan.pages, priced_ids=priced_ids or None)
    extent = ctx.editorial.extent
    minutes = extent.read + extent.watch + extent.listen
    if words * 100 <= minutes * READING_WORDS_PER_MINUTE * 115:
        return []
    return [_row("length.over_sitting", words=words, extent_minutes=minutes)]
