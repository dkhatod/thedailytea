"""The one layout validator (ADR-0038; TASK-DK0098).

A layout is authored JSON, so it is checked once on the way in. These tests
walk one bad field at a time and pin the error's `field` and `code`; the
`PUT` endpoint is proved in `test_layout_api_db.py`.

**Written before the implementation.** No database: the validator is pure.
"""

from __future__ import annotations

import copy

import pytest

from app.composition.page_bounds import EDITION_PAGES_MAX
from app.core.papers import DEFAULT_LAYOUT, layout_preset
from app.services.layouts import InvalidLayoutError, validate_layout, without_legacy_feed_keys


def _layout(**section: object) -> dict:
    """The default preset with one field of its first section changed."""
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    layout["sections"][0].update(section)
    return layout


def _errors(layout: object) -> list[dict[str, str]]:
    with pytest.raises(InvalidLayoutError) as caught:
        validate_layout(layout)
    return caught.value.errors


def test_the_default_preset_is_valid() -> None:
    """The paper the engine ships must pass the editor's own gate."""
    validate_layout(DEFAULT_LAYOUT)


@pytest.mark.parametrize(
    ("mutate", "field"),
    [
        (lambda layout: layout.update(name="The \x00Daily"), "name"),
        (lambda layout: layout["sections"][0].update(title="Front \x00Page"), "sections[0].title"),
        (lambda layout: layout["sections"][0].update(key="fr\x00ont"), "sections[0].key"),
        (
            lambda layout: layout["sections"][0].update(feed={"tags": ["ne\x00ws"]}),
            "sections[0].feed.tags[0]",
        ),
        # `span`/`style` values are not read by the composer, so no field rule
        # checks them; the NUL scan covers the whole document regardless.
        (lambda layout: layout["sections"][0].update(span="wide\x00"), "sections[0].span"),
    ],
)
def test_a_string_containing_a_nul_byte_is_refused_wherever_it_sits(mutate, field) -> None:
    """Postgres text/jsonb cannot store NUL, so a layout carrying one must
    be refused here (422) instead of failing the insert as a 500."""
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    mutate(layout)
    assert _errors(layout) == [{"field": field, "code": "bad_value"}]


def test_an_authored_layout_with_blocks_and_a_dynamic_last_section_is_valid() -> None:
    layout = {
        "schema": 3,
        "name": "The Daily",
        "sections": [
            {
                "key": "front",
                "title": "The Front",
                "pages": 2,
                "feed": {"tags": ["news"]},
                "window": "24h",
                "rank": "source_priority",
                "cap": 20,
                "repeat": False,
                "empty": "Nothing yet.",
                "blocks": [
                    {"key": "lead", "max": 3},
                    {"key": "watch", "selection": {"media": "video"}, "max": 6},
                ],
            },
            {"key": "wire", "title": "The Wire", "pages": "dynamic", "window": "7d"},
        ],
    }
    validate_layout(layout)


@pytest.mark.parametrize(
    ("where", "field"),
    [
        ("layout", "colour"),
        ("section", "sections[0].colour"),
        ("block", "sections[0].blocks[0].colour"),
        ("feed", "sections[0].feed.colour"),
        ("selection", "sections[0].blocks[1].selection.colour"),
    ],
)
def test_an_unknown_key_is_refused_wherever_it_sits(where: str, field: str) -> None:
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    section = layout["sections"][0]
    section["blocks"] = [{"key": "lead", "max": 1}, {"key": "rail", "max": 2}]
    target = {
        "layout": layout,
        "section": section,
        "block": section["blocks"][0],
        "feed": section.setdefault("feed", {}),
        "selection": section["blocks"][1].setdefault("selection", {"tags": ["news"]}),
    }[where]
    target["colour"] = "red"

    assert _errors(layout) == [{"field": field, "code": "unknown_key"}]


