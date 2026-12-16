"""A page shows no more of a story's own quotations large than the style allows.

The count is the page's and the limit is the style's, so a paper that allows three is judged by
three and the house paper by two. The rule reads the plan only: a display quote is a body group
that prints a rule under the quotation's own text, because the style's `quote-block` is
`rule / text / rule` and a paragraph prints no rule at all.
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts.style import Style
from app.curated.critic import rules as critic
from tests.test_curated_critic_fixture import (
    COLS,
    STYLE,
    TOP,
    World,
    page,
    rule,
    text,
    world_of,
)

#: The item a hand-built page quotes. The fixture's edition features it in full.
ITEM = "a1"


def display_quote(block: int, *, column: int = 0, y: int = TOP, item: str = ITEM) -> list[Any]:
    """One quotation set large: the style's `quote-block` is a rule, its text, and a rule."""
    group = f"body:{block}"
    return [
        rule(COLS[column], y, w=306, item_id=item, group_id=group, block_index=block),
        text(
            COLS[column],
            y + 1,
            h=104,
            size=22,
            role="body",
            kind="quote",
            block_index=block,
            item_id=item,
            group_id=group,
            words="a quotation",
        ),
    ]


def inline_quote(block: int, *, y: int = TOP, item: str = ITEM) -> list[Any]:
    """One quotation read in the measure: the body's text, and no rule above it."""
    return [
        text(
            COLS[0],
            y,
            h=27,
            size=18,
            role="body",
            kind="quote",
            block_index=block,
            item_id=item,
            group_id=f"body:{block}",
            words="a quotation",
        )
    ]


def one_page(*groups: list[Any]) -> World:
    """A world whose page 1 prints exactly these blocks."""
    primitives = [one for group in groups for one in group]
    return world_of([page(1, primitives)])


def capped(shown: int) -> Style:
    """The same fixture judged by a style that allows `shown` large quotes a story."""
    return STYLE.model_copy(update={"quotes_displayed": shown})


# --- R6: the rule bites, and names the count -----------------------------------------------


def test_a_page_with_three_large_quotes_fails_a_paper_that_allows_two() -> None:
    world = one_page(
        display_quote(1),
        display_quote(2, y=TOP + 200),
        display_quote(3, y=TOP + 400),
    )
    rows = world.rows("quotes")
    assert [row.code for row in rows] == ["quotes.over_cap"]
    assert rows[0].page == 1
    assert rows[0].params == {"item": ITEM, "shown": 3, "cap": 2}, (
        "the finding names the count and the parameter, so a reader can check both"
    )


def test_two_large_quotes_pass_a_paper_that_allows_two() -> None:
    world = one_page(display_quote(1), display_quote(2, y=TOP + 200), inline_quote(3, y=TOP + 400))
    assert world.rows("quotes") == []


def test_inline_quotations_never_count_against_the_cap() -> None:
    world = one_page(*[inline_quote(block, y=TOP + block * 40) for block in range(1, 6)])
    assert world.rows("quotes") == [], "the measure is not the page's voice"


# --- R7: the induced falsifier — the same page, a paper that allows one --------------------


def test_the_same_page_fails_when_the_paper_allows_one() -> None:
    primitives = [*display_quote(1), *display_quote(2, y=TOP + 200)]
    strict = capped(1)
    world = world_of([page(1, primitives)], style=strict)
    rows = world.rows("quotes")
    assert [row.code for row in rows] == ["quotes.over_cap"]
    assert rows[0].params == {"item": ITEM, "shown": 2, "cap": 1}
    # The same page under the house paper's two: green. One number moved, the verdict flipped.
    assert world_of([page(1, primitives)]).rows("quotes") == []


# --- R8: nothing measured is not a pass ---------------------------------------------------


def test_a_page_with_no_quotation_reports_nothing() -> None:
    assert one_page().rows("quotes") == []


def test_another_item_s_quotes_are_counted_per_item_not_per_page() -> None:
    world = one_page(display_quote(1), display_quote(2, item="r1", y=TOP + 200))
    assert world.rows("quotes") == [], "two stories printing one each is not one story printing two"


def test_a_plan_whose_feature_states_no_decision_is_judged_by_the_style_alone() -> None:
    """The rule reads the style's number, never the plan's own record: a plan that forgot to
    state a decision cannot exempt itself."""
    world = world_of(
        [
            page(
                1,
                [*display_quote(1), *display_quote(2, y=TOP + 200), *display_quote(3, y=TOP + 400)],
            )
        ]
    )
    assert all(feature.quotes is None for feature in world.editorial.features)
    assert [row.code for row in world.rows("quotes")] == ["quotes.over_cap"]


def test_the_rule_is_in_the_rule_set_and_names_its_own_codes() -> None:
    assert critic.RULES["quotes"] is critic.membership.quotes
    world = world_of([page(1, [*display_quote(1), *display_quote(2), *display_quote(3)])])
    for row in critic.check(world.plan, world.editorial, world.facts, world.style):
        if row.rule == "quotes":
            assert row.code.startswith("quotes.")
            assert row.finding.kind == "limit"
