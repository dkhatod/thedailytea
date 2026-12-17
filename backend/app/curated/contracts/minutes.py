"""How the paper states a length in minutes: the cost rule, and its words.

Split out of `contracts/editorial.py` (r11 merge, the cover lane pushed that file past its
ceiling): the plan's models are one responsibility, and the arithmetic that turns words into a
quarter-minute grid and that grid into glyphs or English is another. Nothing here knows what an
edition is, so the editor, the critic and flow may all read it.

This is the single cost rule: the editor estimates with it and flow settles with it, so a
printed minute and a stated minute cannot disagree.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from math import floor
from typing import TYPE_CHECKING, Literal

from pydantic import Field

from .common import PROSE_KINDS, CuratedModel

if TYPE_CHECKING:  # page_plan imports editorial, which re-exports this module
    from .body_cut import BodyCut
    from .common import Mode
    from .facts import ItemFacts
    from .page_plan import Page

#: The smallest cost a printed item can have: a quarter of a reading minute.
MIN_PRINTED_MINUTES = 0.25
#: Silent reading of English prose, words per minute (Brysbaert 2019).
READING_WORDS_PER_MINUTE = 238
#: Larger measurements are extraction or stream artefacts, not useful lengths.
MAX_READING_MINUTES = 180


def count_words(*parts: str | Sequence[str] | None) -> int:
    """The words in a text, in a list's items, or in any number of them together."""
    total = 0
    for part in parts:
        if part is None:
            continue
        if isinstance(part, str):
            total += len(part.split())
        else:
            total += sum(len(str(item).split()) for item in part)
    return total


class LedgerNumber(CuratedModel):
    """One printed number and the key that authorises it (ADR amendment 10 §1).

    Lives next to the arithmetic that prices it; `editorial` re-exports it for the many
    callers that read it from there.
    """

    key: str = Field(min_length=1)
    value: float = Field(ge=0)
    unit: Literal["minutes", "items"]
    sitting_minutes: int = Field(ge=0)
    item_ids: tuple[str, ...] = ()
    destination: str | None = None

    def display(self) -> str:
        """The printed number: quarter glyphs for minutes, a whole count for items."""
        if self.unit == "items":
            return str(int(self.value))
        return format_minutes(self.value)


class WordAtom(CuratedModel):
    """One printed word count and the role, kind and group that own it."""

    words: int = Field(ge=0)
    role: str
    block_kind: str | None = None
    group_id: str | None = None


def printed_atom_words(atoms: Iterable[WordAtom], *, body_only: bool = False) -> int:
    """The one counter: every atom, or only the body prose of this frame.

    Amendment 12 owns the unfiltered sum (headlines, lines, bylines, captions and
    repeats). The body view adds one role filter for the cut's honest label: an atom
    must print in the body, be a prose block, and carry a body group. A tail, a pull
    quote, a caption and a quote byline name an item without adding body minutes.
    """
    return sum(
        atom.words
        for atom in atoms
        if not body_only
        or (
            atom.role == "body"
            and atom.block_kind in PROSE_KINDS
            and (atom.group_id or "").startswith("body:")
        )
    )


def printed_words(item: ItemFacts, mode: Mode, cut: BodyCut | int | None = None) -> int:
    """The words this item puts on the page: its line plus its printed body.

    A feature's body is exactly the editor's cut; a row or a notice prints no body.
    There is no paragraph-count path here, so a preset or a fit step cannot shorten prose.
    """
    line = len(item.title.split()) + len((item.deck or "").split())
    body = 0
    if mode == "full":
        body = (
            cut.body_words
            if cut is not None and hasattr(cut, "body_words")
            else sum(block.words or 0 for block in item.body)
        )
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


#: The paper's own back matter, by the section id a page states: More, which lists what the day
#: did not print, and the colophon, which records how the paper was made. One name, because
#: three questions ask the same one — the sitting does not buy these pages (decision 43,
#: ADR-0088 amendment 10 §2), a desk's sheets stand before them, and a name line is their own.
#: A department is never one of them, so no engine line has to name a desk.
BACK_MATTER_SECTIONS = frozenset({"more", "colophon"})
#: The old name, kept for the one caller that reads it as pricing (decision 43).
UNPRICED_SECTIONS = BACK_MATTER_SECTIONS
#: Groups that name an item but print no reading: the front's indexes (decision 58),
#: the cover's section display and the tail's length label (ADR amendment 12).
FRONT_INDEX_GROUPS = (
    "cover:",
    "contents:",
    "note:",
    "numbers:",
    "cover-sections-display",
    "tail",
)


def printed_words_by_item(pages: Iterable[Page], *, body_only: bool = False) -> dict[str, int]:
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
            by_item[item_id] = by_item.get(item_id, 0) + printed_atom_words(
                [
                    WordAtom(
                        words=len(line.text.split()),
                        role=str(prim.role),
                        block_kind=prim.kind,
                        group_id=prim.group_id,
                    )
                    for line in prim.lines
                ],
                body_only=body_only,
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


def reading_minutes(words: int) -> int | None:
    """Whole minutes to read `words` at the house speed, rounded up.

    One definition, owned by the contracts: the facts adapter and the frame's cut
    record both state a source's total minutes from it.
    """
    if words <= 0 or words > MAX_READING_MINUTES * READING_WORDS_PER_MINUTE:
        return None
    return -(-words // READING_WORDS_PER_MINUTE)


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


def clock_text(seconds: int) -> str:
    """A stated running time in the words a film's edge print uses: `36:46`.

    One form for every stated second: whole minutes and the seconds left over, minutes
    counted past the hour rather than split into hours, because that is how the sources
    and the sleeves state them (`63:54` for a record, `80:38` for a podcast). A film
    whose source states 2206 seconds reads `36:46`; the minute line (`37 min`) is the
    fallback only for a version that states no second at all.
    """
    whole, rest = divmod(max(0, int(seconds)), 60)
    return f"{whole}:{rest:02d}"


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
