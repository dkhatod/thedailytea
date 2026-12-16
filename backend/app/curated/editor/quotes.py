"""Which of a story's own quote blocks the page sets large (owner ruling, 14 December 2026).

A source marks a block as a quotation, and a quote-dense testimony can mark eleven of them. The
page's voice is two of them: the rest is still the author's words, read in the measure. The count
is a fact about the article, so this module decides and the plan carries the decision
(`contracts.quote_display`); flow prints what it is given and never re-decides.

Two things this module does not own:
- the pull-quote (owner decision 23, `editor.longread`). It is one large quote per long read and
  it stands where the author set it; when it stands in place it takes one of these slots, so the
  page still shows the parameter's number and never one more.
- the treatment. A display quote is the style's `quote` body block and an inline one is its
  `paragraph` block: the pour chooses between blocks the style already states.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.common import JsonScalar, Reason
from app.curated.contracts.editorial import QUOTE_DISPLAY_SHOWN, Feature, PullQuote, QuoteDisplay
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style

#: Re-exported: the number is the contract's (`contracts.editorial`), and the editor reads it as
#: its fallback when a plan is cut without a style. One statement of the value, two readers.
__all__ = ["QUOTE_DISPLAY_SHOWN", "quote_blocks", "quote_display", "with_quote_display"]


def quote_blocks(item: ItemFacts) -> tuple[int, ...]:
    """Every body block the source set as a quotation, by index, in reading order.

    The one counter of this fact: `editor.longread` states the same number on `LongRead.quotes`
    through this function, so a paced article and the cap can never disagree about how many
    quotations a story holds.
    """
    return tuple(index for index, block in enumerate(item.body) if block.kind == "quote")


def quote_display(
    item: ItemFacts, *, shown: int, pull: PullQuote | None = None
) -> QuoteDisplay | None:
    """The story's quote decision, or None when its body holds no quote block.

    The first `shown` quote blocks print large. A pull-quote that stands in place keeps a slot:
    when the author's own quote block is not already among those, it takes the last one's place,
    so the page shows the parameter's number and not one more (the parameter is a page limit, and a pull
    quote is a display quote). `pull_slot` states that block whenever one of the shown blocks IS
    the in-place pull-quote, so the colophon can say which large quote the author set.
    """
    blocks = quote_blocks(item)
    if not blocks:
        return None
    shown = max(0, min(shown, len(blocks)))
    display = list(blocks[:shown])
    if (
        pull is not None
        and pull.in_place
        and shown
        and pull.block in blocks
        and pull.block not in display
    ):
        display[-1] = pull.block
    params: dict[str, JsonScalar] = {"quotes_displayed": len(display), "quotes": len(blocks)}
    if pull is not None and pull.in_place and pull.block in display:
        params["pull_slot"] = pull.block
    return QuoteDisplay(
        quotes=len(blocks),
        shown=len(display),
        inline=tuple(block for block in blocks if block not in display),
        reason=Reason(kind="art", code="art.quotes_displayed", params=params),
    )


def with_quote_display(
    features: Sequence[Feature],
    facts: Mapping[str, ItemFacts],
    pulls: Mapping[str, PullQuote],
    *,
    style: Style | None,
) -> list[Feature]:
    """Every printed article's quote decision, stamped on the plan the composer reads.

    One pass, one place: the number is the style's (`quotes_displayed`), and the contract's
    default answers for a plan cut without a style. A story the paper prints as a row has no body
    to decide about, and a preview prints no body of its own, so both state no decision and print
    exactly as they did before this rule existed.
    """
    shown = QUOTE_DISPLAY_SHOWN if style is None else style.quotes_displayed
    return [
        feature.model_copy(
            update={
                "quotes": quote_display(
                    facts[feature.item_id], shown=shown, pull=pulls.get(feature.item_id)
                )
            }
        )
        if feature.mode == "full" and feature.item_id in facts and facts[feature.item_id].body
        else feature
        for feature in features
    ]
