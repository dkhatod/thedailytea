"""How the paper states a length in minutes: the cost rule, and its words.

Split out of `contracts/editorial.py` (r11 merge, the cover lane pushed that file past its
ceiling): the plan's models are one responsibility, and the arithmetic that turns words into a
quarter-minute grid and that grid into glyphs or English is another. Nothing here knows what an
edition is, so the editor, the critic and flow may all read it.

This is the single cost rule: the editor estimates with it and flow settles with it, so a
printed minute and a stated minute cannot disagree.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from math import floor
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # page_plan imports editorial, which re-exports this module
    from .common import Mode
    from .facts import ItemFacts
    from .page_plan import Page

#: The smallest cost a printed item can have: a quarter of a reading minute.
MIN_PRINTED_MINUTES = 0.25


def preview_words(item: ItemFacts, preview_paragraphs: int) -> int:
    """The words the preview really prints, from the same cut the flow uses.

    A preview keeps leading paragraphs only: the first heading, quote or picture ends
    the opening. When the body opens with no paragraph, the cut still prints that first
    block, so the estimator prices what prints.
    """
    if preview_paragraphs <= 0:
        return 0
    leading = 0
    for block in item.body:
        if block.kind != "paragraph":
            break
        leading += 1
    count = max(1, min(preview_paragraphs, leading))
    return sum(block.words or 0 for block in item.body[:count])


def printed_words(item: ItemFacts, mode: Mode, preview_paragraphs: int) -> int:
    """The words this item puts on the page in its slot (owner decision 26).

    A feature contributes the words its mode really prints: its own headline and line
    plus the body blocks the mode keeps. A row or a notice contributes its headline
    and line only; the article behind it is not in the reader's hand. Body words are
    the counted facts, never a re-read of the source text. This is the one definition
    the editor prices and the flow re-prices at its own fit step.
    """
    line = len(item.title.split()) + len((item.deck or "").split())
    if mode == "full":
        body = sum(block.words or 0 for block in item.body)
    elif mode == "preview":
        body = preview_words(item, preview_paragraphs)
    else:
        body = 0
    return line + body


def largest_remainder(total: int, weights: Mapping[str, float]) -> dict[str, int]:
    """Whole shares whose sum is exactly `total`, with ties broken by key."""
    grand = sum(weights.values())
    exact = {key: total * weight / grand for key, weight in weights.items()} if grand else {}
    result = {key: floor(value) for key, value in exact.items()}
    left = total - sum(result.values())
    order = sorted(exact, key=lambda key: (-(exact[key] - result[key]), key))
    for key in order[:left]:
        result[key] += 1
    return result


def printed_minutes(words: int, words_per_minute: int) -> float:
    """The reading cost of the words the paper prints, on a quarter-minute grid.

    This is the single cost rule the editor estimates and flow settles. An empty
    body costs nothing; anything printed costs at least a quarter minute.
    """
    if words_per_minute <= 0:
        raise ValueError("a reading speed must be positive")
    if words <= 0:
        return 0.0
    return max(MIN_PRINTED_MINUTES, floor(4 * words / words_per_minute) / 4)


#: Pages the sitting does not buy: the back keeps its own size and the colophon is
#: the paper's own record (decision 43, ADR-0088 amendment 10 §2).
UNPRICED_SECTIONS = frozenset({"more", "colophon"})
#: Groups that name an item but print no reading: the front's indexes (decision 58),
#: the cover's section display and the tail's length label (ADR amendment 12).
FRONT_INDEX_GROUPS = (
    "cover:",
    "contents:",
    "note:",
    "numbers:",
    "cover-sections-display",
    "tail:",
)


def printed_words_by_item(pages: Iterable[Page]) -> dict[str, int]:
    """The one definition of the words an item printed on the paper.

    The ledger prices these atoms, the critic sums them, and the truth probe counts
    them: a primitive's own item (or the item whose picture it captions) owns its
    words once. An index or a tail names an item without printing it again, the back
    and the colophon are indexes, and a primitive with no item is the paper's own
    furniture. A row's headline and line ARE its words; a More or colophon title is
    not (the stated rule, ADR amendment 12).
    """
    by_item: dict[str, int] = {}
    for page in pages:
        if page.section in UNPRICED_SECTIONS:
            continue
        for prim in page.primitives:
            item_id = prim.item_id or prim.picture_item_id
            if item_id is None or (prim.group_id or "").startswith(FRONT_INDEX_GROUPS):
                continue
            by_item[item_id] = by_item.get(item_id, 0) + sum(
                len(line.text.split()) for line in prim.lines
            )
    return by_item


def printed_reading_words(
    pages: Iterable[Page], *, priced_ids: Collection[str] | None = None
) -> int:
    """The words the paper prints, from the one atom counter above.

    `priced_ids`, when given, is the ledger's set of items with an `item.<id>.printed`
    number, so the critic and the ledger cannot disagree about which items the paper
    actually printed.
    """
    by_item = printed_words_by_item(pages)
    if priced_ids is not None:
        by_item = {key: value for key, value in by_item.items() if key in priced_ids}
    return sum(by_item.values())


def source_remainder(source_minutes: float, printed: float) -> float:
    """What the paper holds back: the source's length less what prints now."""
    if source_minutes < 0 or printed < 0:
        raise ValueError("minutes cannot be negative")
    return max(0.0, source_minutes - printed)


