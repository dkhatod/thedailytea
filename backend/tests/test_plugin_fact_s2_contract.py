"""S2a declared form/shape/procedure facts: the facts@1 contract extension."""

from __future__ import annotations

from typing import Any

import pytest

from app.curated.contracts.plugin_facts import (
    BEHAVIOURS,
    FACT_CAPABILITIES,
    FACT_CAPABILITY_ORDER,
    FACTS_CONTRACT_VERSION,
    DeclaredFactsError,
    validate_payload_facts,
)

ALL = ("ordered_rows", "start_times", "picture", "prose", "form", "shape", "procedure")


def payload() -> dict[str, Any]:
    return {
        "title": "Sourdough at home",
        "facts": {
            "form": "article",
            "shape": "procedure",
            "prose": {
                "title": "Sourdough at home",
                "meta": ["Test Kitchen", "Autumn 2027"],
                "deck": "One loaf, two days, no shortcuts.",
                "byline": "Test Kitchen",
                "reading_minutes": 3,
                "body": ["The starter doubles in four hours.", "Bake covered first."],
                "credits": ["Test Kitchen recipe card"],
            },
            "procedure": {
                "steps": [
                    "200 g flour mixed with 150 ml water.",
                    "Fold the dough every hour.",
                    "Bake covered, then uncovered.",
                ],
                "ingredients": ["200 g flour", "150 ml water"],
                "tools": ["loaf tin"],
                "makes": {"value": 1, "unit": "loaf"},
                "duration_s": 5400,
            },
            "picture": {
                "url": "https://example.invalid/kitchen/loaf.png",
                "kind": "illustration",
                "credit": "Test Kitchen",
                "caption": "A scored loaf",
                "alt": "A scored loaf on a board",
            },
        },
    }


def validate(doc: dict[str, Any], declared: tuple[str, ...] = ALL):
    return validate_payload_facts(
        doc,
        declared_capabilities=declared,
        declared_contract=FACTS_CONTRACT_VERSION,
    )


def refused(doc: dict[str, Any], declared: tuple[str, ...] = ALL) -> DeclaredFactsError:
    with pytest.raises(DeclaredFactsError) as error:
        validate(doc, declared)
    return error.value


def test_capabilities_extend_the_closed_set_additively() -> None:
    assert FACTS_CONTRACT_VERSION == "facts@1"
    assert set(FACT_CAPABILITIES) == {
        "ordered_rows",
        "start_times",
        "picture",
        "prose",
        "form",
        "shape",
        "procedure",
    }
    assert FACT_CAPABILITY_ORDER == (
        "ordered_rows",
        "start_times",
        "prose",
        "picture",
        "form",
        "shape",
        "procedure",
    )
    assert BEHAVIOURS == ("own_channel", "group_rows")


def test_declared_form_shape_and_procedure_project_to_typed_facts() -> None:
    declared = validate(payload())
    assert declared.form == "article"
    assert declared.shape == "procedure"
    assert declared.capabilities() == ("prose", "picture", "form", "shape", "procedure")
    assert declared.procedure is not None
    assert declared.procedure.steps[0] == "200 g flour mixed with 150 ml water."
    assert declared.procedure.makes is not None
    assert (declared.procedure.makes.value, declared.procedure.makes.unit) == (1, "loaf")
    assert declared.procedure.duration_s == 5400


def test_declared_ranking_and_data_shapes_carry_their_defining_facts() -> None:
    ranking = {
        "facts": {
            "shape": "ranking",
            "ordinal": 3,
            "of": 25,
            "score": {"value": 81, "label": "user score", "of": 100},
        }
    }
    projected = validate(
        ranking,
        ("shape",),
    )
    assert (projected.shape, projected.ordinal, projected.of) == ("ranking", 3, 25)
    assert projected.score is not None and projected.score.label == "user score"

    data = {
        "facts": {
            "shape": "data",
            "metrics": [
                {
                    "metric": "views",
                    "value": 4205,
                    "unit": "views",
                    "as_of": "2027-06-01T09:00:00+00:00",
                }
            ],
        }
    }
    measured = validate(data, ("shape",))
    assert measured.metrics is not None
    assert measured.metrics[0].metric == "views"

    missing = refused({"facts": {"shape": "ranking"}}, ("shape",))
    assert (missing.code, missing.block, missing.field) == ("facts_invalid", "shape", "ordinal")
    empty = refused({"facts": {"shape": "data"}}, ("shape",))
    assert (empty.code, empty.block, empty.field) == ("facts_invalid", "shape", "metrics")
    stray = refused({"facts": {"shape": "story", "ordinal": 1}}, ("shape",))
    assert (stray.code, stray.block, stray.field) == ("facts_invalid", "shape", "ordinal")


def test_capability_gating_and_unknown_values_are_refusals() -> None:
    only_prose = payload()
    facts = only_prose["facts"]
    assert isinstance(facts, dict)
    error = refused(only_prose, ("prose",))
    assert (error.code, error.block) == ("facts_undeclared", "form")

    bad_form = payload()
    bad_form["facts"]["form"] = "recipe"
    error = refused(bad_form)
    assert (error.code, error.block, error.field) == ("facts_invalid", "form", "value")

    bad_shape = payload()
    bad_shape["facts"]["shape"] = "recipe"
    error = refused(bad_shape)
    assert (error.code, error.block, error.field) == ("facts_invalid", "shape", "value")


@pytest.mark.parametrize(
    ("change", "block", "field"),
    [
        (
            lambda f: f["procedure"].update(steps=["Only one step."]),
            "procedure",
            "steps",
        ),
        (
            lambda f: f["procedure"]["steps"].append("   "),
            "procedure",
            "steps",
        ),
        (
            lambda f: f["procedure"].update(duration_s=0),
            "procedure",
            "duration_s",
        ),
        (
            lambda f: f["procedure"].update(makes={"value": 0, "unit": "loaf"}),
            "procedure",
            "makes",
        ),
        (
            lambda f: f["procedure"].update(px_w=400),
            "procedure",
            "px_w",
        ),
    ],
)
def test_procedure_refusals_name_the_block_and_field(change, block: str, field: str) -> None:
    doc = payload()
    facts = doc["facts"]
    assert isinstance(facts, dict)
    change(facts)
    error = refused(doc)
    assert (error.code, error.block, error.field) == ("facts_invalid", block, field)


def test_procedure_block_and_shape_must_agree() -> None:
    no_steps = payload()
    no_steps["facts"]["shape"] = "story"
    error = refused(no_steps)
    assert (error.code, error.block, error.field) == ("facts_invalid", "procedure", "shape")

    missing = payload()
    del missing["facts"]["procedure"]
    error = refused(missing)
    assert (error.code, error.block, error.field) == ("facts_invalid", "procedure", "steps")
