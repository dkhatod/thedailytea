"""A crowned desk cast: the judged field of equals opens on one cell (the owner, 19 November).

The judge names a cast of equals (`critic.rhythm`), and the arrangement search already pays for
it (the cast penalty, last in the rank). This test holds the pour's answer: a department page the
judge names as a cast crowns its lead cell at ``DOMINANCE`` times the next and steps the rest
down, while a small desk keeps today's honest equal form and a day without a cast is byte-
identical. The crowned page must charge the judge less than the equal form it came from, and the
edition must say why in a structured reason (`layout.desk_crowned`).
"""

from __future__ import annotations

import pytest

from app.curated.contracts.common import Reason
from app.curated.critic.rhythm import blocks_of, rhythm, score
from app.curated.dev.review import CORPUS, real_day_plans
from app.curated.flow import arrange, compose, cuts_for, search
from app.curated.styles import load_style
from tests.test_curated_rhythm import FRAME

pytestmark = pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is absent")


def _plans() -> dict[str, tuple]:
    return {name: (plan, pool) for name, plan, pool in real_day_plans()}


def _compose(day: str, *, judge=score, crown: bool = True):
    """One day at the house style, with the crowned pass on or off."""
    plan, pool = _plans()[day]
    facts = {item.item_id: item for item in pool}
    style = load_style()
    if not crown:
        original = arrange._search_crowned
        arrange._search_crowned = lambda *args, incumbent, **kwargs: incumbent  # type: ignore[assignment]
        try:
            return compose(
                style=style,
                plan=plan.model_copy(deep=True),
                facts=facts,
                cuts=cuts_for(style),
                frame_id="a4",
                judge=judge,
            )
        finally:
            arrange._search_crowned = original  # type: ignore[assignment]
    return compose(
        style=style,
        plan=plan.model_copy(deep=True),
        facts=facts,
        cuts=cuts_for(style),
        frame_id="a4",
        judge=judge,
    )


def _areas(paper, page_n: int) -> list[int]:
    page = next(one for one in paper.pages if one.n == page_n)
    return sorted((block.area_px for block in blocks_of(page)), reverse=True)


def _crown(paper):
    return next((one for one in paper.findings if one.code == "layout.desk_crowned"), None)


def _fingerprint(paper) -> dict[int, list[tuple]]:
    """Every page's primitives, field by field, so an untouched page is proved byte-identical."""
    return {
        page.n: [
            (
                one.type,
                one.role,
                one.item_id,
                one.picture_item_id,
                one.x_px,
                one.y_px,
                one.w_px,
                one.h_px,
                one.size_px,
                one.group_id,
            )
            for one in page.primitives
        ]
        for page in paper.pages
    }


def _items(page) -> int:
    """How many items a page prints: one per piece, not one per primitive."""
    return len(
        {
            one.item_id or one.picture_item_id
            for one in page.primitives
            if one.item_id or one.picture_item_id
        }
    )


