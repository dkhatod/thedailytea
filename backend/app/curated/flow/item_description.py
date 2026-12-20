"""The source description fallback for item words, split from item_lengths at its budget."""

from __future__ import annotations

from app.curated.contracts.facts import ItemFacts


def _description(facts: ItemFacts) -> str:
    """The source's own first sentence, for a video that states no deck.

    A video's facts hold no deck, so the `watch` head prints the opening sentence of the
    source's own description instead of an empty line (page kit §5, the owner's decision of
    16 November). One sentence, cut at the first full stop, question mark or exclamation, and
    no word the source did not write.
    """
    paragraph = next(
        (block.text for block in facts.body if block.kind == "paragraph" and block.text), ""
    )
    text = " ".join(paragraph.split())
    for end in (". ", "? ", "! "):
        at = text.find(end)
        if at >= 0:
            return text[: at + 1]
    return text
