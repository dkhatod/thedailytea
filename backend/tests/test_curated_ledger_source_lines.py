"""The end panel's source lines have one identity and one authority (ADR-0088 a10 §8).

`source_id` groups the row and names it to the critic; the facts state the name a reader
may see. The owner's stored label locates the source but never prints.
"""

from __future__ import annotations

from app.curated.contracts.editorial import RundownMore
from app.curated.flow.book import cuts_for
from app.curated.flow.furniture import end_panel
from app.curated.styles import load_style
from tests.curated_fixture import EDITIONS, load_editions, load_facts

STYLE = load_style()
FRAME = STYLE.frames[0]
CUTS = cuts_for(STYLE)


def _plan_with_remainder():
    """A rundown edition that names one source the facts can confirm or omit."""
    plan = next(p for p in load_editions() if p.edition_id == EDITIONS["reading"])
    return plan.model_copy(
        update={
            "desks": [],
            "rundown_more": [
                RundownMore(
                    source_id="harbour-source",
                    source_name="harbourfeed",
                    count=1,
                    item_ids=["m-a1"],
                )
            ],
        }
    )


def _printed(panel):
    return " ".join(line.text for primitive in panel.primitives for line in primitive.lines)


def test_the_end_panel_groups_a_remainder_by_source_id_and_prints_its_stated_name() -> None:
    """A stated name prints; the owner's label neither prints nor groups the row."""
    facts = load_facts()
    facts["m-a1"] = facts["m-a1"].model_copy(
        update={
            "source_id": "harbour-source",
            "source_name": "Harbour News",
            "source_name_kind": "stated",
        }
    )
    panel = end_panel(STYLE, _plan_with_remainder(), facts, CUTS, FRAME, room_px=600)
    text = _printed(panel)
    groups = {primitive.group_id for primitive in panel.primitives}
    assert "Harbour News, 1 more" in text, text
    assert "harbourfeed" not in text, text
    assert "rundown:more:harbour-source" in groups, groups


def test_two_sources_with_one_printed_name_share_one_summed_row() -> None:
    """AD Keep2 M1: two AniList feeds read as one source, not a repeated name.

    The facts own the printed name. When two source ids state the same name, the end
    panel prints one row with the summed count instead of two or three rows that a
    reader reads as a fault. The row keeps the largest contributor's anchor.
    """
    facts = load_facts()
    groups = (
        ("harbour-source", ["m-a1", "m-a2"]),
        ("pier-source", ["m-a3", "m-a4", "m-a5"]),
    )
    for source_id, item_ids in groups:
        for item_id in item_ids:
            facts[item_id] = facts[item_id].model_copy(
                update={
                    "source_id": source_id,
                    "source_name": "Harbour News",
                    "source_name_kind": "stated",
                }
            )
    plan = _plan_with_remainder().model_copy(
        update={
            "rundown_more": [
                RundownMore(
                    source_id=source_id,
                    source_name="an owner's label",
                    count=len(item_ids),
                    item_ids=item_ids,
                )
                for source_id, item_ids in groups
            ]
        }
    )
    panel = end_panel(STYLE, plan, facts, CUTS, FRAME, room_px=600)
    text = _printed(panel)
    assert text.count("Harbour News, 5 more") == 1, text
    assert "Harbour News, 2 more" not in text, text
    assert "Harbour News, 3 more" not in text, text
    rows = [
        part
        for part in panel.primitives
        if str(part.group_id or "").startswith("rundown:more:") and part.lines
    ]
    assert len(rows) == 1
    assert rows[0].group_id == "rundown:more:pier-source"


def test_the_end_panel_prints_no_source_line_when_the_fact_omits_the_name() -> None:
    """No stated name and no domain means no source line, not the owner's label."""
    panel = end_panel(STYLE, _plan_with_remainder(), load_facts(), CUTS, FRAME, room_px=600)
    text = _printed(panel)
    assert ", 1 more" not in text, text
    assert "harbourfeed" not in text, text


def test_the_end_panel_prints_a_domain_when_it_is_all_the_source_states() -> None:
    """Owner decision 59 (25 November 2026): a domain beats nothing.

    Facts-keep's F1 refused the host, and the live day lost 10 host rows that were the reader's
    only pointer to 138 items. The host prints as the source wrote it (ADR-0095); the owner's
    label still never prints.
    """
    facts = load_facts()
    facts["m-a1"] = facts["m-a1"].model_copy(
        update={
            "source_id": "harbour-source",
            "source_name": "example.com",
            "source_name_kind": "domain",
        }
    )
    panel = end_panel(STYLE, _plan_with_remainder(), facts, CUTS, FRAME, room_px=600)
    text = _printed(panel)
    assert "example.com, 1 more" in text, text
    assert "harbourfeed" not in text, text
