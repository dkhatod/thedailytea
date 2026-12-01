"""The long-read craft: every long article the paper prints paces itself from inside.

Owner decision 23 is CRAFT, not a bold move. It is per item: this module decides which
printed article the paper may pace (`long_reads`), what the per-item reason states
(`long_read_reason`), and where the article's own pull-quote lands. The four bold moves live
in `editor.direction`; the reason codes and the measured params are the same family.

Nothing is invented. The candidates are the article's own verbatim spans (`facts.quotables`),
the pictures are its own (`item_pictures`), and a commerce item or an article a desk prints
as a row is refused with the one fact that withheld it (owner decisions 23, 24; decision 17).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.curated.contracts.common import JsonScalar, Reason
from app.curated.contracts.editorial import (
    QUOTE_MAX_WORDS,
    QUOTE_MIN_WORDS,
    EditorialPlan,
    PullQuote,
)
from app.curated.contracts.eligibility import EligibilityRules
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.facts.form import judge_form
from app.curated.facts.quotables import Quotable, quotables

from .eligibility import eligibility_of
from .types import EditError

#: The words a SOURCE states before the paper paces its article from inside (decision 23,
#: manager 30 Nov 2026): the full story, not the cut the sitting bought. A 1,500-word piece
#: cut to 600 is still a long read, and reading the cut made the reason unreachable.
LONG_READ_WORDS = 1200
#: How far after its source a pull-quote lands: about two A4 pages, so two pull-quotes can
#: never stand closer than this and the reader never meets one twice on the same spread.
SLOT_WORDS = 1200
#: The body a pull-quote leaves after itself, so it lands inside the article, not on its end.
PULL_TAIL_WORDS = 150

# --- long_read (owner decision 23) ---------------------------------------------------------


@dataclass(frozen=True)
class LongRead:
    """One printed article the paper paces from inside, and the pull-quote it earned."""

    item_id: str
    words: int
    pictures: int
    quotes: int
    pull: Quotable | None
    pull_at: int
    """The body words that stand before the pull-quote: where flow prints it."""
    pull_in_place: bool = False
    """The pull-quote is the article's own quote block, printed large where it stands.

    Owner decision 23 (Q1, 23 Nov): a quote block of 12-36 words IS the pull-quote in its
    own place, so nothing repeats and flow inserts no second item. Only an excerpt of a
    longer quotation, or of the article's prose, repeats, and only once per article.
    """


def is_commerce(item: ItemFacts) -> bool:
    """Whether the facts state that this item sells something (owner decision 24)."""
    return (
        judge_form(
            title=item.title,
            deck=item.deck,
            body=item.body,
            kind=item.kind,
        ).form
        == "commerce"
    )


def prints_full(plan: EditorialPlan, item_id: str) -> bool:
    """Whether the desks paper prints this article whole, not as a row (decision 17).

    A desk whose format is `briefing`, `agenda`, `watch_grid` or `digest` prints its items
    as rows and only lets its lead open above them (`flow/deskflow.build_desks`), so a long
    article on such a desk prints as a line and has no page to pace. Pacing it anyway is
    the "earned but invisible" defect the architect named: the reason must say
    `no_printable_form` instead. A plan without desks prints its features as sections.
    """
    if not plan.desks:
        return True
    if plan.lead is not None and item_id == plan.lead:
        return True
    for desk in plan.desks:
        if item_id in desk.item_ids:
            return desk.format == "feature"
    return False


def long_reads(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    eligibility: EligibilityRules | None = None,
) -> tuple[LongRead, ...]:
    """Every printed full article long enough to be paced from inside, in reading order.

    Decision 23 is craft, not a rare move: EVERY long article is paced, so this is a rule
    over the plan and not a single choice. A commerce article is not paced: decision 24
    refuses a bold move to commerce, and the pacing is the same craft rule. An article the
    desks print as a row is not paced, because the paper prints no page for it.
    """
    modes = {feature.item_id: feature.mode for feature in plan.features}
    found: list[LongRead] = []
    for item_id in plan.order:
        item = facts.get(item_id)
        if item is None or modes.get(item_id) != "full" or item.text_extent != "full":
            continue
        if not eligibility_of(item, eligibility).eligible or is_commerce(item):
            continue
        if not prints_full(plan, item_id):
            continue
        feature = next((f for f in plan.features if f.item_id == item_id), None)
        cut = getattr(feature, "cut", None)
        # The SOURCE's length decides a long read: a piece cut to a page is still a long
        # read, and reading the cut made `art.long_read` unreachable (ruling, 30 Nov 2026).
        words = body_words(item)
        if words < LONG_READ_WORDS:
            continue
        bound = None if cut is None or cut.kind != "at_break" else cut.end_block
        pull, at, in_place = _pull_quote(item, max_block=bound)
        found.append(
            LongRead(
                item_id=item_id,
                words=words,
                pictures=len(item_pictures(item)),
                quotes=sum(1 for block in item.body if block.kind == "quote"),
                pull=pull,
                pull_at=at,
                pull_in_place=in_place,
            )
        )
    return tuple(found)


def long_read_of(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    item_id: str,
    eligibility: EligibilityRules | None = None,
) -> LongRead | None:
    """The pacing this article earned, or None. Flow reads it; the editor decided it."""
    for read in long_reads(plan, facts, eligibility):
        if read.item_id == item_id:
            return read
    return None


def _pull_quote(
    item: ItemFacts, *, max_block: int | None = None
) -> tuple[Quotable | None, int, bool]:
    """The article's own quotation the paper sets large, where it lands, and how.

    Owner decision 23 (Q1, 23 Nov): when the article's own `quote` block is 12-36 words it
    IS the pull-quote, set large where the author put it, and nothing repeats (in place).
    Otherwise an excerpt repeats at most once, one slot (`SLOT_WORDS`, about two A4 pages)
    into the article: the first direct quotation its prose embeds before the slot, reading
    order deciding so the record is deterministic. An article that holds no quotation sets
    none, and the reason states `pull_words: 0` rather than inventing a sentence.
    """
    found = [
        candidate
        for candidate in quotables(item)
        if max_block is None or candidate.index <= max_block
    ]
    for candidate in found:
        block = item.body[candidate.index]
        if (
            candidate.block_kind == "quote"
            and (block.text or "").strip() == candidate.text
            and QUOTE_MIN_WORDS <= candidate.words <= QUOTE_MAX_WORDS
        ):
            return candidate, candidate.at_words, True
    for candidate in found:
        if candidate.block_kind != "paragraph":
            # A quotation the author already set as a quote block prints where the author
            # put it; an excerpt of it would print one sentence twice on facing pages. The
            # paper sets the article's PROSE quotation large instead.
            continue
        if candidate.at_words <= SLOT_WORDS:
            return candidate, SLOT_WORDS, False
    return None, 0, False


def pull_quote_of(item: ItemFacts, quote: Quotable, *, at_words: int) -> PullQuote:
    """The contract the plan carries: the span's character range, and where it stands.

    The editor chooses the words; the plan states only where they are, so the source's prose
    never travels in the plan and flow slices exactly the characters the editor measured.
    A span that is not inside its block is a fact bug: the paper may not print a sentence
    the source did not set, so the range is asserted against the block's own text.
    """
    block = item.body[quote.index]
    text = block.text or ""
    begin = text.find(quote.text)
    if begin < 0:
        raise EditError("a pull-quote's span is not inside the block it names")
    return PullQuote(
        block=quote.index,
        begin=begin,
        end=begin + len(quote.text),
        at_words=at_words,
        in_place=False,
    )


def pacing(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    eligibility: EligibilityRules | None = None,
) -> dict[str, PullQuote]:
    """The pull-quote each paced article's feature carries, keyed by item id.

    Flow never calls the editor: the editor decides here, the plan states the decision on
    the feature (`Feature.pull`), and flow slices the span it names. An article with no
    quotation carries no entry, and its reason states `pull_words: 0`.
    """
    out: dict[str, PullQuote] = {}
    for read in long_reads(plan, facts, eligibility):
        if read.pull is None:
            continue
        out[read.item_id] = pull_quote_of(
            facts[read.item_id], read.pull, at_words=read.pull_at
        ).model_copy(update={"in_place": read.pull_in_place})
    return out


def item_pictures(item: ItemFacts) -> tuple[Picture, ...]:
    """The item's own pictures, once each: its lead picture and the ones its body prints."""
    found: list[Picture] = []
    seen: set[str] = set()
    for picture in (item.picture, *(block.picture for block in item.body)):
        if picture is None:
            continue
        key = picture.url or ""
        if key in seen:
            continue
        seen.add(key)
        found.append(picture)
    return tuple(found)


