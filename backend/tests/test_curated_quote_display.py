"""A story shows two of its own quotations large, and the rest in the reading measure.

Owner ruling, 14 December 2026: the number is data (`QUOTE_DISPLAY_SHOWN`, carried by the style's
`quotes_displayed`), the editor decides which of a story's own quote blocks print as display quotes,
the plan states the decision with the reason that names the parameter, and the pour prints the rest
inline. A quote that prints inline is still the author's words: nothing is paraphrased, summarised
or dropped.

The layers under test, in the order they own the decision:

- `editor/quotes.py::quote_blocks` states how many quote blocks a story holds — one fact, one owner
  (the `LongRead` reads the same function);
- `editor/quotes.py::quote_display` chooses which print large, and states why;
- `contracts/quote_display.py::QuoteDisplay` states that every quote block is either shown or
  inline, once.
"""

from __future__ import annotations

from app.curated.contracts.editorial import Feature
from app.curated.contracts.facts import BodyBlock, ItemFacts
from app.curated.editor import PRESETS as EDITOR_PRESETS
from app.curated.editor.longread import LONG_READ_WORDS, long_reads
from app.curated.editor.quotes import QUOTE_DISPLAY_SHOWN, quote_blocks, quote_display
from app.curated.styles import load_style
from tests.curated_editor_fixtures import body_of, edit, edition, facts

FULL = EDITOR_PRESETS["Print"]
STYLE = load_style()

#: A quotation too short to be a pull-quote (12-36 words), so these five never compete for the
#: pull-quote slot: this module tests the cap, and the pull-quote has its own file.
SHORT = "Short quote."
SHORTEST = "Quote, short."


