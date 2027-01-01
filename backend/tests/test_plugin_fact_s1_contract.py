"""S1a canonical payload.facts contract: closed blocks, ranges and scalar refusals."""

from __future__ import annotations

import copy

import pytest

from app.curated.contracts.plugin_facts import (
    BEHAVIOURS,
    FACT_CAPABILITIES,
    FACT_CAPABILITY_ORDER,
    FACTS_CONTRACT_VERSION,
    DeclaredFactsError,
    validate_payload_facts,
)

ALL = ("ordered_rows", "start_times", "picture", "prose")


def payload() -> dict[str, object]:
    return {
        "id": "item-1",
        "title": "Harbour Festival 2027",
        "facts": {
            "zone": "Europe/London",
            "prose": {
                "title": "Harbour Festival 2027",
                "meta": ["Harbourlight", "12-14 June"],
                "deck": "Three days on the quay.",
                "byline": "Harbour Festival",
                "body": ["First paragraph.", "Second paragraph."],
                "reading_minutes": 3,
                "credits": ["Harbour Festival programme"],
            },
            "ordered_rows": [
                {"title": "Opening concert", "duration_s": 5400},
                {"title": "Late set"},
            ],
            "start_times": [
                {
                    "id": "s1",
                    "label": "Opening concert",
                    "at": "2027-06-12T18:00:00+01:00",
                    "end": "2027-06-12T19:30:00+01:00",
                    "venue": "Quay Stage",
                    "body": "Doors 17:30.",
                    "credits": ["Harbour Festival"],
                }
            ],
            "picture": {
                "url": "https://example.invalid/owned/harbour-poster.png",
                "kind": "illustration",
                "credit": "Owned synthetic poster fixture",
                "caption": "Owned synthetic poster fixture, not a real event poster",
                "alt": "Abstract harbour poster",
            },
        },
    }


def validate(doc: dict[str, object], declared: tuple[str, ...] = ALL):
    return validate_payload_facts(
        doc,
        declared_capabilities=declared,
        declared_contract=FACTS_CONTRACT_VERSION,
    )


def refused(doc: dict[str, object], declared: tuple[str, ...] = ALL) -> DeclaredFactsError:
    with pytest.raises(DeclaredFactsError) as error:
        validate(doc, declared)
    return error.value


def test_constants_are_the_closed_sets() -> None:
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


def test_valid_blocks_project_to_typed_facts_in_canonical_order() -> None:
    declared = validate(payload())
    assert declared.capabilities() == ("ordered_rows", "start_times", "prose", "picture")
    assert declared.zone == "Europe/London"
    assert declared.prose is not None and declared.prose.deck == "Three days on the quay."
    assert [row.title for row in declared.ordered_rows or ()] == ["Opening concert", "Late set"]
    assert declared.ordered_rows is not None and declared.ordered_rows[0].duration_s == 5400
    event = (declared.start_times or ())[0]
    assert (event.id, event.label, event.venue, event.end) == (
        "s1",
        "Opening concert",
        "Quay Stage",
        "2027-06-12T19:30:00+01:00",
    )
    assert declared.picture is not None and declared.picture.kind == "illustration"


def test_capability_order_does_not_follow_json_key_order() -> None:
    doc = payload()
    facts = doc["facts"]
    assert isinstance(facts, dict)
    doc["facts"] = dict(reversed(list(facts.items())))
    assert validate(doc).capabilities() == ("ordered_rows", "start_times", "prose", "picture")


@pytest.mark.parametrize(
    ("change", "block", "field"),
    [
        (lambda f: f["ordered_rows"][0].update(title="   "), "ordered_rows", "title"),
        (lambda f: f["ordered_rows"][0].update(duration_s=0), "ordered_rows", "duration_s"),
        (
            lambda f: f["ordered_rows"].append({"title": "Bad", "duration_s": True}),
            "ordered_rows",
            "duration_s",
        ),
        (lambda f: f["start_times"][0].update(id=""), "start_times", "id"),
        (lambda f: f["start_times"][0].update(label=""), "start_times", "label"),
        (lambda f: f["start_times"][0].update(at="2027-06-12T18:00:00"), "start_times", "at"),
        (
            lambda f: f["start_times"][0].update(end="2027-06-12T17:00:00+01:00"),
            "start_times",
            "end",
        ),
        (lambda f: f["start_times"][0].update(end="2027-06-12T19:30:00"), "start_times", "end"),
        (
            lambda f: f["prose"].update(
                title="", deck=None, byline=None, body=[], reading_minutes=None
            ),
            "prose",
            "empty",
        ),
        (lambda f: f["picture"].update(url="data:image/png;base64,AAAA"), "picture", "url"),
        (lambda f: f["picture"].update(url="file:///tmp/poster.png"), "picture", "url"),
        (lambda f: f["picture"].update(url="/owned/poster.png"), "picture", "url"),
        (lambda f: f["picture"].update(px_w=1200), "picture", "px_w"),
    ],
)
def test_invalid_fields_are_refused_with_block_and_field(change, block: str, field: str) -> None:
    doc = payload()
    facts = doc["facts"]
    assert isinstance(facts, dict)
    change(facts)
    error = refused(doc)
    assert error.code == "facts_invalid"
    assert (error.block, error.field) == (block, field)