def long_read_reason(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    item_id: str,
    eligibility: EligibilityRules | None = None,
) -> Reason:
    """The per-item reason for one printed article the paper could pace (decision 23).

    CRAFT is not a bold move, so the decision lives on the item, not in `ArtDirection`: the
    reader of the plan sees `art.long_read` with the words, pictures and pull-quote the
    pacing rests on, or `art.long_read_refused` with the one fact that withheld it — a short
    article, a commerce item (`art.commerce`), or an article the desks print as a row
    (`no_printable_form`, decision 17).
    """
    item = facts[item_id]
    verdict = eligibility_of(item, eligibility)
    words = body_words(item)
    if verdict.reason is not None and not verdict.eligible:
        # The one editor rule: a conversation from a show is never a reading page.
        return verdict.reason
    if not prints_full(plan, item_id):
        # Decision 17: the reason states the sheet fact that withheld the pacing, and the
        # style's sentence for it reads no number, so `params` states none.
        return Reason(kind="art", code="art.long_read_unprinted", params={})
    if is_commerce(item):
        # Decision 24, the one commerce reason every art decision shares.
        return Reason(kind="art", code="art.commerce", params={})
    if words < LONG_READ_WORDS:
        return Reason(
            kind="art",
            code="art.long_read_refused",
            params={"words": words, "need_words": LONG_READ_WORDS},
        )
    for read in long_reads(plan, facts, eligibility):
        if read.item_id != item_id:
            continue
        # The style's sentence reads exactly these three numbers. Where the words stand is
        # the `Feature.pull` contract beside this reason, not a number the sentence prints.
        on: dict[str, JsonScalar] = {
            "words": read.words,
            "pictures": read.pictures,
            "pull_words": read.pull.words if read.pull is not None else 0,
        }
        return Reason(kind="art", code="art.long_read", params=on)
    # A long, printed, non-commerce article is always in `long_reads`; this guard keeps the
    # function total if that ever stops being true.
    return Reason(
        kind="art",
        code="art.long_read_refused",
        params={"words": words, "need_words": LONG_READ_WORDS},
    )


def paced_items(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    eligibility: EligibilityRules | None = None,
) -> tuple[str, ...]:
    """Every printed full article the paper may pace, in reading order: the reason's domain."""
    modes = {feature.item_id: feature.mode for feature in plan.features}
    return tuple(
        item_id
        for item_id in plan.order
        if (item := facts.get(item_id)) is not None
        and modes.get(item_id) == "full"
        and item.text_extent == "full"
    )


def body_words(item: ItemFacts) -> int:
    """The words an item's own body sets, as facts state or count them."""
    return sum(
        block.words if block.words is not None else len(block.text.split()) for block in item.body
    )