def quoted_item(
    item_id: str = "i1", *, words: int = LONG_READ_WORDS + 400, quotes: int = 5
) -> tuple[ItemFacts, tuple[int, ...]]:
    """A printed full article holding `quotes` of its own quote blocks, and their indices."""
    one = facts(item_id, words=words, minutes=max(1, words // 200))
    body: list[BodyBlock] = []
    indices: list[int] = []
    paragraphs = body_of(words)
    step = max(1, len(paragraphs) // (quotes + 1))
    for index, block in enumerate(paragraphs):
        body.append(block)
        if len(indices) < quotes and index and index % step == 0:
            indices.append(len(body))
            body.append(
                BodyBlock(kind="quote", text=SHORT if len(indices) % 2 else SHORTEST, words=2)
            )
    return one.model_copy(update={"body": body}), tuple(indices)


def plan_of(item: ItemFacts, *, style=STYLE):
    """The paper this one article earns, cut with `style`'s numbers."""
    return edit(edition(item, preset=FULL), style=style)


def feature_of(plan, item: ItemFacts) -> Feature:
    """The feature the editor gave this article."""
    return next(entry for entry in plan.features if entry.item_id == item.item_id)


# --- R1: five quote blocks, two large, three inline ---------------------------------------


def test_a_story_shows_the_first_two_of_its_five_quotes_large() -> None:
    item, indices = quoted_item(quotes=5)
    plan = plan_of(item)
    decision = feature_of(plan, item).quotes
    assert decision is not None, "a printed full story with quotations states how it shows them"
    assert decision.quotes == 5
    assert decision.shown == 2, "the parameter's number, and the owner ruled two"
    assert decision.inline == indices[2:], "the third, fourth and fifth print in the measure"
    assert decision.shown + len(decision.inline) == decision.quotes, "every block stands once"


def test_the_decision_states_the_parameter_it_obeyed() -> None:
    item, _ = quoted_item(quotes=5)
    decision = feature_of(plan_of(item), item).quotes
    assert decision is not None
    assert decision.reason.kind == "art"
    assert decision.reason.code == "art.quotes_displayed"
    assert decision.reason.params == {"quotes_displayed": 2, "quotes": 5}, (
        "the reason names the parameter and the count: `quotes_displayed: 2 of 5`"
    )
    assert "pull_slot" not in decision.reason.params, (
        "no pull quote stands in place here, so nothing was substituted"
    )


def test_the_count_is_one_function_and_the_long_read_reads_it() -> None:
    item, indices = quoted_item(quotes=5)
    assert quote_blocks(item) == indices
    plan = plan_of(item)
    read = next(entry for entry in long_reads(plan, {item.item_id: item}) if entry.item_id == "i1")
    assert read.quotes == len(indices), "the paced read states the number the cap reads"


# --- R2: the parameter is data, and a body with no quotation states no decision -----------------


def test_the_number_is_the_contract_s_and_the_style_carries_it() -> None:
    assert QUOTE_DISPLAY_SHOWN == 2, "the owner's ruling, stated once"
    assert STYLE.quotes_displayed == QUOTE_DISPLAY_SHOWN, "the house style prints the number"


def test_a_parameter_of_one_shows_one_quote_and_puts_four_in_the_measure() -> None:
    item, indices = quoted_item(quotes=5)
    decision = feature_of(
        plan_of(item, style=STYLE.model_copy(update={"quotes_displayed": 1})), item
    )
    assert decision.quotes is not None
    assert decision.quotes.shown == 1, "change the data and the paper changes"
    assert decision.quotes.inline == indices[1:]


def test_a_parameter_of_zero_puts_every_quote_in_the_measure() -> None:
    item, indices = quoted_item(quotes=5)
    decision = feature_of(
        plan_of(item, style=STYLE.model_copy(update={"quotes_displayed": 0})), item
    )
    assert decision.quotes is not None
    assert decision.quotes.shown == 0
    assert decision.quotes.inline == indices


def test_a_parameter_wider_than_the_story_shows_every_quote_it_has() -> None:
    item, _ = quoted_item(quotes=3)
    decision = feature_of(
        plan_of(item, style=STYLE.model_copy(update={"quotes_displayed": 9})), item
    )
    assert decision.quotes is not None
    assert (decision.quotes.shown, decision.quotes.inline) == (3, ())


def test_a_story_with_no_quote_block_states_no_decision() -> None:
    one = facts("i1", words=LONG_READ_WORDS + 400, minutes=8)
    item = one.model_copy(update={"body": body_of(LONG_READ_WORDS + 400)})
    assert quote_blocks(item) == ()
    assert feature_of(plan_of(item), item).quotes is None, (
        "a decision about nothing is not a decision: no rule names a quote that does not exist"
    )


def test_the_helper_decides_from_the_facts_alone() -> None:
    """No plan, no style, no pour: `quote_display` reads the article and the number."""
    item, indices = quoted_item(quotes=5)
    decision = quote_display(item, shown=2)
    assert decision is not None
    assert (decision.quotes, decision.shown, decision.inline) == (5, 2, indices[2:])


# --- R3: a pull quote that stands in place keeps a slot, and the reason says so -----------


#: A quotation inside the pull-quote window: 12-36 words, so the author's own block is the
#: pull-quote where it stands (owner decision 23, Q1) and the cap must count it as a display
#: quote or the page would show three.
PULL = BodyBlock(
    kind="quote",
    text="The hum of an approaching drone has itself become a psychological weapon.",
    words=12,
    by="",
)


def pull_item(
    item_id: str = "i1", *, words: int = LONG_READ_WORDS + 400
) -> tuple[ItemFacts, tuple[int, ...]]:
    """A printed full article whose fifth quotation block is the one the pull-quote takes.

    The quotations stand at the head of the body on purpose: the editor's cut breaks at a topic
    shift, and a quote block that falls past the cut prints nowhere (flow drops a pull-quote whose
    block does not print). This test is about the cap counting the pull quote, not about the cut.
    """
    one = facts(item_id, words=words, minutes=max(1, words // 200))
    quotes = [
        BodyBlock(kind="quote", text=SHORT, words=2),
        BodyBlock(kind="quote", text=SHORTEST, words=2),
        PULL,
        BodyBlock(kind="quote", text=SHORT, words=2),
        BodyBlock(kind="quote", text=SHORTEST, words=2),
    ]
    body = [*quotes, *body_of(words)]
    indices = tuple(range(len(quotes)))
    return one.model_copy(update={"body": body}), indices


def test_the_pull_quote_takes_a_display_slot_and_the_reason_records_the_substitution() -> None:
    item, indices = pull_item()
    plan = plan_of(item)
    feature = feature_of(plan, item)
    assert feature.pull is not None and feature.pull.in_place, "the third quote is the pull quote"
    assert feature.pull.block == indices[2]
    decision = feature.quotes
    assert decision is not None
    assert decision.shown == 2, "a pull quote is a display quote: the page shows no third"
    assert indices[2] not in decision.inline, "the pull quote prints where the author set it"
    assert decision.inline == tuple(
        index for index in indices if index not in (indices[0], indices[2])
    )
    assert decision.reason.params == {
        "quotes_displayed": 2,
        "quotes": 5,
        "pull_slot": indices[2],
    }, "the colophon can say why the second large quote is not the second in reading order"


def test_a_pull_quote_that_is_the_first_quote_states_the_slot_and_substitutes_nothing() -> None:
    """The author's own first quotation is already the first large one: nothing moves."""
    item, indices = pull_item()
    body = list(item.body)
    body[indices[0]], body[indices[2]] = body[indices[2]], body[indices[0]]
    item = item.model_copy(update={"body": body})
    feature = feature_of(plan_of(item), item)
    decision = feature.quotes
    assert decision is not None
    assert feature.pull is not None and feature.pull.block == indices[0]
    assert decision.inline == indices[2:], "the first two print large, in reading order"
    assert decision.reason.params == {
        "quotes_displayed": 2,
        "quotes": 5,
        "pull_slot": indices[0],
    }


def test_the_pull_block_is_the_paper_s_own_choice_and_not_the_cap_s() -> None:
    """The cap never invents a pull quote: an article with no 12-36 word quote has none."""
    item, _ = quoted_item(quotes=5)
    feature = feature_of(plan_of(item), item)
    assert feature.pull is None
    assert feature.quotes is not None and "pull_slot" not in feature.quotes.reason.params