def test_start_times_require_a_valid_zone() -> None:
    doc = payload()
    facts = doc["facts"]
    assert isinstance(facts, dict)
    del facts["zone"]
    error = refused(doc)
    assert (error.code, error.block, error.field) == ("facts_invalid", "start_times", "zone")

    bad = payload()
    bad_facts = bad["facts"]
    assert isinstance(bad_facts, dict)
    bad_facts["zone"] = "Mars/Olympus"
    error = refused(bad)
    assert (error.code, error.block, error.field) == ("facts_invalid", "zone", "zone")


def test_events_with_no_end_are_valid() -> None:
    doc = payload()
    facts = doc["facts"]
    assert isinstance(facts, dict)
    facts["start_times"][0]["end"] = ""
    assert (validate(doc).start_times or ())[0].end == ""


def test_unknown_extra_and_undeclared_blocks_are_refused() -> None:
    doc = payload()
    facts = doc["facts"]
    assert isinstance(facts, dict)
    facts["layout"] = "hero"
    error = refused(doc)
    assert (error.code, error.block, error.field) == ("facts_invalid", "facts", "unknown")

    only = payload()
    only_facts = only["facts"]
    assert isinstance(only_facts, dict)
    only_facts["ordered_rows"] = only_facts["ordered_rows"]
    del only_facts["prose"]
    del only_facts["picture"]
    error = refused(only, ("ordered_rows",))
    assert (error.code, error.block) == ("facts_undeclared", "start_times")


def test_declared_missing_and_generic_envelope_codes() -> None:
    doc = payload()
    del doc["facts"]
    error = refused(doc)
    assert (error.code, error.block, error.field) == ("facts_invalid", "facts", "missing")

    with pytest.raises(DeclaredFactsError) as undeclared:
        validate_payload_facts(payload(), declared_capabilities=(), declared_contract=None)
    assert undeclared.value.code == "facts_undeclared"

    with pytest.raises(DeclaredFactsError) as envelope:
        validate_payload_facts(
            {"title": "No facts"}, declared_capabilities=(), declared_contract=None
        )
    assert envelope.value.code == "facts_generic_envelope"


def test_incompatible_contract_and_unknown_capability_are_typed_refusals() -> None:
    with pytest.raises(DeclaredFactsError) as error:
        validate_payload_facts(payload(), declared_capabilities=ALL, declared_contract="facts@2")
    assert error.value.code == "facts_contract_incompatible"

    with pytest.raises(DeclaredFactsError) as unknown:
        validate_payload_facts(
            payload(), declared_capabilities=("metrics",), declared_contract="facts@1"
        )
    assert unknown.value.code == "unknown_fact_capability"


def test_refusals_carry_scalars_and_never_item_content() -> None:
    doc = payload()
    facts = doc["facts"]
    assert isinstance(facts, dict)
    facts["picture"]["url"] = "https://example.invalid/private-token-98765"
    facts["picture"]["credit"] = "Secret credit content"
    facts["picture"]["px_w"] = 10
    error = refused(doc)
    assert "private-token-98765" not in str(error)
    reason = error.reason()
    assert reason.kind == "facts"
    assert reason.code == "facts_invalid"
    assert all(isinstance(value, (str, int, float, bool)) for value in reason.params.values())
    assert "private-token-98765" not in str(reason.model_dump())


def test_deepcopy_payload_is_independent() -> None:
    doc = payload()
    first = validate(doc)
    changed = copy.deepcopy(doc)
    assert validate(changed).model_dump() == first.model_dump()