def floor_quarter(raw_minutes: float) -> float:
    """The stated figure: floor to a quarter ONCE, so it never exceeds the raw cost."""
    if raw_minutes < 0:
        raise ValueError("minutes cannot be negative")
    return floor(raw_minutes * 4) / 4


def reader_view_minutes(minutes: float) -> int:
    """The whole minutes a Reader View line may state, or zero when there is none."""
    return whole_minutes(minutes) if whole_minutes(minutes) >= 1 else 0


#: The glyph the paper prints for each quarter of a minute.
QUARTER_GLYPHS = ("", "¼", "½", "¾")


def format_minutes(value: float) -> str:
    """The one printed form of a minute: nearest quarter, glyphs, never a decimal.

    A value under a quarter prints nothing (the owner's 23 November ruling): an item
    that short carries no length line at all, rather than "0 min" or a floored one.
    Every minute a reader sees passes through here, from a piece's credit to the
    edition's extent.
    """
    if value < MIN_PRINTED_MINUTES:
        return ""
    quarters = floor(value * 4 + 0.5)
    whole, quarter = divmod(quarters, 4)
    return f"{whole if whole else ''}{QUARTER_GLYPHS[quarter]}"


def whole_minutes(value: float) -> int:
    """A minute count rounded to the nearest whole minute, halves upward."""
    return floor(value + 0.5)


_ONES = (
    "no",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
)
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")


def spelled_minutes(value: float) -> str:
    """A whole minute count in the paper's words, for the spelled masthead.

    The critic calls this on the ledger value, so the words on the cover and the value
    behind them have one authority. Past ninety-nine there is no word to spell it
    with, so the number prints itself.
    """
    count = whole_minutes(value)
    if 0 <= count < len(_ONES):
        word = _ONES[count]
    else:
        tens, unit = divmod(count, 10)
        if tens >= len(_TENS):
            word = str(count)
        else:
            word = _TENS[tens] + (f"-{_ONES[unit]}" if unit else "")
    return f"{word} minute{'' if count == 1 else 's'}"


#: A fraction of a minute in the masthead's own words, matched to `format_minutes`.
QUARTER_WORDS: Mapping[int, str] = {1: "a quarter", 2: "a half", 3: "three-quarters"}


def spelled_extent(value: float) -> str:
    """The masthead's minutes in words, with the same quarter the footer prints.

    `format_minutes` rounds to a quarter; `spelled_minutes` rounds to a whole minute. The
    latter alone made 11.75 read `twelve minutes` beside the footer's `11¾ min` (Judge1 a).
    Flow prints this and the critic checks it, so the two never use different spellings.
    """
    if value < 1:
        # A masthead that says "a half of a minute" is not English. Below a whole
        # minute the paper states the bound, and the footer keeps the quarter glyph.
        return "under a minute"
    whole, quarter = divmod(floor(value * 4 + 0.5), 4)
    if quarter == 0:
        return spelled_minutes(whole)
    fraction = QUARTER_WORDS[quarter]
    if whole == 0:
        return f"{fraction.capitalize()} of a minute"
    counted_minutes = spelled_minutes(whole).removesuffix(" minutes").removesuffix(" minute")
    return f"{counted_minutes} and {fraction} minutes"
