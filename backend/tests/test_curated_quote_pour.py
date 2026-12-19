"""The pour obeys the editor's quote decision: two large, three in the reading measure.

The editor decides (`tests/test_curated_quote_display.py`); this module proves the composer
prints exactly what the plan states and nothing else. A display quote is the style's `quote`
body block — two rules and a 22 px text — and an inline one is the `paragraph` block at the
body's size, with a paragraph's gap and no rule. The words are the source's own in both cases:
the cap chooses a treatment, never a wording.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.curated.contracts.facts import BodyBlock, ItemFacts
from app.curated.editor import PRESETS
from app.curated.editor.longread import LONG_READ_WORDS
from app.curated.flow import compose
from app.curated.styles import load_style
from tests.curated_editor_fixtures import body_of, edit, edition, facts

FULL = PRESETS["Print"]
STYLE = load_style()
A4 = next(frame for frame in STYLE.frames if frame.frame_id == "a4")

#: Five quotations a testimony would really carry, and each one's own words.
QUOTE_TEXTS = [
    "We were told the water would come back before the summer was over.",
    "Nobody in the ministry would answer the telephone for eleven days.",
    "The district officer signed the order and then left for the capital.",
    "Families are still waiting for the compensation they were promised.",
    "This is the fourth commission of inquiry into the same failure.",
]
#: Each quotation is short on purpose: nothing here is 12-36 words, so no block competes to be
#: the pull-quote and this module tests the cap alone (`test_curated_quote_display` has the
#: pull-quote's own case).
QUOTES = [BodyBlock(kind="quote", text=text, words=len(text.split())) for text in QUOTE_TEXTS]


def quoted_article(style=STYLE) -> tuple[ItemFacts, Any]:
    """A printed full article that opens on a paragraph and then quotes five people.

    `style` is the paper the editor cuts with, because the quote decision is the editor's: a
    paper that allows one quote states it on the plan, and the composer only obeys it.
    """
    one = facts("i1", words=LONG_READ_WORDS + 400, minutes=8)
    paragraphs = body_of(LONG_READ_WORDS + 400)
    item = one.model_copy(update={"body": [paragraphs[0], *QUOTES, *paragraphs[1:]]})
    plan = edit(edition(item, preset=FULL), style=style)
    return item, plan.model_copy(update={"order": ["i1"], "lead": "i1"})


def printed(item: ItemFacts, plan: Any, style=STYLE) -> dict[str, list[Any]]:
    """The composed plan's primitives, by group, for this one article."""
    composed = compose(style=style, plan=plan, facts={item.item_id: item}, frame_id="a4")
    groups: dict[str, list[Any]] = defaultdict(list)
    for page in composed.pages:
        for primitive in page.primitives:
            if primitive.item_id == item.item_id and primitive.group_id:
                groups[primitive.group_id].append(primitive)
    return groups


def display_blocks(groups: dict[str, list[Any]]) -> list[int]:
    """The body blocks the page sets as display quotes: a quotation under a rule.

    A paragraph's group never prints a rule and a display quote's always does (the style's
    `quote-block` is `rule / text / rule`), so the rule on the group is what tells the two
    treatments apart on the plan — no typography is guessed and no new field is needed.
    """
    found = {
        primitive.block_index
        for group, primitives in groups.items()
        if group.startswith("body:")
        for primitive in primitives
        if primitive.type == "rule" and primitive.block_index is not None
    }
    return sorted(found)


def inline_blocks(groups: dict[str, list[Any]]) -> list[int]:
    """The body blocks whose words print in the measure: a quotation and no rule above it."""
    found = {
        primitive.block_index
        for group, primitives in groups.items()
        if group.startswith("body:") and not any(one.type == "rule" for one in primitives)
        for primitive in primitives
        if primitive.kind == "quote" and primitive.type == "text"
    }
    return sorted(index for index in found if index is not None)


def words_by_block(groups: dict[str, list[Any]]) -> dict[int, str]:
    """What each body block prints, its lines joined, so a caller can compare words."""
    said: dict[int, list[str]] = defaultdict(list)
    for primitives in groups.values():
        for primitive in primitives:
            if primitive.type != "text" or primitive.block_index is None:
                continue
            said[primitive.block_index].extend(line.text for line in primitive.lines)
    return {block: " ".join(lines) for block, lines in said.items()}


# --- R4: five quote blocks, two large, three inline ---------------------------------------


def test_two_of_five_quotations_print_large_and_three_in_the_measure() -> None:
    item, plan = quoted_article()
    groups = printed(item, plan)
    assert display_blocks(groups) == [1, 2], "the first two quotations, in reading order"
    assert inline_blocks(groups) == [3, 4, 5], "the rest print as the body prints"


def test_an_inline_quotation_is_the_body_s_own_size_with_no_rule() -> None:
    item, plan = quoted_article()
    groups = printed(item, plan)
    inline = [
        (group, primitive)
        for group, primitives in groups.items()
        if not any(one.type == "rule" for one in primitives)
        for primitive in primitives
        if primitive.kind == "quote" and primitive.type == "text"
    ]
    assert inline, "an inline quotation prints, or the words would be lost"
    body_size = next(
        primitive.size_px
        for primitives in groups.values()
        for primitive in primitives
        if primitive.kind == "paragraph" and primitive.type == "text"
    )
    assert {primitive.size_px for _, primitive in inline} == {body_size}, (
        "the reading measure's size, not the display quote's"
    )
    assert {primitive.role for _, primitive in inline} == {"body"}


def test_every_quotation_prints_its_own_words_once() -> None:
    item, plan = quoted_article()
    said = words_by_block(printed(item, plan))
    for number, block in enumerate(range(1, 6)):
        assert said[block] == QUOTE_TEXTS[number], "the cap changes the treatment, never the words"
    printed_all = " ".join(said.values())
    for text in QUOTE_TEXTS:
        assert printed_all.count(text) == 1, "a quotation prints exactly once, large or inline"


def test_the_cap_prints_no_credit_line_it_was_not_given() -> None:
    item, plan = quoted_article()
    groups = printed(item, plan)
    assert not [group for group in groups if group.startswith(("quote-by:", "pull:"))], (
        "an inline quotation carries no attribution the source did not state"
    )


# --- R5: the parameter is data, and the paper changes with it ----------------------------------


def test_a_paper_that_allows_one_quote_prints_one_large() -> None:
    one = STYLE.model_copy(update={"quotes_displayed": 1})
    item, plan = quoted_article(style=one)
    groups = printed(item, plan, style=one)
    assert display_blocks(groups) == [1], "change the style's number and the page changes"
    assert inline_blocks(groups) == [2, 3, 4, 5]


def test_a_paper_that_allows_every_quote_prints_them_all_large() -> None:
    five = STYLE.model_copy(update={"quotes_displayed": 5})
    item, plan = quoted_article(style=five)
    groups = printed(item, plan, style=five)
    assert display_blocks(groups) == [1, 2, 3, 4, 5]
    assert inline_blocks(groups) == []
