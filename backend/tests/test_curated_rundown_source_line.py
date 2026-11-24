"""The rundown's remainder on a real day: every unlisted item stays reachable by source.

Moved from `test_curated_furniture.py` (size budget) when r11 Clean changed the source line
to the stated name or literal domain (ADR-0088 amendment 10 §8).
"""

from __future__ import annotations

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.flow.book import cuts_for
from app.curated.styles import load_style


def _live_panel() -> tuple[str, EditorialPlan, dict[str, ItemFacts]]:
    """The live day's end panel: the printed text and the facts, or nothing without a corpus."""
    from app.curated.dev.review import _real_days
    from app.curated.flow import book

    style = load_style()
    live = next((day for day in _real_days() if day[0].startswith("live")), None)
    if live is None:
        raise RuntimeError("corpus absent")
    _name, plan, pool = live
    facts = {item.item_id: item for item in pool}
    composed = book.compose(
        style=style, plan=plan, facts=facts, cuts=cuts_for(style), frame_id="a4"
    )
    text = " ".join(
        line.text for page in composed.pages for part in page.primitives for line in part.lines
    )
    return text, plan, facts


def test_the_rundown_s_remainder_prints_on_a_real_day() -> None:
    """`rundown_more`: 259 items on live-2026-11-16 print nowhere unless the end panel says so.

    The owner's decision (plan §8.0): the rundown keeps the rows the paper can print, then one
    line a source — `BBC News, 24 more` — so every item stays reachable. The panel carries them,
    each line grouped by its source.
    """
    from app.curated.dev.review import _real_days

    if not any(day[0].startswith("live") for day in _real_days()):
        return  # the open corpus is private and absent
    text, plan, facts = _live_panel()
    assert plan.rundown_more, "the day states the items the rundown did not list"
    for entry in plan.rundown_more:
        # Owner decision 59 (25 November 2026): a domain beats nothing. Only `omitted` prints
        # no row; the stated name, the plugin's own label and the literal host all print.
        fact = next(
            (
                facts[item_id]
                for item_id in entry.item_ids
                if item_id in facts and facts[item_id].source_name
            ),
            None,
        )
        if fact is None or fact.source_name_kind == "omitted":
            continue
        assert f"{fact.source_name}, {entry.count} more" in text, fact.source_name


def test_a_source_that_states_only_a_domain_still_names_its_row() -> None:
    """Owner decision 59: the live day keeps the four rows that name a host, and no more.

    These rows were the finding that ended Facts-keep F1: dropping them lost the reader's
    only pointer to 22 items. The host is the source's own statement (ADR-0095), so the row
    prints `theverge.com, 10 more` and never a name the paper invented.
    """
    from app.curated.dev.review import _real_days

    if not any(day[0].startswith("live") for day in _real_days()):
        return  # the open corpus is private and absent
    text, plan, facts = _live_panel()
    hosts = sorted(
        f"{facts[item_ids[0]].source_name}, {entry.count} more"
        for entry in plan.rundown_more
        if (item_ids := [one for one in entry.item_ids if one in facts])
        and facts[item_ids[0]].source_name_kind == "domain"
    )
    assert "theverge.com, 10 more" in hosts, hosts
    for row in hosts:
        assert row in text, row
