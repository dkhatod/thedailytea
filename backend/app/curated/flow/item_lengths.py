"""The words an item's length line states, and the one key behind each figure.

Split out of `pieces.py` at amendment 13: an edited cut's head and tail must read the
same keyed body figure, and that rule is about pricing, not about column geometry.
"""

from __future__ import annotations

import re

from app.curated.contracts.editorial import (
    EditorialPlan,
    Ledger,
    format_minutes,
)
from app.curated.contracts.facts import ItemFacts, source_display_name
from app.curated.contracts.form import form_of
from app.curated.contracts.minutes import reader_view_minutes
from app.curated.contracts.style import Style
from app.curated.contracts.titles import title_key

from .keyed import Keyed, keyed


def _source_key(facts: ItemFacts) -> str:
    """The ledger key of an item's stated length, the number `length_label` prints."""
    return f"item.{facts.item_id}.source"


def length_label(style: Style, facts: ItemFacts, ledger: Ledger | None = None) -> Keyed:
    """`16 min read`, in the paper's own words for the unit (page kit §4).

    The words print the source's own stated length, so they carry that item's
    `item.<id>.source` key when the plan has a ledger (ADR amendment 10 §1).
    """
    if facts.length is None or facts.unrecoverable is not None:
        # A short entry has no reading length: the owner's 23 November ruling. Its one
        # sentence and pointer are the whole entry, wherever the row prints.
        return Keyed("")
    value = format_minutes(facts.length.value)
    if not value:
        return Keyed("")
    words = style.labels.get(f"length.{facts.length.unit}", "{n}")
    text = words.replace("{n}", value)
    number = ledger.numbers.get(_source_key(facts)) if ledger is not None else None
    return keyed(number, text)


def reader_view_words(facts: ItemFacts, ledger: Ledger | None = None) -> Keyed:
    """`N min more in Reader View`, only for a read item whose remainder is a minute.

    The number is the item's `.more` key, not its source length: a watch or listen item
    has no remainder key at all (decision 46). Without a ledger there is no printed
    cost to subtract, so no figure is invented.
    """
    if ledger is None or facts.length is None or facts.length.unit != "read":
        return Keyed("")
    number = ledger.numbers.get(f"item.{facts.item_id}.more")
    if number is None:
        return Keyed("")
    minutes = reader_view_minutes(number.value)
    if minutes < 1:
        # The line keeps its place at the foot of the opening, but states no figure.
        return Keyed("Continues in the reader view.")
    return keyed(number, f"{minutes} min more in Reader View")


def item_words(
    style: Style, facts: ItemFacts, ledger: Ledger | None = None
) -> dict[str, str | Keyed]:
    """The slots a block names about an item, from the item's facts (page kit §5).

    A commerce row names its form in the creator slot: the editor keeps a deals post out
    of the features, so the printed row must say what kind of thing it is.
    """
    creator = facts.creator.name
    source = source_display_name(facts) or ""
    submitter = style.labels.get("credit.submitter_prefix", "")
    if source and submitter and facts.creator.creator_id.startswith(submitter):
        # A source's submitter is not the publisher: the paper credits the source.
        creator = source
    # A handle is not a byline: the style names the shape, so a desk can change it.
    handle = style.labels.get("credit.handle_shape")
    if handle and creator and re.fullmatch(handle, creator):
        creator = ""
    if form_of(facts) == "commerce":
        label = style.labels.get("form.commerce", "Deals")
        creator = f"{label} · {creator}"
    deck = facts.deck or ""
    if deck and title_key(deck) == title_key(facts.title):
        deck = facts.brief or ""
    return {
        "item.title": facts.title,
        "item.creator": creator,
        "item.outlet": source,
        "item.deck": deck,
        "item.description": _description(facts),
        "item.series": facts.series or "",
        "item.length": length_label(style, facts, ledger),
        "item.when": facts.when.at.date().isoformat() if facts.when else "",
        "item.time": facts.when.at.strftime("%H:%M") if facts.when else "",
        "item.episode": str(facts.episode) if facts.episode is not None else "",
        "item.of": str(facts.of) if facts.of is not None else "",
        "item.place": facts.place or "",
        "item.brief": facts.brief or deck or _description(facts),
        "item.source": source or facts.creator.name,
    }


def printed_length(
    style: Style,
    plan: EditorialPlan,
    facts: ItemFacts,
    *,
    short: bool = False,
    cut: object = None,
) -> Keyed:
    """An item's stated slot, priced by the settled ledger when it has one.

    A reading item's cost is the words this edition prints; the source's own length
    is a separate ledger key. A watch or listen item has no printed cost, so it keeps
    its stated length (ADR amendment 10 §1).

    The words and their key come from one ledger value, so the piece never prints a
    number that a later pass has to match to a key by parsing the text. `short` is the back
    page's register — a list says `4 min`, where an article's head says `4 min read` — and
    the number and its key are the same either way.
    """
    if facts.unrecoverable is not None:
        return length_label(style, facts, plan.ledger)  # the one short-entry rule
    ledger = plan.ledger
    if ledger is not None and (
        cut is not None or facts.item_id is not None
    ):
        # An edited cut's head states the same body figure as its tail. The key is
        # unique per item in this frame; a full cut leaves no cut key at all.
        cut_keys = [
            number
            for key, number in ledger.numbers.items()
            if key.startswith(f"item.{facts.item_id}.cut.") and key.endswith(".printed")
        ]
        explicit = getattr(cut, "printed_number", None)
        number = explicit or (cut_keys[0] if len(cut_keys) == 1 else None)
        if number is not None:
            value = format_minutes(number.value)
            return keyed(number, f"{value} min" if short else f"{value} min read")
    key = f"item.{facts.item_id}.printed"
    more = f"item.{facts.item_id}.more"
    if ledger is not None and key in ledger.numbers and more in ledger.numbers:
        number = ledger.number(key)
        value = format_minutes(number.value)
        if not value:
            return Keyed("")
        return keyed(number, f"{value} min" if short else f"{value} min read")
    return _short_length(style, facts, ledger) if short else length_label(style, facts, ledger)


def _short_length(style: Style, facts: ItemFacts, ledger: Ledger | None) -> Keyed:
    """`4 min`: the same stated length without its unit clause, for a list's right column."""
    if facts.length is None:
        return Keyed("")
    value = format_minutes(facts.length.value)
    if not value:
        return Keyed("")
    words = style.labels.get("length.short", "{n} min")
    number = ledger.numbers.get(_source_key(facts)) if ledger is not None else None
    return keyed(number, words.replace("{n}", value))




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


