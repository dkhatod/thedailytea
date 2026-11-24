"""ADR-0097 shape facts: the contract refuses a shape it cannot support.

Red first (Facts-keep, r11): `contracts/shapes.py` and the `ItemFacts` shape
fields do not exist yet. Each test names one law from the accepted ADR.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from app.curated.contracts.facts import Creator, ItemFacts
from app.curated.contracts.shapes import (
    Ingredient,
    Makes,
    Metric,
    Quantity,
    Score,
    Step,
)


def facts(**overrides: Any) -> ItemFacts:
    base: dict[str, Any] = {
        "schema_version": "4",
        "item_id": "i1",
        "version_id": "v1",
        "source_id": "s1",
        "kind": "article",
        "title": "A title",
        "creator": Creator(creator_id="s1:a", name="A"),
        "text_extent": "none",
        "language": None,
    }
    base.update(overrides)
    return ItemFacts(**base)


def test_a_ranking_without_an_ordinal_is_not_a_ranking() -> None:
    with pytest.raises(ValidationError):
        facts(shape="ranking")


def test_a_ranking_may_state_its_ordinal_and_its_returned_count() -> None:
    ranking = facts(shape="ranking", ordinal=3, of=25)
    assert (ranking.ordinal, ranking.of) == (3, 25)


def test_an_article_still_has_no_of() -> None:
    with pytest.raises(ValidationError):
        facts(of=3)


def test_a_procedure_needs_at_least_two_ordered_steps() -> None:
    with pytest.raises(ValidationError):
        facts(shape="procedure", steps=[Step(text="Heat the oven.")])
    procedure = facts(
        shape="procedure",
        steps=[Step(text="Heat the oven."), Step(text="Bake the loaf.")],
    )
    assert [step.text for step in procedure.steps] == ["Heat the oven.", "Bake the loaf."]


def test_a_data_item_states_at_least_one_metric() -> None:
    with pytest.raises(ValidationError):
        facts(shape="data")
    metric = Metric(
        metric="views",
        value=4205,
        unit="views",
        as_of=datetime(2026, 11, 16, tzinfo=UTC),
    )
    assert facts(shape="data", metrics=[metric]).metrics[0].metric == "views"


def test_a_quantity_without_a_unit_is_not_a_quantity() -> None:
    with pytest.raises(ValidationError):
        Quantity.model_validate({"value": 200, "unit": ""})


def test_a_numeric_metric_without_a_unit_is_refused() -> None:
    with pytest.raises(ValidationError):
        Metric.model_validate(
            {"metric": "views", "value": 4205, "as_of": datetime(2026, 11, 16, tzinfo=UTC)}
        )


def test_a_stated_metric_value_needs_its_date() -> None:
    with pytest.raises(ValidationError):
        Metric.model_validate(
            {"metric": "views", "value": 4205, "unit": "views"}
        )


def test_a_score_needs_its_scale_label() -> None:
    assert Score(value=81, label="user score").label == "user score"
    with pytest.raises(ValidationError):
        Score(value=81, label="")


def test_a_procedure_keeps_its_panel_facts_without_printing_them() -> None:
    procedure = facts(
        shape="procedure",
        steps=[Step(text="Mix."), Step(text="Bake.")],
        ingredients=[Ingredient(text="Flour", quantity=Quantity(value=200, unit="g"))],
        tools=["loaf tin"],
        makes=Makes(value=8, unit="slices"),
        duration_s=2700,
    )
    assert procedure.ingredients[0].quantity is not None
    assert procedure.makes is not None and procedure.makes.value == 8
    assert procedure.duration_s == 2700


def test_the_shape_vocabulary_is_closed() -> None:
    with pytest.raises(ValidationError):
        facts(shape="recipe")
