"""The seam between the typesetter and the page: a word no line can hold.

`break_lines` cuts a piece wider than the measure at the measure (page kit §3) and states
the limit as a structured reason. The pour records it on the page that prints the cut line,
so the reader can ask why a word is broken, and a real day is never refused for one long
word. Neither module owns the other, so the seam is tested here: the typesitter's own tests
live in `test_curated_typeset.py`, the pour's in `test_curated_pour.py`.
"""

from __future__ import annotations

from app.curated.contracts.editorial import EditorialPlan
from app.curated.flow import compose
from app.curated.flow.book import cuts_for
from app.curated.styles import load_style
from app.curated.typeset import WORD_CUT
from tests.curated_fixture import EDITIONS, load_editions, load_facts

STYLE = load_style()

#: A real word with no break point and no chance of fitting a 342 px phone measure at 52 px.
UNBREAKABLE = "Pneumonoultramicroscopicsilicovolcanoconiosis"


def edition_named(key: str) -> EditorialPlan:
    """The fixture's edition for one baseline name."""
    return next(edition for edition in load_editions() if edition.edition_id == EDITIONS[key])


def test_a_title_with_no_break_point_composes_and_the_page_records_the_cut() -> None:
    """The phone frame cannot hold the word; the day still composes, and the page says why."""
    edition = edition_named("reading")
    facts = dict(load_facts())
    lead = edition.features[0].item_id
    facts[lead] = facts[lead].model_copy(update={"title": UNBREAKABLE})
    plan = compose(style=STYLE, plan=edition, facts=facts, cuts=cuts_for(STYLE), frame_id="phone")
    recorded = [page.finding for page in plan.pages if page.finding is not None]
    # The engine first steps the headline down to the measure (`fit.head_stepped`); only a word
    # that still cannot fit is cut (`WORD_CUT`). Either way the page states the numbers.
    cut = [finding for finding in recorded if finding.code in (WORD_CUT, "fit.head_stepped")]
    assert cut, "a word wider than the measure must be recorded on the page that prints it"
    measure = cut[0].params["measure_px"]
    word = cut[0].params["word_px"]
    assert isinstance(measure, int | float) and isinstance(word, int | float)
    assert measure > 0
    assert word > measure


def test_a_real_day_is_not_refused_and_records_no_cut() -> None:
    """`Saturday—but` was 348 px in the 342 px phone measure: the dash breaks it, no cut."""
    plan = compose(
        style=STYLE,
        plan=edition_named("weekend"),
        facts=load_facts(),
        cuts=cuts_for(STYLE),
        frame_id="phone",
    )
    assert plan.pages, "the day composed no page"
    assert not [
        page for page in plan.pages if page.finding is not None and page.finding.code == WORD_CUT
    ]


def test_a_cut_is_recorded_as_numbers_not_the_words() -> None:
    """A reason carries `{kind, code, params}` and the params are numbers: never the text.
    The plan is read by people and stored; a title is content, and a finding is a fact about it.
    """
    edition = edition_named("reading")
    facts = dict(load_facts())
    lead = edition.features[0].item_id
    facts[lead] = facts[lead].model_copy(update={"title": UNBREAKABLE})
    plan = compose(style=STYLE, plan=edition, facts=facts, cuts=cuts_for(STYLE), frame_id="phone")
    reason = next(
        page.finding
        for page in plan.pages
        if page.finding is not None and page.finding.code in (WORD_CUT, "fit.head_stepped")
    )
    assert all(isinstance(value, int | float) for value in reason.params.values()), reason.params
    assert {"word_px", "measure_px"} <= set(reason.params)
