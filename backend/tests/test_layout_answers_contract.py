"""The answers a layout read carries are a typed contract (Q72, Q73).

`additionalProperties: true` permits any shape and protects none, so `resolved`
and `chosen` are Pydantic models, `layout` is one too, and every response is
validated through them. The failures this file exists for:

- **a permitted shape** — `openapi.json` said `additionalProperties` for a
  layout's interior, so `ResolvedBlock` never reached a client. The test asserts
  on `LayoutOut.model_json_schema()`, because a runtime-only validator passes
  every JSON test and fails that one;
- **a missing field** — a response whose block has no answer is refused, by name;
- **a silent extra** — a key the schema does not declare is a red test, not a
  quiet field on the wire;
- **a rewritten paper** — a real layout comes back with the keys it was stored
  with, and no key it did not have;
- **two authors** — the projection's keys and the schema's are one list, and the
  catalogue's names are the schema's names, so adding one side only fails here.
"""

from __future__ import annotations

from typing import Literal, get_args, get_origin

import pytest
from pydantic import ValidationError

from app.composition.heights import HEIGHTS
from app.composition.looks import LOOKS, Because, ChosenBy
from app.composition.widths import WIDTHS
from app.core.papers import LAYOUT_PRESETS
from app.schemas.layouts import (
    BlockAnswers,
    ChosenBlock,
    LayoutAnswers,
    LayoutOut,
    ResolvedBlock,
)
from app.services import layout_resolved as projection
from app.services.layout_resolved import with_resolved


def _section(*blocks: dict) -> dict:
    return {"key": "front", "title": "Front Page", "pages": 1, "blocks": list(blocks)}


def _layout(section: dict) -> dict:
    return {"schema": 3, "name": "Front page", "sections": [section]}


def _payload(*blocks: dict) -> dict:
    """The answer the payload carries for a one-block layout's first block."""
    return with_resolved(_layout(_section(*blocks)))["sections"][0]["blocks"][0]


def _out(layout: dict, presets: dict | None = None) -> LayoutOut:
    """A layout response, through the model FastAPI serves."""
    return LayoutOut(layout=layout, presets=presets or {})


def _written(out: LayoutOut) -> dict:
    """The layout the wire carries, as JSON: what a client reads and posts back.

    Dumped the way both routes dump it (`response_model_exclude_unset`), so a key
    the payload never carried does not arrive here as `null` either.
    """
    return out.model_dump(mode="json", by_alias=True, exclude_unset=True)["layout"]


def _without_answers(layout: dict) -> dict:
    """`layout` minus the two answers, which are additions beside it (Q70)."""
    clean = dict(layout)
    clean["sections"] = [
        {
            **section,
            "blocks": [
                {k: v for k, v in block.items() if k not in {"resolved", "chosen"}}
                for block in section["blocks"]
            ],
        }
        if "blocks" in section
        else dict(section)
        for section in layout["sections"]
    ]
    return clean


# --- The answers are a typed contract (Q72) -------------------------------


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


def test_a_reason_the_schema_does_not_know_fails_by_name() -> None:
    """`kind`/`code` are closed sets and `params` is typed per code (Q75)."""
    for reason, named, why in (
        (
            {"kind": "block", "code": "hunch", "params": {}},
            "resolved.decided_by",
            "union_tag_invalid",
        ),
        (
            {"kind": "block", "code": "style", "params": {"role": "lead"}},
            "decided_by.style.params.role",
            "extra_forbidden",
        ),
        ({"kind": "rule", "code": "look", "params": {}}, "decided_by.look.kind", "literal_error"),
        ({"kind": "block", "code": "look"}, "decided_by.look.params", "missing"),
    ):
        block = _payload({"key": "a", "style": "lead"})
        block["resolved"]["decided_by"] = reason
        with pytest.raises(ValidationError) as raised:
            _out(_layout({**_section(), "blocks": [block]}))
        message = str(raised.value)
        assert named in message, message
        assert why in message, message


def test_a_decline_names_no_look_and_a_look_has_a_decider() -> None:
    """`look` is `null` exactly when `decided_by.kind` is `paper`, by rule (Q75).

    A convention would be caught by a reader: a decline that still names a look
    prints as a fact, and a look with nothing to have decided it has no reason.
    """
    declined_with_a_look = _payload({"key": "a", "style": "lead"})
    declined_with_a_look["resolved"]["decided_by"] = {
        "kind": "paper",
        "code": "depends-on-items",
        "params": {},
    }
    with pytest.raises(ValidationError) as raised:
        _out(_layout({**_section(), "blocks": [declined_with_a_look]}))
    assert "resolved.look is null exactly when" in str(raised.value)

    a_look_with_no_decider = _payload({"key": "a", "style": "lead"})
    a_look_with_no_decider["resolved"]["look"] = None
    with pytest.raises(ValidationError) as raised:
        _out(_layout({**_section(), "blocks": [a_look_with_no_decider]}))
    assert "resolved.look is null exactly when" in str(raised.value)


def test_a_preset_block_is_held_to_the_same_shape() -> None:
    """The surface clones a preset's block, so a preset answers or it fails."""
    with pytest.raises(ValidationError) as raised:
        _out(
            _layout(_section()),
            presets={"front_page": _layout(_section({"key": "lead", "style": "lead"}))},
        )
    assert "front_page.sections.0.blocks.0.resolved" in str(raised.value)


