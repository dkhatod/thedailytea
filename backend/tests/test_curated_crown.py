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
from app.curated.flow import arrange, compose, cuts_for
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


def test_the_floor_refuses_a_crown_that_moves_the_cast() -> None:
    """The floor's own bound (c600dcd9), on the real day it now guards.

    The closing-row law healed the day's spent columns (the two cell holes the r10 bar failed),
    and the news desk reflowed a page earlier. Crowning p7 still clears p7: the crowned page
    pours the equal form's own lead at one column's measure beside its brief column, thirteen
    items, the lead 1.37 times the next block. But another cast lands on p11, and
    a trial that clears its own page by moving the cast is not progress, so the
    walk refuses it and the day keeps the equal form. Before the closing row this bound had no
    corpus case; the live day is now its measured witness.

    What the crown reaches is **not** `DOMINANCE` (1.8): the lead is 1.37 times the next block
    (114 138 px^2 against 83 232), so the floor clears because the equal band shrinks, not
    because the lead grew into a dominant. The honest ceiling, measured (19 November): the
    module is 306 px wide, the still draws at its native aspect (a 1.5 still is 204 px tall)
    and the display head, deck and byline add 169 px: 373 px, 114 138 px^2. 1.8x the next mass
    needs 149 818 px^2, which is 490 px of height at 306 wide - the still's aspect caps it.
    """
    from app.curated.critic.rhythm import cast_pages
    from app.curated.flow.book import _compose_at, _cost

    day = "live-2026-11-16-refetched-desks"
    plan, pool = _plans()[day]
    facts = {item.item_id: item for item in pool}
    style = load_style()
    cuts = cuts_for(style)
    steps = list(style.fit.scale_steps) or [0.0]

    def composed_at(
        style, plan, facts, cuts, frame, step, arrangements, templates, crowns=None
    ):
        return _compose_at(style, plan, facts, cuts, frame, step, arrangements, templates, crowns)

    best, _ = arrange._search_arrangements(
        style, plan, facts, cuts, FRAME, steps, composed_at, _cost, score
    )
    arrangements, incumbent, rank = best
    templates, incumbent, rank = arrange._search_templates(
        style, plan, facts, cuts, FRAME, steps, composed_at, _cost, score,
        arrangements=arrangements, incumbent=(incumbent, rank),
    )
    named = cast_pages(incumbent, FRAME)
    assert named == (7,), "the equal form names the news opener a cast"
    pins = arrange._crown_pins(incumbent, named)
    assert pins == {7: "141e0c72-2171-41ce-af3a-3f6bd9df3c67"}, "the page's own lead"
    trial, _trial_rank = arrange._rank(
        style, plan, facts, cuts, FRAME, steps, composed_at, _cost, score,
        arrangements, {**templates, "news": arrange.CROWNED_CAST}, pins,
    )
    # The closing-row reflow packs 14 items in the equal form and 13 in the trial.
    crowned_page = next(one for one in trial.pages if one.n == 7)
    equal_page = next(one for one in incumbent.pages if one.n == 7)
    assert (_items(crowned_page), _items(equal_page)) == (13, 14)

    def printed_ids(paper):
        return {
            one.item_id or one.picture_item_id
            for page in paper.pages
            for one in page.primitives
            if one.item_id or one.picture_item_id
        }

    assert printed_ids(trial) == printed_ids(incumbent), "the trial keeps the edition's items"
    lead, next_mass = _areas(trial, 7)[:2]
    assert 1.3 < lead / next_mass < 1.8, f"the lead {lead} stands {lead / next_mass:.2f}x"
    # The cast lands on another page: the move the floor refuses.
    assert cast_pages(trial, FRAME) == (11,), "the crown moved the cast, it did not clear it"
    # And the paper the reader gets is the equal form: no crown stated, the cast still named.
    paper = _compose(day)
    assert not [one for one in paper.findings if one.code == "layout.desk_crowned"], (
        "the crowned pass shipped nothing: the trial moved the cast, and the floor refused it"
    )
    assert cast_pages(paper, FRAME) == (7,), "the day's cast stands, stated"


def test_a_small_desk_keeps_the_equal_form_byte_identical() -> None:
    """A 2-3 cell desk is a row, not a cast: the crowned pass changes nothing on that day."""
    day = "nopictures-2026-11-13-desks"
    crowned = _compose(day)
    equal = _compose(day, crown=False)
    assert _crown(crowned) is None, "the judge names no cast, so the pour crowns nothing"
    assert crowned.model_dump() == equal.model_dump(), "the paper is byte-identical"


def test_the_rank_prefers_the_crowned_page() -> None:
    """The crowned paper charges the judge a smaller cast penalty than the equal form.

    Re-pinned on the phone's live day at the r10 closing row: the a4 day's crowned trial now
    moves the cast to another page and the floor refuses it
    (`test_the_floor_refuses_a_crown_that_moves_the_cast`). On the phone the crown still
    clears the floor: the equal form names two casts, the crowned paper names none, and the
    crown never buys the penalty with a passing spread (3 against 3).
    """
    day = "live-2026-11-16-desks"
    plan, pool = _plans()[day]
    facts = {item.item_id: item for item in pool}
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "phone")
    crowned = compose(
        style=style, plan=plan.model_copy(deep=True), facts=facts,
        cuts=cuts_for(style), frame_id="phone", judge=score,
    )
    original = arrange._search_crowned
    arrange._search_crowned = lambda *args, incumbent, **kwargs: incumbent  # type: ignore[assignment]
    try:
        equal = compose(
            style=style, plan=plan.model_copy(deep=True), facts=facts,
            cuts=cuts_for(style), frame_id="phone", judge=score,
        )
    finally:
        arrange._search_crowned = original
    rc, re = rhythm(crowned, frame=frame), rhythm(equal, frame=frame)
    crowned_pages = [
        one.params["page"] for one in crowned.findings if one.code == "layout.desk_crowned"
    ]
    assert crowned_pages == [13], "the phone's live day crowns the page the judge names"
    assert rc.cast_penalty < re.cast_penalty, "the crowned paper names no cast of equals"
    assert score(crowned, frame)[3] > score(equal, frame)[3], "the rank's cast key rises"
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

    monkeypatch.setattr(arrange, "templates_for", lambda plan: {"news": ("still_hero",)})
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
