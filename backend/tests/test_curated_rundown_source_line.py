"""The rundown's remainder on a real day: every unlisted item stays reachable by source.

Moved from `test_curated_furniture.py` (size budget) when r11 Clean changed the source line
to the stated name or literal domain (ADR-0088 amendment 10 §8).
"""

from __future__ import annotations

from app.curated.flow.book import cuts_for
from app.curated.styles import load_style


def test_the_rundown_s_remainder_prints_on_a_real_day() -> None:
    """`rundown_more`: 259 items on live-2026-11-16 print nowhere unless the end panel says so.

    The owner's decision (plan §8.0): the rundown keeps the rows the paper can print, then one
    line a source — `BBC News, 24 more` — so every item stays reachable. The panel carries them,
    each line grouped by its source.
    """
    from app.curated.dev.review import _real_days
    from app.curated.flow import book

    style = load_style()
    live = next(day for day in _real_days() if day[0].startswith("live"))
    _name, plan, pool = live
    assert plan.rundown_more, "the day states the items the rundown did not list"
    facts = {item.item_id: item for item in pool}
    composed = book.compose(
        style=style, plan=plan, facts=facts, cuts=cuts_for(style), frame_id="a4"
    )
    text = " ".join(
        line.text for page in composed.pages for part in page.primitives for line in part.lines
    )
    groups = {part.group_id for page in composed.pages for part in page.primitives if part.group_id}
    for entry in plan.rundown_more:
        # Source-line ruling: the stated name or literal domain prints, never the owner slug.
        printed = next(
            (
                facts[item_id].source_name
                for item_id in entry.item_ids
                if item_id in facts and facts[item_id].source_name
            ),
            entry.source_name,
        )
        if not printed or (facts[entry.item_ids[0]].source_name_kind == "domain"
                           if entry.item_ids and entry.item_ids[0] in facts else False):
            # More5 (25 Nov merge) states F1 in `group_source_name`: a host is provenance,
            # never a publisher, so a group whose only name is a domain prints no row at all.
            # The item stays reachable on the More page; the panel just names no host.
            continue
        assert f"{printed}, {entry.count} more" in text, printed
        if printed == entry.source_name:
            assert f"rundown:more:{entry.source_id}" in groups, entry.source_id