def test_the_retired_feed_types_key_is_dropped_before_the_gate_and_nothing_else_is() -> None:
    """A paper saved before ADR-0046 carries `feed.types`, which the composer
    ignores (`composition/feed.py`). The gate still refuses an unknown key, so the
    boundary drops this one key instead of widening the vocabulary (T6)."""
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    layout["sections"][0]["feed"] = {"tags": ["news"], "types": ["article"]}

    assert _errors(layout) == [{"field": "sections[0].feed.types", "code": "unknown_key"}]

    clean = without_legacy_feed_keys(layout)
    validate_layout(clean)
    assert clean["sections"][0]["feed"] == {"tags": ["news"]}
    # The caller's draft is untouched: a copy, not an edit in place.
    assert layout["sections"][0]["feed"] == {"tags": ["news"], "types": ["article"]}

    # The one key is dropped; a key nobody reads is still a fault.
    clean["sections"][0]["feed"]["colour"] = "red"
    assert _errors(clean) == [{"field": "sections[0].feed.colour", "code": "unknown_key"}]


@pytest.mark.parametrize("pages", [0, -1, EDITION_PAGES_MAX + 1])
def test_a_section_page_budget_must_be_in_range(pages: object) -> None:
    assert _errors(_layout(pages=pages)) == [{"field": "sections[0].pages", "code": "out_of_range"}]


def test_a_page_budget_that_is_not_a_number_is_refused() -> None:
    assert _errors(_layout(pages="two")) == [{"field": "sections[0].pages", "code": "type"}]


def test_only_the_last_section_may_be_dynamic() -> None:
    assert _errors(_layout(pages="dynamic")) == [{"field": "sections[0].pages", "code": "not_last"}]
    # Absent is a dynamic budget too: the composer grows the section.
    assert _errors(_layout(pages=None)) == [{"field": "sections[0].pages", "code": "not_last"}]


def test_the_fixed_page_budgets_may_not_promise_more_than_an_edition_prints() -> None:
    """`EDITION_PAGES_MAX` is a ceiling on the paper, not on one section."""
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    layout["sections"][0]["pages"] = EDITION_PAGES_MAX
    layout["sections"][1] = {
        "key": "latest",
        "title": "Latest",
        "pages": 1,
        "feed": {"tags": ["news"]},
    }
    assert _errors(layout) == [{"field": "sections", "code": "out_of_range"}]


@pytest.mark.parametrize("rank", ["oldest_first", "random"])
def test_an_unknown_rank_is_refused(rank: object) -> None:
    assert _errors(_layout(rank=rank)) == [{"field": "sections[0].rank", "code": "bad_value"}]


def test_a_rank_that_is_not_a_name_is_refused() -> None:
    assert _errors(_layout(rank=4)) == [{"field": "sections[0].rank", "code": "type"}]


@pytest.mark.parametrize("window", ["2 years", "0d", "400d", "24", 24])
def test_a_window_the_pipeline_cannot_read_is_refused(window: object) -> None:
    code = "bad_value" if isinstance(window, str) else "type"
    assert _errors(_layout(window=window)) == [{"field": "sections[0].window", "code": code}]


def test_a_cap_may_not_exceed_what_an_edition_holds() -> None:
    assert _errors(_layout(cap=201)) == [{"field": "sections[0].cap", "code": "out_of_range"}]


def test_a_block_style_outside_the_roles_is_refused() -> None:
    layout = _layout()
    layout["sections"][0]["blocks"][0]["style"] = "heroic"
    assert _errors(layout) == [{"field": "sections[0].blocks[0].style", "code": "bad_value"}]


@pytest.mark.parametrize("maximum", [0, 31, "4"])
def test_a_block_max_must_be_in_range(maximum: object) -> None:
    layout = _layout()
    layout["sections"][0]["blocks"][0]["max"] = maximum
    code = "type" if isinstance(maximum, str) else "out_of_range"
    assert _errors(layout) == [{"field": "sections[0].blocks[0].max", "code": code}]


def test_a_media_kind_outside_the_closed_set_is_refused() -> None:
    layout = _layout()
    layout["sections"][0]["blocks"][1]["selection"] = {"tags": ["news"], "media": "hologram"}
    assert _errors(layout) == [
        {"field": "sections[0].blocks[1].selection.media", "code": "bad_value"}
    ]