# --- The schema a client reads (Q73, Q74) ---------------------------------


def test_the_wire_schema_references_the_answers_rather_than_permitting_anything() -> None:
    """`openapi.json` must name the answers, not permit any shape (Q73, Q74).

    The whole point of this test is that it reads the *generated schema*: a
    runtime-only validator passes every JSON test above and fails here, because
    `layout` would still be `additionalProperties` and `ResolvedBlock` would never
    reach a client.
    """
    schema = LayoutOut.model_json_schema()
    assert schema["properties"]["layout"] == {"$ref": "#/$defs/LayoutAnswers"}
    defs = schema["$defs"]
    assert {"ResolvedBlock", "ChosenBlock", "LayoutAnswers", "SectionAnswers"} <= set(defs)

    resolved = defs["ResolvedBlock"]
    assert resolved["required"] == ["look", "width", "height", "decided_by", "because"]
    assert resolved["additionalProperties"] is False
    assert defs["ChosenBlock"]["additionalProperties"] is False

    # The authored levels stay open: a person's own keys and a stored `span` pass.
    for open_level in ("LayoutAnswers", "SectionAnswers", "BlockAnswers"):
        assert defs[open_level]["additionalProperties"] is True


def test_a_real_paper_comes_back_with_the_keys_it_was_stored_with() -> None:
    """A layout round-trips through the response key-for-key (Q73's condition).

    The fixture is the paper this app ships — not one synthesized for the test —
    and it holds the shapes a model could quietly rewrite: a section that declares
    no `blocks` (so `blocks` must stay absent rather than arrive as `null`), and a
    section whose authored keys are not on any answer.
    """
    stored = LAYOUT_PRESETS["front_page"]
    assert "blocks" not in stored["sections"][1], "the fixture must exercise an absent key"
    response = _out(with_resolved(stored))
    # The keys must survive the model that now carries them: on a free-form dict
    # this half is trivial, which is why the typing and the round trip are one
    # claim (Q73).
    assert isinstance(response.layout, LayoutAnswers)
    written = _written(response)

    assert "blocks" not in written["sections"][1]
    assert _without_answers(written) == stored
    # And the answers are there, beside the blocks rather than instead of them.
    assert written["sections"][0]["blocks"][0]["resolved"]["look"] == "story"


# --- The vocabulary is the catalogue's (Q72, Q74, Q75) --------------------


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


def test_decided_by_states_the_composers_own_words_as_a_reason() -> None:
    """Each `ChosenBy` has one code, and `because` is its own adjustment vocabulary.

    The composer owns both vocabularies (`composition.looks`), and the projection
    must not invent a third name for either: one test, both lists.
    """
    schema = LayoutOut.model_json_schema()["$defs"]
    codes = {
        name: schema[model]["properties"]["code"]["const"]
        for name, model in (
            ("reader", "DecidedByLook"),
            ("automatic", "DecidedByAutomatic"),
            ("type_default", "DecidedByTypeDefault"),
        )
    }
    assert codes == {"reader": "look", "automatic": "automatic", "type_default": "type-default"}
    assert set(codes) == set(get_args(ChosenBy))
    # A decline is the projection's own reason, and the paper is the decider.
    assert schema["DecidedByItems"]["properties"]["kind"]["const"] == "paper"
    assert schema["DecidedByNothingToPrint"]["properties"]["kind"]["const"] == "paper"


def test_every_reason_the_projection_states_is_one_the_schema_declares() -> None:
    """The projection's words and the schema's closed set are one list (Q75).

    Two authors would drift: a code renamed in the service, or a code declared and
    never emitted, is a red test here rather than a field a client cannot read.
    """
    declared = {
        member["properties"]["code"]["const"]
        for member in LayoutOut.model_json_schema()["$defs"].values()
        if "code" in member.get("properties", {})
    }
    stated = {
        projection.BY_LOOK,
        projection.BY_STYLE,
        projection.BY_PIN,
        projection.DEPENDS_ON_ITEMS,
        projection.NOTHING_TO_PRINT,
        # The composer's own two, which the projection states when it asks it.
        "automatic",
        "type-default",
        # Reserved by the reason vocabulary: a look the tags decide, on their own.
        "selection-tags",
    }
    assert stated == declared


def test_a_moved_choice_states_a_reason_the_composer_owns() -> None:
    """`because` is a string, so one test binds it to `looks`' own vocabulary."""
    answer = _payload({"key": "a", "style": "lead", "look": "tile"})["resolved"]
    assert answer["adjusted_from"] == "tile"
    assert answer["because"] in get_args(Because)


def test_the_layout_answers_model_is_the_one_the_response_carries() -> None:
    """`LayoutOut.layout` is the model, not a dict beside it (Q73)."""
    out = _out(with_resolved(_layout(_section({"key": "lead", "style": "lead"}))))
    assert isinstance(out.layout, LayoutAnswers)
    (section,) = out.layout.sections
    assert section.blocks is not None
    assert isinstance(section.blocks[0], BlockAnswers)
