"""A pairing line the paper does not print, and the plan's own word about it (§8.0).

One fact: which of `plan.pairings` printed. B1b-2 found the plan outliving the line
(`flow/feature_sections.py:176-200`); this set makes the build state it.
"""

from __future__ import annotations

from tests.test_curated_sections import _plan, build


def test_a_pairing_line_that_does_not_print_is_stated_by_the_plan() -> None:
    """§8.0 and set 22's census: the build says which pairing lines the paper prints.

    The heavy fixture plans six pairing lines and the paper prints two: a reading page prints no
    other story (D59, am.29 §13), so four return to the rundown with a reason; the lead's cover
    cannot hold its pairing, so its items return to the rundown (§8.0). Until this set the
    plan kept all six and said nothing about the three that never printed, so a reader of the
    plan could not tell a printed line from a returned one (B1b-2's finding,
    `flow/feature_sections.py:176-200`). The build now states one `pairing.returned` reason per
    returned pairing -- naming the feature and its items -- and those items print as ordinary
    rows and never as a pairing line.
    """
    plan = _plan("heavy")
    sections = build("heavy")
    returned = [one for one in sections.pairing_returns if one.code == "pairing.returned"]
    assert len(returned) == 4, [one.params for one in returned]
    said = {str(one.params["feature"]) for one in returned}
    assert said <= {pairing.feature_id for pairing in plan.pairings}
    assert len({pairing.feature_id for pairing in plan.pairings} - said) == 2
    rows = {
        item.item_id
        for section in sections
        for group in (section.groups or ())
        for item in group.rows
        if item.item_id
    }
    printed_lines = {
        item.item_id
        for section in sections
        for item in section.items
        if item.item_id and (item.group_id or "").startswith("pairing")
    }
    from app.curated.flow.more_entries import _pool

    # A returned item prints as a rundown row or falls to More through the printed-id
    # authority (`_pool`); it never prints as a pairing line.
    pool = set(_pool(plan))
    for one in returned:
        items = str(one.params["items"]).split(",")
        assert items and items[0], one.params
        for item_id in items:
            assert item_id in rows or item_id in pool, (item_id, sorted(rows))
            assert item_id not in printed_lines, (item_id, sorted(printed_lines))
