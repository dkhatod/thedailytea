"""A cut story is owed one continuation row on the back page, and nothing is printed twice.

Rulings D128/D130: a story the paper printed in part states `article.cut` with the minutes it
printed and the minutes in full, on one row that opens the rest in Reader. A story printed whole
owes nothing, and a story that printed as a brief row was never cut — naming it would be a
second print of the same story (ADR-0117).
"""

from __future__ import annotations

from app.curated.flow import cut_trace
from app.curated.flow.book import compose
from app.curated.flow.more_cuts import CUT_CODE, rows
from app.curated.flow.more_entries import collect_more, printed_ids
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, with_a_stated_break
from tests.test_curated_editor import edition, facts

STYLE = load_style()


def _plan():
    """One lead with a cut, one shorter cut beside it, and one article that prints whole."""
    pool = [
        with_a_stated_break(
            facts("lead", minutes=8, words=600, ways=3, source="src1", title="Ferry strike ends")
        ),
        with_a_stated_break(
            facts(
                "beside",
                minutes=6,
                words=600,
                ways=3,
                source="src2",
                title="Library hours extended",
            )
        ),
        facts("whole", minutes=1, words=120, source="src1", title="A one-minute note"),
    ]
    return edit(edition(*pool, source_desks={"src1": "news", "src2": "news"})), {
        item.item_id: item for item in pool
    }


def _bound(plan, facts_):
    """The plan as the pour binds it: every cut's two figures in the ledger."""
    found = cut_trace.numbers(plan, facts_, STYLE, "a4")
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **found}})
    return plan.model_copy(update={"ledger": ledger})


def test_a_cut_story_owes_one_continuation_with_both_figures() -> None:
    plan, facts_ = _plan()
    bound = _bound(plan, facts_)
    found = rows(bound, bound.ledger, STYLE, {"lead"})
    assert [row.item_id for row in found] == [plan.lead], [row.item_id for row in found]
    lead = found[0]
    assert lead.desk_id == "news"
    # The figures are the ledger's own keys (the key carries the cut id; the row reads the
    # prefix), never parsed from the label's words.
    prefix = f"item.{lead.item_id}.cut."
    figures = {
        key.rsplit(".", 1)[1]: value.value
        for key, value in bound.ledger.numbers.items()
        if key.startswith(prefix)
    }
    assert set(figures) == {"printed", "total"}
    assert (lead.printed_min, lead.total_min) == (figures["printed"], figures["total"])
    assert lead.total_min > lead.printed_min


def test_a_story_printed_as_a_brief_is_not_called_a_cut() -> None:
    """The second cut has an edit of its own, but the frame poured no body for it."""
    plan, facts_ = _plan()
    bound = _bound(plan, facts_)
    beside = next(feature for feature in plan.features if feature.item_id == "beside")
    assert beside.cut is not None and beside.cut.kind == "at_break"
    assert "beside" not in {row.item_id for row in rows(bound, bound.ledger, STYLE, {"lead"})}


def test_a_story_printed_whole_owes_nothing() -> None:
    plan, facts_ = _plan()
    bound = _bound(plan, facts_)
    whole = next((one for one in plan.features if one.item_id == "whole"), None)
    assert whole is None or whole.cut is None or whole.cut.kind == "full"
    assert "whole" not in {row.item_id for row in rows(bound, bound.ledger, STYLE, {"lead"})}


def test_the_back_page_names_the_continuation_once_with_article_cut() -> None:
    plan, facts_ = _plan()
    bound = _bound(plan, facts_)
    paper = compose(style=STYLE, plan=bound, facts=facts_, frame_id="a4")
    assert paper.ledger is not None, "a composed paper carries the ledger its figures came from"
    owed = collect_more(
        bound,
        facts_,
        paper.ledger,
        printed=printed_ids(*paper.pages),
        bodies=frozenset(paper.printed_bodies),
        style=STYLE,
        frame_id="a4",
    )
    cuts = [entry for entry in owed.entries if entry.item_id == plan.lead]
    assert len(cuts) == 1, [entry.item_id for entry in owed.entries]
    reason = cuts[0].reason
    assert reason.code == CUT_CODE
    assert set(reason.params) >= {"item", "printed_min", "total_min"}
    # ADR-0117: the row is the item's continuation, not a second print of the story.
    assert plan.lead in paper.printed_bodies
    ids = printed_ids(*paper.pages)
    assert plan.lead in ids
