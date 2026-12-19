"""A3: the one-kind spread, and the crowned pass that must answer it (19 November).

`critic.rhythm` fails a page of repeated pieces (`rhythm.run`, `rhythm.single_kind`) but used
to state only one floor: the field of equal sizes (`rhythm.equal_cast`). A flat page whose
rows differ enough in height to miss the equal band named no floor at all, so
`flow.settle.arrange._search_crowned` never tried a different shape for it and the reader met the
same stack on the next day. The two cases here name the class and its control: a page of
unequal same-kind rows must be stated apart from an equal cast, and a mixed spread or an
equal cast must not be named one-kind. The last pair holds the decision owner: the judge
names the page, and the arrangement search answers the name, not a page number of its own.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.critic import rhythm as critic_rhythm
from app.curated.critic.rhythm import score, spreads_of
from app.curated.flow import settle
from tests.test_curated_critic_fixture import page, plan_of, text
from tests.test_curated_rhythm import FRAME, STYLE, _grid_page, _mixed_spread, _row

#: The flat class's name, as the judge must state it.
ONE_KIND = "rhythm.one_kind"

#: Owner's Q4 ruling (19 November): keep the unmet floor red but not breaking the suite.
#: A future fix makes these XPASS strictly, so the marker must then be removed by hand.
A3_LIMIT = (
    "A3 bound did not hold: no admissible crown raised a gated rhythm share without a new "
    "cast, a lost passing spread or extra pages; code reverted per owner Q3. "
    "See harness-local/inbox/oaknova.md, task-7 handoff 10:23 EST."
)


def _flat_page(n: int = 1) -> Any:
    """Six same-kind rows at *different* heights: a flat field, not a cast of equals."""
    primitives: list[Any] = []
    for index, height in enumerate((16, 18, 20, 22, 24, 26)):
        primitives += _row(f"row-{n}-{index}", 74, 110 + index * 34, h=height)
    return page(n, primitives, role="body", section="briefing")


def _flat_plan() -> PagePlan:
    return plan_of([_flat_page(), page(2, [], role="body")])


@pytest.mark.xfail(strict=True, reason=A3_LIMIT)
def test_a_page_of_unequal_same_kind_rows_is_stated_one_kind() -> None:
    """The named class: six different-sized rows, no crown, no equal band, still a FAIL row."""
    code = getattr(critic_rhythm, "ONE_KIND_CODE", None)
    measure = getattr(critic_rhythm, "one_kind_pages", None)
    assert code == ONE_KIND, "the judge must state one-kind pages apart from equal casts"
    assert callable(measure), "the judge must publish the pages it states"

    spread = spreads_of(_flat_plan(), frame=FRAME)[0]
    assert ONE_KIND in [one.code for one in spread.stated], "the flat page must be named"
    assert "rhythm.single_kind" in spread.codes, "naming a floor does not lower the fail row"
    assert not spread.cast, "an unequal row field is not a cast of equals"
    assert measure(_flat_plan(), FRAME) == (1,), "the reading names the page it saw"
    judge_reading = score.one_kind_pages  # type: ignore[attr-defined]
    assert judge_reading(_flat_plan(), FRAME) == (1,), (
        "the judge handed to arrange carries its own reading"
    )


def test_a_mixed_spread_and_an_equal_cast_are_not_one_kind() -> None:
    """Valid control: the mixed spread passes, and the field of equals keeps its own name."""
    measure = getattr(critic_rhythm, "one_kind_pages", lambda plan, frame=None: ())
    mixed = _mixed_spread()
    assert spreads_of(mixed)[0].passes, "the control is a mixed spread"
    assert measure(mixed, FRAME) == (), "a mixed spread is not one-kind"

    cast = plan_of([_grid_page(1, 6), page(2, [], role="body")])
    cast_reading = score.cast_pages  # type: ignore[attr-defined]
    assert cast_reading(cast, FRAME) == (1,), "the equal cast is still named as a cast"
    assert measure(cast, FRAME) == (), "the two floors stay separate"


def _paper(*, crowned: bool) -> PagePlan:
    """A two-page probe paper; only the crowned one states the crown it prints."""
    pages = [
        page(
            1,
            [text(74, 107, words="A lead", item_id="a1", group_id="rundown:desk:news:a1")],
            role="body",
        ),
        page(2, [], role="body"),
    ]
    findings = (
        [
            Reason(
                kind="layout",
                code="layout.desk_crowned",
                params={"page": 1, "desk": "news", "item": "a1"},
            )
        ]
        if crowned
        else []
    )
    return plan_of(pages).model_copy(update={"findings": findings})


@pytest.mark.xfail(strict=True, reason=A3_LIMIT)
def test_the_crowned_pass_answers_a_one_kind_page_it_can_clear(monkeypatch: Any) -> None:
    """The decision owner: the judge names p1, the search keeps a trial that clears it.

    The trial clears the named floor at a higher cost and lower clarity, exactly as the
    equal-cast floor's own pin does (`test_curated_crown`): the floor is not a preference the
    rank may trade away. A judge that names no floor leaves the paper byte-identical.
    """
    equal, crowned = _paper(crowned=False), _paper(crowned=True)

    def judge(paper: PagePlan, _frame: Frame) -> tuple[float, ...]:
        return (
            (0.4286, 0.4286, 0.7143, -0.2143)
            if paper is equal
            else (0.4286, 0.4286, 0.5714, -0.2143)
        )

    judge.cast_pages = lambda paper, frame=None: ()  # type: ignore[attr-defined]
    judge.one_kind_pages = lambda paper, frame=None: (1,) if paper is equal else ()  # type: ignore[attr-defined]

    def compose_at(*args: Any) -> PagePlan:
        return crowned if args[-1] else equal

    def cost(paper: PagePlan, _step: float, _style: Style, _frame: Frame) -> float:
        return 178.0 if paper is crowned else 100.0

    monkeypatch.setattr(settle.arrange, "templates_for", lambda plan: {"news": ("still_hero",)})
    _, composed, _rank = settle.arrange._search_crowned(
        STYLE,
        _editorial(),
        {},
        {},
        FRAME,
        [1.0],
        compose_at,
        cost,
        judge,  # type: ignore[arg-type]
        arrangements={},
        incumbent=({}, equal, (0.4286, -100.0, 0.4286, 0.7143, -0.2143)),
    )
    assert composed is crowned, "the judged one-kind page is not left on the paper"


def test_no_named_floor_leaves_the_paper_identical(monkeypatch: Any) -> None:
    """Control: a judge that names neither floor cannot make the pour crown on a hunch."""
    equal, crowned = _paper(crowned=False), _paper(crowned=True)

    def judge(paper: PagePlan, _frame: Frame) -> tuple[float, ...]:
        return (0.5, 0.5, 0.5, 0.0)

    judge.cast_pages = lambda paper, frame=None: ()  # type: ignore[attr-defined]
    judge.one_kind_pages = lambda paper, frame=None: ()  # type: ignore[attr-defined]

    def compose_at(*args: Any) -> PagePlan:
        return crowned if args[-1] else equal

    def cost(paper: PagePlan, _step: float, _style: Style, _frame: Frame) -> float:
        return 100.0

    monkeypatch.setattr(settle.arrange, "templates_for", lambda plan: {"news": ("still_hero",)})
    _, composed, rank = settle.arrange._search_crowned(
        STYLE,
        _editorial(),
        {},
        {},
        FRAME,
        [1.0],
        compose_at,
        cost,
        judge,  # type: ignore[arg-type]
        arrangements={},
        incumbent=({}, equal, (0.5, -100.0, 0.5, 0.5, 0.0)),
    )
    assert composed is equal and rank[0] == 0.5, "nothing named, nothing crowned"


def _editorial() -> Any:
    """The editorial plan the private search probe needs; its desks are not composed here."""
    from tests.test_curated_critic_fixture import editorial_of

    return editorial_of()
