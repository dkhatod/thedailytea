"""Desk references must agree with the existing editorial partition."""

import pytest
from pydantic import ValidationError

from app.curated.contracts.editorial import EditorialPlan
from tests.test_curated_contracts import editorial_plan, rundown_plan


def desk(**changes: object) -> dict[str, object]:
    data: dict[str, object] = {
        "desk_id": "reading",
        "name": "Reading",
        "format": "feature",
        "item_ids": ["a1"],
        "lead": "a1",
        "features": ["a1"],
        "briefs": [],
        "rows": [],
        "usual_minutes": 5,
        "given_minutes": 5,
        "reasons": [{"kind": "room", "code": "usual"}],
        "empty": None,
    }
    data.update(changes)
    return data


def test_legacy_and_explicit_desk() -> None:
    plan = editorial_plan()
    assert plan.desks == []
    parsed = EditorialPlan.model_validate({**plan.model_dump(), "desks": [desk()]})
    assert parsed.desks[0].lead == plan.lead


@pytest.mark.parametrize(
    "changes",
    [
        {"item_ids": []},
        {"features": []},
        {"features": ["a1", "a1"]},
        {"lead": None},
        {"rows": ["a1"]},
        {"item_ids": ["a1", "missing"]},
    ],
)
def test_disagreement_with_global_partition_is_rejected(changes: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        EditorialPlan.model_validate({**editorial_plan().model_dump(), "desks": [desk(**changes)]})


def test_rows_briefs_and_more_are_accounted_for() -> None:
    data = rundown_plan().model_dump()
    data["rundown"] = [{"group_id": "read", "item_ids": ["a1"]}]
    data["rundown_more"] = [
        {
            "source_id": "s",
            "source_name": "Source",
            "count": 1,
            "item_ids": ["a2"],
            "desk_id": "reading",
        }
    ]
    data["counts"] = {"features": 0, "rundown": 1}
    data["desks"] = [desk(lead=None, features=[], briefs=["a1"])]
    EditorialPlan.model_validate(data)
    data["desks"] = [desk(lead=None, features=[], briefs=["a1"], item_ids=["a1", "a2"])]
    with pytest.raises(ValidationError):
        EditorialPlan.model_validate(data)


def test_pairings_cannot_cross_desks() -> None:
    data = editorial_plan().model_dump()
    data["pairings"] = [{"feature_id": "a1", "heading_kind": "creator", "item_ids": ["a2"]}]
    data["desks"] = [desk(), desk(desk_id="other", item_ids=["a2"], lead=None, features=[])]
    with pytest.raises(ValidationError, match="pairing"):
        EditorialPlan.model_validate(data)


def test_more_rejects_unknown_desk() -> None:
    data = rundown_plan().model_dump()
    data["rundown"] = [{"group_id": "read", "item_ids": ["a1"]}]
    data["rundown_more"] = [
        {
            "source_id": "s",
            "source_name": "Source",
            "count": 1,
            "item_ids": ["a2"],
            "desk_id": "missing",
        }
    ]
    data["counts"] = {"features": 0, "rundown": 1}
    data["desks"] = [desk(lead=None, features=[], rows=["a1"])]
    with pytest.raises(ValidationError, match="unknown desk"):
        EditorialPlan.model_validate(data)


def test_more_counts_are_per_source_and_desk() -> None:
    data = rundown_plan().model_dump()
    data["rundown"] = [{"group_id": "read", "item_ids": ["a1"]}]
    data["rundown_more"] = [
        {
            "source_id": "s",
            "source_name": "Source",
            "count": 1,
            "item_ids": ["a2"],
            "desk_id": "reading",
        },
        {
            "source_id": "s",
            "source_name": "Source",
            "count": 1,
            "item_ids": ["a3"],
            "desk_id": "other",
        },
    ]
    data["counts"] = {"features": 0, "rundown": 1}
    data["desks"] = [
        desk(lead=None, features=[], rows=["a1"]),
        desk(
            desk_id="other",
            item_ids=[],
            lead=None,
            features=[],
            empty="no_room",
            reasons=[{"kind": "desk", "code": "no_room"}],
        ),
    ]
    EditorialPlan.model_validate(data)
    data["rundown_more"][1]["desk_id"] = "reading"
    with pytest.raises(ValidationError, match="remainder"):
        EditorialPlan.model_validate(data)


def test_empty_desk_requires_an_empty_reason() -> None:
    empty = desk(desk_id="other", item_ids=[], lead=None, features=[], empty="no_room")
    with pytest.raises(ValidationError, match="empty"):
        EditorialPlan.model_validate({**editorial_plan().model_dump(), "desks": [desk(), empty]})


def test_duplicate_desk_ownership_is_rejected() -> None:
    with pytest.raises(ValidationError):
        EditorialPlan.model_validate(
            {**editorial_plan().model_dump(), "desks": [desk(), desk(desk_id="other")]}
        )
