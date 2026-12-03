"""The words an item's length line states, and the one key behind each figure.

Split out of `pieces.py` at amendment 13: an edited cut's head and tail must read the
same keyed body figure, and that rule is about pricing, not about column geometry.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

from app.curated.contracts.body_cut import BodyCut
from app.curated.contracts.editorial import (
    EditorialPlan,
    Ledger,
    format_minutes,
)
from app.curated.contracts.facts import ItemFacts, source_display_name
from app.curated.contracts.form import form_of
from app.curated.contracts.minutes import reader_view_minutes
from app.curated.contracts.style import Style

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


def _host_of(url: str | None) -> str:
    """The site a reader reaches, from the item's own link; no scheme, no `www.`."""
    return (urlparse(url or "").hostname or "").removeprefix("www.")


def credit_of(style: Style, facts: ItemFacts) -> tuple[str, str]:
    """The publisher this item is credited to, and its author when the publisher stated one.

    An aggregator's item names the site it links to: neither the feed ("Hacker News: Front
    Page") nor the user who posted the link is its author (F4). Every other item keeps its
    stated source and its creator, and a maker the source states for the work itself wins:
    an episode's creator slot holds its show only because the source names no person, so
    printing both says the show twice and the studio never.
    """
    aggregators = {
        one.strip()
        for one in style.labels.get("credit.aggregator_sources", "").split(",")
        if one.strip()
    }
    from_aggregator = bool(
        {facts.outlet or "", facts.source_id, facts.source_id.removeprefix("src-")} & aggregators
    )
    if from_aggregator:
        return _host_of(facts.url) or source_display_name(facts) or "", ""
    return source_display_name(facts) or "", facts.studio or facts.creator.name


def item_words(
    style: Style, facts: ItemFacts, ledger: Ledger | None = None
) -> dict[str, str | Keyed]:
    """The slots a block names about an item, from the item's facts (page kit §5).

    A commerce row names its form in the creator slot: the editor keeps a deals post out
    of the features, so the printed row must say what kind of thing it is.
    """
    publisher, author = credit_of(style, facts)
    # One name prints once: a channel that is also its source (`Vox · Vox`) names the
    # same maker twice, and the reader learns nothing from the second.
    creator = " · ".join(dict.fromkeys(part for part in (publisher, author) if part))
    source = publisher
    # A handle is not a byline: the style names the shape, so a desk can change it.
    handle = style.labels.get("credit.handle_shape")
    if handle and creator and re.fullmatch(handle, creator):
        creator = ""
    if form_of(facts) == "commerce":
        label = style.labels.get("form.commerce", "Deals")
        creator = f"{label} · {creator}"
    # The facts state the deck a main may print: the builder cleans a label, a repeated
    # title and the body's own first paragraph out of it (M2, ruling 30 Nov 2026).
    deck = facts.deck or ""
    # A short entry's row prints the considered sentence AND its reader-facing pointer, and
    # `deck` is where facts compose both (`facts/build.py`); its `brief` is the sentence
    # alone. `short_entry_block` names the row that prints it.
    brief = (deck or facts.brief) if facts.unrecoverable is not None else (facts.brief or deck)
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
        "item.brief": brief or _description(facts),
        # The ledger of newsrooms (ADR-0134 §1.4): a list, never a count of the paper's own assets.
        "item.coverage": _coverage_ledger(style, facts),
        "item.source": source or facts.creator.name,
    }


def _coverage_ledger(style: Style, facts: ItemFacts) -> str:
    """`From Reuters · Also AP, BBC +11`: the newsrooms that filed this story, in a list.

    The style states the sentence and the number of names it spends. One newsroom is stated
    plainly (`Filed by Reuters`), because "Also" of nothing is a sentence about the paper and not
    about the story. Empty when the source states no coverage: the line takes no room.
    """
    stated = facts.coverage
    if stated is None or not stated.outlets:
        return ""
    first, rest = stated.outlets[0], list(stated.outlets[1:])
    if not rest:
        return _words(style, "coverage.ledger_alone", "Filed by {first}", first=first)
    shown = rest[: _coverage_names(style)]
    more = len(rest) - len(shown)
    return _words(
        style,
        "coverage.ledger",
        "From {first} · Also {rest}{more}",
        first=first,
        rest=", ".join(shown),
        more=(
            _words(style, "coverage.ledger_more", " +{more}", more=more) if more > 0 else ""
        ),
    )


def _coverage_names(style: Style) -> int:
    """How many newsroom names the ledger prints before it counts the rest."""
    raw = style.labels.get("coverage.names", "2")
    try:
        return max(1, int(raw))
    except ValueError:
        return 2


def _words(style: Style, label: str, fallback: str, **values: object) -> str:
    """One sentence from the style's labels, or the house text when the row states none."""
    pattern = style.labels.get(label) or fallback
    try:
        return pattern.format(**values)
    except (KeyError, IndexError):
        return fallback.format(**values)


def _cut_prefix_minutes(style: Style, cut: BodyCut | None, end_block: int | None) -> float | None:
    """The minutes of the cut prefix this frame prints, from the one body counter.

    Answers None when the item is not a cut body at all (a notice, a watch item), so the
    caller keeps the ledger's own figure for it.
    """
    if cut is None or cut.kind != "at_break":
        return None
    from app.curated.contracts.minutes import floor_quarter

    from .cut_trace import prefix_words

    words = prefix_words(cut, end_block if end_block is not None else (cut.end_block or 0))
    if not words:
        return None
    return floor_quarter(words / style.words_per_minute)


def printed_length_of_cut(
    style: Style, cut: BodyCut | None, end_block: int | None = None, *, short: bool = False
) -> Keyed | None:
    """The minutes of the cut prefix this frame prints, or None when it is not a cut body.

    This is the one figure a main states over itself, under it and in the ledger (owner,
    30 November 2026). A style row changes the words-per-minute; nothing else may.
    """
    printed = _cut_prefix_minutes(style, cut, end_block)
    if printed is None:
        return None
    value = format_minutes(printed)
    if not value:
        return Keyed("")
    return Keyed(f"{value} min" if short else f"{value} min read")


def printed_length(
    style: Style,
    plan: EditorialPlan,
    facts: ItemFacts,
    *,
    short: bool = False,
    cut: BodyCut | None = None,
    end_block: int | None = None,
) -> Keyed:
    """An item's stated slot, priced by the words this frame prints of it.

    One printed-minutes authority (owner, 30 November 2026): a main's `N min read`, its desk
    line, the contents, the masthead and the ledger state the minutes of the words the paper
    prints. The source's own length stays a separate ledger key and is never silently
    rewritten (ADR amendment 10 §1).

    `cut` is the editor's cut and `end_block` the block this frame ended at: with both, the
    figure comes from the cut's own prefix, so a head cannot disagree with the page under it.
    `short` is the back page's register — a list says `4 min`, a head `4 min read`.
    """
    if facts.unrecoverable is not None:
        return length_label(style, facts, plan.ledger)  # the one short-entry rule
    ledger = plan.ledger
    stated = printed_length_of_cut(style, cut, end_block, short=short)
    if stated is not None:
        return stated
    if ledger is not None and (cut is not None or facts.item_id is not None):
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
