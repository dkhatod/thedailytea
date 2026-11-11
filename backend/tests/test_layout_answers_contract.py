"""The answers a layout read carries are a typed contract (Q72).

`additionalProperties: true` permits any shape and protects none, so `resolved`
and `chosen` are Pydantic models and every response is validated through them.
Three failures this file exists for:

- **a missing field** — a response whose block has no answer is refused, by name;
- **a silent extra** — a key the schema does not declare is a red test, not a
  quiet field on the wire;
- **two authors** — the projection's keys and the schema's are one list, and the
  catalogue's names are the schema's names, so adding one side only fails here.
"""

from __future__ import annotations

from typing import Literal, get_args, get_origin

import pytest
from pydantic import ValidationError

from app.composition.heights import HEIGHTS
from app.composition.looks import LOOKS, Because
from app.composition.widths import WIDTHS
from app.schemas.layouts import BlockAnswers, ChosenBlock, LayoutOut, ResolvedBlock
from app.services.layout_resolved import with_resolved


def _section(*blocks: dict) -> dict:
    return {"key": "front", "title": "Front Page", "pages": 1, "blocks": list(blocks)}


def _layout(section: dict) -> dict:
    return {"schema": 3, "name": "Front page", "sections": [section]}


def _payload(*blocks: dict) -> dict:
    """The answer the payload carries for a one-block layout's first block."""
    return with_resolved(_layout(_section(*blocks)))["sections"][0]["blocks"][0]


# --- The answers are a typed contract (Q72) -------------------------------


def _out(layout: dict, presets: dict | None = None) -> LayoutOut:
    """A layout response, through the model FastAPI serves, with no presets."""
    return LayoutOut(layout=layout, presets=presets or {})


def test_the_projection_states_exactly_the_fields_the_schema_declares() -> None:
    """One field per model field: a field added to one side only is red (Q72)."""
    block = _payload({"key": "a", "style": "lead", "look": "tile"})
    assert set(block["resolved"]) == set(ResolvedBlock.model_fields)
    assert set(block["chosen"]) == set(ChosenBlock.model_fields)


def test_the_projection_it_builds_passes_the_schema() -> None:
    """The strongest statement of one author: what is sent is what is declared."""
    for block in (
        {"key": "a", "style": "lead"},
        {"key": "a", "style": "lead", "look": "tile"},
        {"key": "a", "style": "brief", "look": "row", "width": "full", "height": "half"},
        {"key": "a", "selection": {"tags": ["podcast"]}},
        {"key": "a"},
        {"key": "a", "max": 0},
    ):
        BlockAnswers.model_validate(_payload(block))


def test_a_block_without_its_answers_fails_validation_by_name() -> None:
    """A layout with a block and no answer is refused, and the path names it."""
    layout = _layout(_section({"key": "lead", "style": "lead"}))
    with pytest.raises(ValidationError) as raised:
        _out(layout)
    message = str(raised.value)
    assert "sections.0.blocks.0.resolved" in message
    assert "sections.0.blocks.0.chosen" in message


def test_a_resolved_with_a_key_the_schema_does_not_declare_fails_validation() -> None:
    """A silent extra field is a red test, not a quiet key on the wire (Q72)."""
    block = _payload({"key": "a", "style": "lead"})
    block["resolved"]["note"] = "the composer decided"
    with pytest.raises(ValidationError) as raised:
        _out(_layout({**_section(), "blocks": [block]}))
    assert "sections.0.blocks.0.resolved.note" in str(raised.value)
    assert "extra_forbidden" in str(raised.value)


def test_a_look_outside_the_catalogue_is_not_a_look_on_the_wire() -> None:
    """The `look` names are the catalogue's, so a typo fails at the server (Q72)."""
    block = _payload({"key": "a", "style": "lead"})
    block["resolved"]["look"] = "hologram"
    with pytest.raises(ValidationError) as raised:
        _out(_layout({**_section(), "blocks": [block]}))
    assert "sections.0.blocks.0.resolved.look" in str(raised.value)


def test_a_preset_block_is_held_to_the_same_shape() -> None:
    """The surface clones a preset's block, so a preset answers or it fails."""
    with pytest.raises(ValidationError) as raised:
        _out(
            _layout(_section()),
            presets={"front_page": _layout(_section({"key": "lead", "style": "lead"}))},
        )
    assert "front_page.sections.0.blocks.0.resolved" in str(raised.value)


def _enum(annotation: object) -> set[str]:
    """The string values of a `Literal[...] | None` annotation."""
    return {
        value
        for name in get_args(annotation)
        if get_origin(name) is Literal
        for value in get_args(name)
    }


def test_the_schema_names_the_catalogues_own_looks_widths_and_sizes() -> None:
    """The schema restates the catalogue on purpose, so this pins the two (Q72)."""

    for model in (ResolvedBlock, ChosenBlock):
        assert _enum(model.model_fields["look"].annotation) == set(LOOKS)
        assert _enum(model.model_fields["width"].annotation) == set(WIDTHS)
        assert _enum(model.model_fields["height"].annotation) == set(HEIGHTS)
    assert _enum(ResolvedBlock.model_fields["adjusted_from"].annotation) == set(LOOKS)


def test_a_moved_choice_states_a_reason_the_composer_owns() -> None:
    """`because` is a string, so one test binds it to `looks`' own vocabulary."""
    answer = _payload({"key": "a", "style": "lead", "look": "tile"})["resolved"]
    assert answer["adjusted_from"] == "tile"
    assert answer["because"] in get_args(Because)


