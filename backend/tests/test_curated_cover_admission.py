"""A lead with no measured capacity is admitted; a measured lead keeps its cover limits."""

from __future__ import annotations

from app.curated.contracts.facts import ItemFacts, can_dominate
from app.curated.flow.furniture.covers import _can_dominate
from tests.curated_editor_fixtures import drawn_picture
from tests.test_curated_critic_fixture import facts_of


def _lead(*, unsized: bool = False, size: tuple[int, int] | None = None) -> ItemFacts:
    drawn = drawn_picture(
        kind="illustration",
        url="https://images.example.com/a.jpg",
        unsized=unsized,
        size=size,
    )
    return facts_of("lead-1", kind="article").model_copy(update={"picture": drawn})


def test_an_unsized_lead_is_admitted_where_a_measured_one_keeps_its_limits() -> None:
    unsized = _lead(unsized=True)
    narrow = _lead(size=(1600, 4000))
    good = _lead(size=(1600, 1067))
    assert unsized.picture is not None and not can_dominate(unsized.picture)
    assert _can_dominate(unsized)
    assert narrow.picture is not None and not can_dominate(narrow.picture)
    assert not _can_dominate(narrow)
    assert good.picture is not None and can_dominate(good.picture)
    assert _can_dominate(good)
