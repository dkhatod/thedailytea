"""The edition's shape is data: change the numbers and the paper changes, with no code change.

Owner, D151: "extensible — all this should be easy to change". The paper's length, the number of
reads a desk opens with, the pages one read may take, the fill a last page must hold and the lines
a section end may cost all live in the style's `pages.shapes` row (and the desk rows' `page_cap`).
This test is the proof: it composes one fixture day twice, changing ONLY those numbers.
"""

from __future__ import annotations

from app.curated.flow import cut_trace
from app.curated.flow.book import compose
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, with_a_stated_break
from tests.test_curated_editor import edition, facts

STYLE = load_style()


def _plan(style):
    """Four articles on one desk, each with a body long enough to be cut."""
    pool = [
        with_a_stated_break(facts(f"a{index}", minutes=8, words=600, ways=3, source=f"s{index}"))
        for index in range(4)
    ]
    plan = edit(edition(*pool, source_desks={f"s{index}": "news" for index in range(4)}))
    found = cut_trace.numbers(plan, {item.item_id: item for item in pool}, style, "a4")
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **found}})
    return plan.model_copy(update={"ledger": ledger}), {item.item_id: item for item in pool}


def _composed(style):
    plan, item_facts = _plan(style)
    return compose(style=style, plan=plan, facts=item_facts, frame_id="a4")


def _short(style):
    """The same style, asked for a shorter paper with fewer, shorter reads. Data only."""
    shape = style.pages.shape("long")
    frames = dict(shape.frames)
    frames["a4"] = frames["a4"].model_copy(update={"page_target": 16, "reads_max": 2})
    short = style.pages.model_copy(
        update={
            "shapes": {
                **style.pages.shapes,
                "long": shape.model_copy(update={"frames": frames}),
            }
        }
    )
    desks = [
        row.model_copy(update={"page_cap": 1}) if row.id == "news" else row for row in style.desks
    ]
    return style.model_copy(update={"pages": short, "desks": desks}), frames["a4"]


def test_a_shorter_paper_is_data_only() -> None:
    """`page_target 25 -> 16`, `reads_max 6 -> 2`, `news page_cap 2 -> 1`: the paper obeys."""
    shipped = _composed(STYLE)
    short_style, numbers = _short(STYLE)
    short = _composed(short_style)

    shipped_shape = STYLE.pages.shape("long").frames["a4"]
    assert 1 <= len(shipped.printed_bodies) <= shipped_shape.reads_max
    assert len(short.printed_bodies) == numbers.reads_max
    assert len(short.printed_bodies) < len(shipped.printed_bodies)
    for item_id in short.printed_bodies:
        pages = {
            page.n
            for page in short.pages
            for primitive in page.primitives
            if primitive.item_id == item_id and (primitive.group_id or "").startswith("body:")
        }
        assert len(pages) == 1, (item_id, pages)

    # Every story the short paper demoted states the knob that demoted it.
    demoted = [one for one in short.findings if one.code == "news.read_demoted"]
    assert demoted, "a shorter paper demotes reads, and says so"
    assert demoted[0].params["page_target"] == numbers.page_target
    assert demoted[0].params["reads_max"] == numbers.reads_max