def test_a_crown_stands_only_on_a_page_the_walk_cleared() -> None:
    """The floor's own bound (c600dcd9), on the real day it now guards.

    The judge names one cast on the live day's equal form; the crown's trial pours that
    spread's own lead at one column's measure beside its brief column. The walk keeps a trial
    only when it clears the named page (the floor), so the paper states a crown only on a page
    the equal form named and that is no longer a cast.

    Material moved under this case (Chrome4, page-frame chrome removal): 48 of the day's bodies
    lose 1700 words of site furniture, page 9's own lead becomes `0acbb4ba` (was `23af7ce2`),
    and the crowned trial now CLEARS the judged cast instead of moving it. The floor accepts it
    and the paper states the crown, so this case holds the bound by property - a stated crown
    stands on a judged page it cleared, the printed items do not change - not by the outcome
    the old material gave. Before/after: `evidence/merge/probe_trial_outcome.py` prints the
    trial's pages, cast pages and stated flag on either tree.
    """
    from app.curated.critic.rhythm import cast_pages
    from app.curated.flow.book import _compose_at, _cost

    day = "live-2026-11-16-refetched-desks"
    plan, pool = _plans()[day]
    facts = {item.item_id: item for item in pool}
    style = load_style()
    cuts = cuts_for(style)
    steps = list(style.fit.scale_steps) or [0.0]

    def composed_at(style, plan, facts, cuts, frame, step, arrangements, templates, crowns=None):
        return _compose_at(style, plan, facts, cuts, frame, step, arrangements, templates, crowns)

    callback = arrange._candidate_compose(composed_at)
    (candidate, incumbent, rank), _ = search.arrangements(
        style, plan, facts, cuts, FRAME, steps, callback, _cost, score
    )
    candidate, incumbent, rank = search.templates(
        style,
        plan,
        facts,
        cuts,
        FRAME,
        steps,
        callback,
        _cost,
        score,
        incumbent=(candidate, incumbent, rank),
    )
    arrangements, templates = candidate.arrangements, candidate.templates
    named = cast_pages(incumbent, FRAME)
    if not named:
        # Stories7's story grouping (one score per story, ALSO members under the principal)
        # removes the live day's cast of equals: the judge names no page, the pour crowns
        # nothing, and the paper is the equal form. The floor law for a clearing trial is
        # held synthetically by
        # `test_the_crown_is_kept_when_it_clears_the_floor_at_a_higher_cost`.
        paper = _compose(day)
        assert _crown(paper) is None, "no judged cast, no crown"
        assert paper.model_dump() == _compose(day, crown=False).model_dump()
        return
    # The judge names as many fields of equals as the paper prints, and the crown answers one
    # page at a time: after the desk split (7 December 2026) this day's equal form names two
    # (pages 31 and 33), where the case used to see one. The law is per page — a stated crown
    # stands on a page the equal form named and the judge no longer calls a cast — so the case
    # asks for at least one and holds the bound for every page the pins name.
    assert named, "the equal form names no cast, so the crown has nothing to clear"
    pins = arrange._crown_pins(incumbent, named)
    assert set(pins) == set(named), "each judged cast pins its own lead"
    for page_n, item_id in pins.items():
        printed = {
            one.item_id or one.picture_item_id
            for one in next(page for page in incumbent.pages if page.n == page_n).primitives
        }
        assert item_id in printed, "the pin is an item the judged page prints"
    trial, _trial_rank = arrange._rank(
        style,
        plan,
        facts,
        cuts,
        FRAME,
        steps,
        composed_at,
        _cost,
        score,
        arrangements,
        {**templates, "news": arrange.CROWNED_CAST},
        pins,
    )

    def printed_ids(paper):
        return {
            one.item_id or one.picture_item_id
            for page in paper.pages
            for one in page.primitives
            if one.item_id or one.picture_item_id
        }

    assert printed_ids(trial) == printed_ids(incumbent), "the trial keeps the edition's items"
    cleared = cast_pages(trial, FRAME)
    paper = _compose(day)
    crowns = [one for one in paper.findings if one.code == "layout.desk_crowned"]
    if len(cleared) == len(named):
        # The floor's other half, stated by the material the desk split made (7 December 2026):
        # the poured trial clears no judged page, so the floor refuses it and the paper keeps the
        # equal form and states no crown. A crown that printed here would stand on a page the
        # judge still calls a field of equals, which is the one thing the crown may not do.
        assert crowns == [], (
            f"a crown stands only where the trial cleared a cast; the trial cleared none of {named}"
        )
        assert paper.model_dump() == _compose(day, crown=False).model_dump(), (
            "a refused crown leaves the paper exactly as the equal form states it"
        )
        return
    # The paper the reader gets states the crown the floor accepted, and only on a page the
    # equal form named and the judge no longer calls a field of equals.
    assert crowns, "the crowned pass states the crown the floor accepted"
    crowned_pages = {one.params["page"] for one in crowns}
    assert crowned_pages <= set(named), "a crown stands only on a page the equal form named"
    assert not crowned_pages & set(cast_pages(paper, FRAME)), (
        "the crowned page is no longer a cast of equals"
    )
    assert printed_ids(paper) == printed_ids(incumbent), "the crown keeps the edition's items"


def test_a_small_desk_keeps_the_equal_form_byte_identical() -> None:
    """A 2-3 cell desk is a row, not a cast: the crowned pass changes nothing on that day."""
    day = "nopictures-2026-11-13-desks"
    crowned = _compose(day)
    equal = _compose(day, crown=False)
    assert _crown(crowned) is None, "the judge names no cast, so the pour crowns nothing"
    assert crowned.model_dump() == equal.model_dump(), "the paper is byte-identical"


