"""The critic refuses a furniture count that lies, and accepts one that reads the ledger.

ADR-0088 amendment 10 §1 says every printed count and minute is the ledger's; §8 says counts
agree in number and the contents numbers only the desks that print. A count can lose its key,
disagree in number, print a zero the owner's rule omits, or leave a minute word with no figure.
Each case is one row of this file, on a hand-built page, so the rule is proved on its own.
"""

from __future__ import annotations

from app.curated.contracts.editorial import LedgerNumber
from app.curated.contracts.page_plan import PagePlan
from app.curated.critic.rules.rule_finding import Context
from app.curated.critic.rules.printed_ledger import number_disagrees
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edition, facts, make_plan
from tests.test_curated_critic_fixture import page as page_of
from tests.test_curated_critic_fixture import plan_of, text

STYLE = load_style()
ITEM = facts("count-i1", minutes=12, words=714, source="count-src", outlet="Count Notes")
SHORT = facts("count-i2", minutes=2, words=120, source="count-src", outlet="Count Notes")
EDITORIAL = make_plan(edition(ITEM, SHORT, source_desks={"count-src": "news"}))
LEDGER = EDITORIAL.ledger
assert LEDGER is not None

#: The fixture day's own numbers: two items held, three minutes printed, one feature.
HELD = LEDGER.numbers["desk.news.held"]
PRINTED = LEDGER.numbers["desk.news.printed"]
LEFT = LEDGER.numbers["desk.news.left"]
FEATURES = LEDGER.numbers["edition.features"]


def rows(words: str, numbers: list[LedgerNumber] | None = None) -> list[str]:
    """The rule's codes on a contents page printing `words` with `numbers`."""
    primitive = text(
        0,
        0,
        306,
        role="label",
        words=words,
        item_id=None,
        group_id="contents:list",
        numbers=numbers or [],
    )
    plan: PagePlan = plan_of([page_of(1, [primitive], role="contents")]).model_copy(
        update={"ledger": LEDGER}
    )
    return [row.code for row in number_disagrees(Context.of(plan, EDITORIAL, {}, STYLE))]


def test_an_unkeyed_count_is_refused() -> None:
    assert rows("Briefing · 2 stories") == ["number_unkeyed"]


def test_a_keyed_count_is_accepted() -> None:
    """The premise: the day's own figures. `desk.news.printed` prices the cut the page shows
    (2.42 min), so the row states the ledger's digit, never the source's three minutes."""
    assert (
        rows(f"Briefing · {HELD.display()} stories · {PRINTED.display()} min", [HELD, PRINTED])
        == []
    )


def test_a_keyed_count_of_one_that_prints_a_plural_is_refused() -> None:
    """ADR §8: counts agree in number — `1 feature`, never `1 features`."""
    codes = rows("1 features", [FEATURES])
    assert codes == ["count_disagrees"], codes


def test_a_keyed_zero_cell_is_refused() -> None:
    """The owner's rule of 15 November: a zero cell is not printed."""
    codes = rows(
        f"{HELD.display()} stories · {PRINTED.display()} min · {LEFT.display()} more",
        [HELD, PRINTED, LEFT],
    )
    assert codes == ["number_zero"], codes


def test_a_minute_word_with_no_figure_is_refused() -> None:
    codes = rows("Briefing · 2 stories · min", [HELD])
    assert codes == ["minute_wordless"], codes


def test_an_item_title_s_digits_are_not_the_edition_s_figures() -> None:
    """A source's own words (`3 stories`) print under an item's name and are not a count."""
    primitive = text(
        0,
        0,
        306,
        role="title",
        words="3 stories from the archive",
        item_id="count-i1",
        group_id="cover:list",
    )
    plan = plan_of([page_of(1, [primitive], role="cover")]).model_copy(update={"ledger": LEDGER})
    assert number_disagrees(Context.of(plan, EDITORIAL, {}, STYLE)) == []
