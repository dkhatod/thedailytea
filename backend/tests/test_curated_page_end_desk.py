"""A reading page's optional band stays inside its article's desk."""

from types import SimpleNamespace
from typing import Any

from app.curated.flow.pages.page_end import more_pool
from tests.curated_editor_fixtures import edit, edition, facts


def test_band_eligibility_filters_before_the_offer_limit() -> None:
    items = [facts(name) for name in ("foreign", "own-a", "own-b")]
    plan = edit(edition(*items))
    ordered = plan.model_copy(update={"order": [item.item_id for item in items]})
    offered = more_pool(ordered, set(), 1, eligible_ids={"own-a", "own-b"})
    assert offered == ["own-a"]


def test_desk_membership_is_data_not_a_hard_coded_name() -> None:
    from app.curated.flow.pages.page_end import desk_offer_ids

    desks: Any = [
        SimpleNamespace(item_ids=["lead", "own"]),
        SimpleNamespace(item_ids=["foreign"]),
    ]
    assert desk_offer_ids(desks, "lead") == {"lead", "own"}
    assert desk_offer_ids(desks, "unknown") == set()