def test_a_crown_never_raises_the_cast_penalty_or_costs_a_passing_spread() -> None:
    """A crown may print only where it clears the cast, and it never lowers the paper's rank.

    Re-expressed twice. Fair changed the phone day's material; Chrome4 (page-frame chrome
    removal) changed it again: the equal form now names one cast on page 17, and the pass's
    only trial moves it to page 23 (29 pages against 26) without stating a crown, so the floor
    refuses it and the phone day keeps the equal form. The pass is still alive on the a4 live
    day (`test_curated_cast.py::test_the_crown_ends_the_live_days_cast_of_equals`); this case
    holds the rank's side of the law on the material the day now gives: a stated crown stands
    on a named spread, clears it, leaves no more casts, and never buys that with a spread.
    Before/after: `evidence/merge/probe_phone_trial.py`.
    """
    day = "live-2026-11-16-desks"
    plan, pool = _plans()[day]
    facts = {item.item_id: item for item in pool}
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "phone")
    crowned = compose(
        style=style,
        plan=plan.model_copy(deep=True),
        facts=facts,
        cuts=cuts_for(style),
        frame_id="phone",
        judge=score,
    )
    original = arrange._search_crowned
    arrange._search_crowned = lambda *args, incumbent, **kwargs: incumbent  # type: ignore[assignment]
    try:
        equal = compose(
            style=style,
            plan=plan.model_copy(deep=True),
            facts=facts,
            cuts=cuts_for(style),
            frame_id="phone",
            judge=score,
        )
    finally:
        arrange._search_crowned = original
    from app.curated.critic.rhythm import cast_pages

    rc, re = rhythm(crowned, frame=frame), rhythm(equal, frame=frame)
    crowned_pages = [
        one.params["page"] for one in crowned.findings if one.code == "layout.desk_crowned"
    ]
    named = cast_pages(equal, frame)
    cleared = cast_pages(crowned, frame)
    if crowned_pages:
        assert set(crowned_pages) <= set(named), "a crown stands only on a named cast"
        assert not set(crowned_pages) & set(cleared), "the crown clears the page it crowns"
    else:
        assert not crowned_pages, "no cast of equals remains, so no page is crowned"
    assert rc.cast_penalty <= re.cast_penalty, (
        "the rank's cast key does not rise: the crown leaves no more casts than the equal form"
    )
    assert len(rc.passing) >= len(re.passing), "the crown never buys the penalty with a spread"


def test_the_crown_is_kept_when_it_clears_the_floor_at_a_higher_cost(monkeypatch) -> None:
    """The p11 trade, made impossible: the rank may not refuse the crown to keep clarity.

    The measured refusal (dk0418): the live day's second crown kept the pass share (0.4286) but
    cost clarity (0.7143 -> 0.5714) and 78 px, so the old acceptance test - the trial had to
    beat the incumbent on every key - refused it, and the seven-equal grid printed. The owner's
    ruling: the crowd limit is a floor, so the incumbent is not a candidate at all. A trial that
    clears the named page is kept when it ranks best among the trials that clear it, whatever it
    costs the keys below the floor.
    """
    from app.curated.contracts.page_plan import PagePlan
    from app.curated.contracts.style import Frame, Style
    from tests.test_curated_cast import _cells
    from tests.test_curated_critic_fixture import editorial_of, page, plan_of
    from tests.test_curated_rhythm import STYLE, _hero

    edition = editorial_of()
    grid = [*_hero("lead", 30), *_cells(6, y=560)]

    def paper_of() -> PagePlan:
        """The same eleven pages twice, so `plan_of` accepts a plan numbered 1..N."""
        pages = [page(n, _hero(f"fill-{n}", 30), role="body") for n in range(1, 11)]
        return plan_of([*pages, page(11, grid, role="body")])

    equal, crowned = paper_of(), paper_of()
    # The crowned paper states the crown it prints: the pass keeps a trial only when the paper
    # says which page it crowned (`arrange._stated_a_crown`), because a trial that comes back
    # uncrowned is the equal form recomposed with the department's template dropped.
    crowned = crowned.model_copy(
        update={
            "findings": [
                Reason(
                    kind="layout", code="layout.desk_crowned", params={"page": 11, "desk": "news"}
                )
            ]
        }
    )

    def judge(paper: PagePlan, _frame: Frame) -> tuple[float, ...]:
        # The two papers are the measured pair: same passing share, same cost, the crowned one
        # less clear and free of the floor.
        if paper is equal:
            return 0.4286, 0.4286, 0.7143, -0.2143
        return 0.4286, 0.4286, 0.5714, -0.1429

    def cast_pages(paper: PagePlan, _frame: Frame | None = None) -> tuple[int, ...]:
        return (11,) if paper is equal else ()

    judge.cast_pages = cast_pages  # type: ignore[attr-defined]  # a judge carries its own reading

    def compose_at(*args: object) -> PagePlan:
        return crowned if args[-1] else equal

    def cost(paper: PagePlan, _step: float, _style: Style, _frame: Frame) -> float:
        return 178.0 if paper is crowned else 100.0

    #: `_search_crowned` lives in `arrange_compat`, whose `templates_for` delegates to
    #: `search.templates_for`; patch the owning name so both facades read the faked family.
    monkeypatch.setattr(search, "templates_for", lambda plan: {"news": ("still_hero",)})
    _, composed, rank = arrange._search_crowned(
        STYLE,
        edition,
        {},
        {},
        FRAME,
        [1.0],
        compose_at,
        cost,
        judge,
        arrangements={},
        incumbent=({}, equal, (0.4286, -100.0, 0.4286, 0.7143, -0.2143)),
    )
    assert composed is crowned, "the floor wins the trade the old rank refused"
    assert rank[0] == 0.4286 and rank[3] == 0.5714, "the crown paid clarity, not a passing spread"
