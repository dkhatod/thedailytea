"""A rundown edition: a day with nothing to feature (owner's decision, 16 November).

`EditorialPlan.kind = "rundown"` has no lead, no features and no pairings; the edition is a
cover and rundown rows, and every item it prints is a row. The critic must accept that plan —
no rule may demand a lead or a feature — while still holding the one rule that matters: every
item is printed exactly once. The plan's own validator ties an empty feature list to the kind,
so these tests build the two shapes by hand and judge them.

The families the plan kind touches are checked here rather than in their own files: `text.py`'s
leadrepeat has nothing to repeat, and `membership.py`'s once must still count every row.
"""

from __future__ import annotations

from app.curated.critic import check
from app.curated.critic.reading import computed_numbers, edition_pool
from app.curated.critic.rules import RULES, rule_of
from tests.test_curated_critic_fixture import (
    LEFT,
    TOP,
    facts_document,
    page,
    rundown_of,
    text,
    world_of,
)

#: A cover with no lead's head on it: the masthead, and nothing the lead would print.
COVER = page(
    1,
    [text(LEFT, TOP - 51, w=646, role="masthead", words="The Daily Tea")],
    role="cover",
)
#: One rundown page: a row for each of the two items the plan names, in the plan's groups.
ROWS = [("r1", "read"), ("s1", "listen")]


def rows_page(items: list[tuple[str, str]] | None = None, n: int = 2):
    """A rundown page: one line a row, in the group the plan names it under."""
    listed = items if items is not None else ROWS
    return page(
        n,
        [
            text(LEFT, TOP + index * 60, item_id=item, group_id=f"rundown:{group}")
            for index, (item, group) in enumerate(listed)
        ],
        section="rundown",
    )


def test_a_rundown_edition_is_judged_and_no_rule_demands_a_lead() -> None:
    """The plan has no lead and no features; the critic runs, and names neither as a fault."""
    edition = rundown_of()
    world = world_of([COVER, rows_page()], editorial=edition)
    assert world.codes("leadrepeat") == []
    assert world.codes("whole") == []
    assert world.codes("once") == []
    rows = check(world.plan, edition, facts_document(edition), world.style)
    assert {rule_of(row.code) for row in rows} <= set(RULES)
    assert {"leadrepeat", "whole", "once"}.isdisjoint({row.code.split(".")[0] for row in rows})


def test_a_rundown_edition_has_nothing_to_repeat_even_with_a_bare_cover() -> None:
    """The guard is the plan's kind, not the cover's ink.
    A cover that prints nothing would otherwise say the cover fails to mark a lead it does
    not have — a finding about `None`, which is what the empty-lead guard exists to stop.
    """
    edition = rundown_of()
    bare = page(1, [], role="cover")
    assert world_of([bare, rows_page()], editorial=edition).codes("leadrepeat") == []


def test_a_rundown_edition_reports_an_item_printed_twice() -> None:
    """A row that is also listed as a page's feature is printed twice, which is the defect."""
    edition = rundown_of()
    twice = page(
        2,
        [
            text(LEFT, TOP, item_id="r1", group_id="rundown:read"),
            text(LEFT, TOP + 60, item_id="s1", group_id="rundown:listen"),
        ],
        section="rundown",
        feats=["r1"],
    )
    assert world_of([COVER, twice], editorial=edition).codes("once") == ["once.twice"]


def test_the_pool_keeps_the_editions_order() -> None:
    """The counted facts read the pool as a list in the edition's order, never as a set.
    A set would break a tie by hash, and the end panel would name one item while the critic
    named another — a true fact reported as wrong.
    """
    edition = rundown_of(rundown=[("read", ["z9", "a1", "m5", "q2", "b8"])])
    assert edition_pool(edition) == ["z9", "a1", "m5", "q2", "b8"]


def test_the_critic_and_the_end_panel_name_the_same_longest_item() -> None:
    """Two items of one length are a tie, and the tie breaks in the edition's own order.
    The critic's copy of the counted facts and the end panel's copy (`words.number_words`)
    must agree word for word; a set on either side would break a tie by hash instead.
    """
    from app.curated.flow.furniture.page_words import number_words

    edition = rundown_of(rundown=[("read", ["r1", "r2", "r3"])])
    facts = facts_document(edition, r1={"minutes": 5}, r2={"minutes": 5}, r3={"minutes": 2})
    counted = computed_numbers(edition, facts)
    printed = number_words(edition, facts)
    assert counted["longest"] == str(printed["numbers.longest"])
    assert counted["shortest"] == str(printed["numbers.shortest"])
    assert counted["longest"].startswith(facts["r1"].title), "the first in order wins the tie"


def test_a_rundown_edition_reports_an_item_it_did_not_print() -> None:
    """The rows the plan names are the rows the edition prints: one missing is a finding."""
    edition = rundown_of()
    short = rows_page([("r1", "read")])
    assert world_of([COVER, short], editorial=edition).codes("once") == ["once.missing"]


def test_a_rundown_edition_still_reports_a_foreign_row() -> None:
    """A row the plan never named prints an item the edition did not choose."""
    edition = rundown_of()
    extra = rows_page([*ROWS, ("x9", "read")])
    assert world_of([COVER, extra], editorial=edition).codes("once") == ["once.foreign"]


def test_an_edition_with_a_lead_still_repeats_no_lead_on_its_cover() -> None:
    """The regression the rundown guard could hide: a normal cover must still mark its lead."""
    world = world_of([COVER, rows_page()])
    assert world.codes("leadrepeat") == ["leadrepeat.not_marked"]
