"""A full feature the editor could not cut still prints as a read, or states why not.

`flow/reading_front` explains itself: a desk opens with reads, "and the rest of the day's articles
print as briefs — each stating `news.read_demoted` with the parameter that left it out". A feature
in
`full` mode whose body the judge found no legal break for still costs the words the editor priced it
at (ADR-0088 amendment 13 §5), so the pour prints its whole body; before 13 December the front
demanded a cut first and such a feature reached neither list — not a read, and no reason either. The
page kept only a headline and the settlement came back at zero item-owned words.

Two cases, one datum apart (the desk's room): with room both print, and with room for one the other
is named rather than dropped. Both assertions are about the paper's own accounting, not about the
function returning something.
"""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import DeskPlan, Feature
from app.curated.flow.reading_front import reading_front
from app.curated.flow.section_types import Built
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edition, facts, make_plan

STYLE = load_style()
#: The two features: one the editor cut, one it could not (no legal break in its body).
CUT, UNCUT = "rf-cut", "rf-uncut"


def _front(usual: float) -> tuple[Built, DeskPlan, list[Feature]]:
    """A News desk holding one cut and one uncut full feature, with `usual` minutes of room."""
    cut = facts(CUT, minutes=12, words=714, source="rf-src")
    uncut = facts(UNCUT, minutes=8, words=400, source="rf-src")
    plan = make_plan(edition(cut, uncut, source_desks={"rf-src": "news"}))
    desk = next(one for one in plan.desks if one.desk_id == "news")
    desk = desk.model_copy(
        update={"reasons": [Reason(kind="room", code="usual", params={"usual": usual})]}
    )
    # The editor found no legal break in the second feature's body: the state the fix is about.
    features = [
        one.model_copy(update={"cut": None}) if one.item_id == UNCUT else one
        for one in plan.features
        if one.item_id in {CUT, UNCUT}
    ]
    state = Built(
        style=STYLE,
        plan=plan,
        facts={cut.item_id: cut, uncut.item_id: uncut},
        cuts={},
        frame_width=STYLE.frames[0].content_px,
        column_width=STYLE.frames[0].content_px,
        gutter_px=0,
        scale=1.0,
    )
    return state, desk, features


def test_a_full_feature_with_no_editor_cut_still_prints_as_a_read() -> None:
    """The room fits both, so both print: an uncut body is a read the paper can length."""
    state, desk, features = _front(30.0)
    reads = reading_front(state, desk, features)
    assert [one.item_id for one in reads] == [CUT, UNCUT], (
        "a full feature with no cut was left out of the reads with nothing said about it"
    )
    assert state.read_demoted == [], "and the room left nothing to demote"


def test_a_full_feature_the_room_leaves_out_states_why() -> None:
    """The room fits one read: the paper demotes the other and says so, rather than dropping it."""
    state, desk, features = _front(0.5)
    reads = {one.item_id for one in reading_front(state, desk, features)}
    named = {one.params["item"] for one in state.read_demoted}
    assert reads, "one read is affordable even in a short room"
    assert named == {CUT, UNCUT} - reads, (
        f"reads {sorted(reads)} and reasons {sorted(named)} do not account for "
        f"{sorted({CUT, UNCUT})}: a feature the paper does not print states why"
    )
    assert {one.code for one in state.read_demoted} == {"news.read_demoted"}