def test_two_sections_may_not_share_a_key() -> None:
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    layout["sections"][1]["key"] = "front"
    assert _errors(layout) == [{"field": "sections[1].key", "code": "duplicate_key"}]


def test_a_section_without_a_title_is_refused() -> None:
    assert _errors(_layout(title="  ")) == [{"field": "sections[0].title", "code": "required"}]


def test_an_empty_section_list_is_refused() -> None:
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    layout["sections"] = []
    assert _errors(layout) == [{"field": "sections", "code": "required"}]


def test_a_layout_that_is_not_an_object_is_refused() -> None:
    assert _errors([]) == [{"field": "layout", "code": "type"}]


def test_a_schema_2_layout_is_refused_on_save() -> None:
    """Schema 2 is a migration input; the editor writes schema 3."""
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    layout["schema"] = 2
    assert _errors(layout) == [{"field": "schema", "code": "bad_value"}]


@pytest.mark.parametrize(
    ("type_spec", "field"),
    [
        ({"page": "a3"}, "type.page"),
        ({"family": "comic-sans"}, "type.family"),
        ({"size_px": 0}, "type"),
        ({"margin_mm": {"top": -1}}, "type.margin_mm"),
        ({"margin_mm": {"top": 10, "inset": 2}}, "type.margin_mm"),
        # A margin the page cannot hold leaves no room for type, so the paper
        # that saved it would print no page at all.
        ({"margin_mm": {"top": 9, "right": 16, "bottom": 10, "left": 16}}, "type.margin_mm"),
        ({"margin_mm": {"top": 18, "right": 41, "bottom": 10, "left": 16}}, "type.margin_mm"),
    ],
)
def test_the_frozen_type_must_print(type_spec: dict, field: str) -> None:
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    layout["type"] = type_spec
    assert _errors(layout) == [{"field": field, "code": "bad_value"}]


def test_overflow_is_a_closed_choice_of_two() -> None:
    """`overflow` says what a full section does (ADR-0047). Absent is `strict`,
    so a stored paper keeps its shape; a value outside the pair is refused."""
    stored = copy.deepcopy(layout_preset("front_page"))
    assert stored["overflow"] == "continue"

    validate_layout({**stored, "overflow": "strict"})
    validate_layout({**stored, "overflow": "continue"})
    # Absent is the whole case: a paper saved before the choice existed.
    older = {key: value for key, value in stored.items() if key != "overflow"}
    validate_layout(older)

    with pytest.raises(InvalidLayoutError) as raised:
        validate_layout({**stored, "overflow": "sometimes"})
    assert {"field": "overflow", "code": "bad_value"} in raised.value.errors


@pytest.mark.parametrize("margin", [10, 40])
def test_a_margin_the_page_can_hold_is_accepted(margin: int) -> None:
    """The floor and the ceiling are both printable, so a reader can reach them."""
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    layout["type"] = {
        "family": "source-serif-4",
        "weight": 400,
        "page": "a4",
        "margin_mm": {"top": margin, "right": margin, "bottom": margin, "left": margin},
    }
    validate_layout(layout)


def test_a_valid_type_spec_is_accepted() -> None:
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    layout["type"] = {
        "family": "source-serif-4",
        "weight": 400,
        "size_px": 17,
        "leading_px": 26,
        "page": "a4",
        "margin_mm": {"top": 18, "right": 16, "bottom": 10, "left": 16},
    }
    validate_layout(layout)


def test_every_fault_is_reported_not_just_the_first() -> None:
    """The settings form marks every bad field in one save."""
    layout = _layout(pages=0, rank="random")
    assert {error["field"] for error in _errors(layout)} == {
        "sections[0].pages",
        "sections[0].rank",
    }


def test_an_error_names_a_field_and_a_code_and_never_the_value() -> None:
    """`docs/testing-and-deployment.md`: request content is never echoed."""
    layout = _layout(window="secret-window")
    error = _errors(layout)[0]
    assert set(error) == {"field", "code"}
    assert "secret" not in str(error)
