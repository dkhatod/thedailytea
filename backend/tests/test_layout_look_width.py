"""A block's look and width are the reader's (design §2, §7, §8, §11; TASK-DK0094).

**Written before the implementation.**

Two optional keys on a block in a schema-3 layout: `look` (Automatic or a name
from the catalogue) and `width` (Automatic, Narrow, Half, Wide, Full). Save
refuses anything else; read falls back to Automatic. The composer still owns
geometry: a role rule beats a width, and a width never buys a block a look its
role forbids.
"""

from __future__ import annotations

import copy
import uuid

import pytest

from app.composition.layout import (
    Block,
    BlockItem,
    PageGeometry,
    Section,
    blocks_of,
    place,
    solve,
)
from app.composition.looks import LOOKS
from app.composition.typography import TypeSpec
from app.composition.widths import (
    WIDTH_SPANS,
    WidthResolution,
    resolve_width,
)
from app.core.papers import DEFAULT_LAYOUT
from app.services.layouts import InvalidLayoutError, validate_layout

SPEC = TypeSpec()

# --- Save-time validation --------------------------------------------------


def _layout(**block: object) -> dict:
    """The default preset with the first block of its first section changed."""
    layout = copy.deepcopy(DEFAULT_LAYOUT)
    layout["sections"][0]["blocks"][0].update(block)
    return layout


def _errors(layout: object) -> list[dict[str, str]]:
    with pytest.raises(InvalidLayoutError) as caught:
        validate_layout(layout)
    return caught.value.errors


def test_a_block_look_and_width_are_accepted_on_save() -> None:
    """The two reader keys are schema 3, so a save must not refuse them."""
    validate_layout(_layout(look="row", width="half"))


def test_automatic_is_accepted_for_both_keys() -> None:
    validate_layout(_layout(look="auto", width="auto"))


@pytest.mark.parametrize("look", sorted(LOOKS))
def test_every_look_in_the_catalogue_is_accepted(look: str) -> None:
    """The menu offers what the composer can print, and no more."""
    # A contents block names what it points at, and that key is required
    # (ADR-0045 §2), so it is the one look that carries one.
    extra = {"from": ["latest"]} if look == "contents" else {}
    validate_layout(_layout(look=look, **extra))


@pytest.mark.parametrize("width", sorted(WIDTH_SPANS))
def test_every_width_is_accepted(width: str) -> None:
    validate_layout(_layout(width=width))


@pytest.mark.parametrize(
    ("block", "field"),
    [
        ({"look": "hologram"}, "sections[0].blocks[0].look"),
        ({"width": "enormous"}, "sections[0].blocks[0].width"),
    ],
)
def test_an_unknown_value_is_refused_on_save_naming_its_field(
    block: dict[str, object], field: str
) -> None:
    """A bad key cannot reach a page: it never gets past the save."""
    errors = _errors(_layout(**block))
    assert errors == [{"field": field, "code": "bad_value"}]


def test_a_look_that_is_not_a_name_is_refused() -> None:
    assert _errors(_layout(look=3)) == [
        {"field": "sections[0].blocks[0].look", "code": "type"}
    ]


def test_a_width_that_is_not_a_name_is_refused() -> None:
    assert _errors(_layout(width=["half"])) == [
        {"field": "sections[0].blocks[0].width", "code": "type"}
    ]


def test_a_legacy_block_with_neither_key_still_saves() -> None:
    """Old layouts omit both, and an absent key keeps today's behaviour."""
    validate_layout(DEFAULT_LAYOUT)


# --- What the composer reads ----------------------------------------------


def test_blocks_of_reads_the_reader_keys() -> None:
    section = {
        "key": "listen",
        "title": "Listening",
        "blocks": [{"key": "podcasts", "look": "line", "width": "half"}],
    }
    (block,) = blocks_of(section, 3)
    assert (block.look, block.width) == ("line", "half")


@pytest.mark.parametrize("value", ["hologram", 7, None])
def test_blocks_of_ignores_a_value_it_does_not_know(value: object) -> None:
    """Read stays tolerant: a hand-edited layout prints Automatic, not an error."""
    section = {
        "key": "listen",
        "title": "Listening",
        "blocks": [{"key": "podcasts", "look": value, "width": value}],
    }
    (block,) = blocks_of(section, 3)
    assert (block.look, block.width) == (None, None)


def test_blocks_of_leaves_automatic_alone() -> None:
    section = {"key": "s", "title": "S", "blocks": [{"key": "b", "look": "auto", "width": "auto"}]}
    (block,) = blocks_of(section, 3)
    assert (block.look, block.width) == ("auto", "auto")


# --- Width resolution ------------------------------------------------------


def test_automatic_width_asks_for_nothing() -> None:
    """Automatic is the composer's; it must not pin a span."""
    assert resolve_width(None, look="story").span is None
    assert resolve_width("auto", look="story").span is None


@pytest.mark.parametrize(("width", "span"), [("narrow", 4), ("half", 6), ("wide", 8), ("full", 12)])
def test_each_width_names_its_span(width: str, span: int) -> None:
    assert resolve_width(width, look="tile") == WidthResolution(width=width, span=span)


def test_an_unknown_width_prints_automatic() -> None:
    """Read is tolerant: an old or hand-written value is Automatic."""
    assert resolve_width("colossal", look="story").span is None


def test_a_lead_is_never_narrow() -> None:
    """A story needs span 6, so the nearest legal width wins and says `role`."""
    assert resolve_width("narrow", look="story", style="lead") == WidthResolution(
        width="narrow", span=6, because="role"
    )


def test_a_brief_is_never_full() -> None:
    """A rail is something beside a story, so it keeps its four columns."""
    assert resolve_width("full", look="brief", style="brief") == WidthResolution(
        width="full", span=4, because="role"
    )


def test_a_width_the_look_cannot_hold_narrows_to_the_look() -> None:
    """Narrow under a story is a look rule, not a role rule: say which."""
    assert resolve_width("narrow", look="story") == WidthResolution(
        width="narrow", span=6, because="too_narrow"
    )


# --- The solve honours the width ------------------------------------------


def _text(words: int = 20) -> str:
    return " ".join(["word"] * words)


def _item(words: int = 20, item_type: str = "article") -> BlockItem:
    return BlockItem(item_version_id=uuid.uuid4(), text=_text(words), item_type=item_type)


def _solve(*blocks: Block, pages: int | None = 1):  # type: ignore[no-untyped-def]
    return solve(
        sections=[Section(key="front", pages=pages, blocks=blocks)],
        geometry=PageGeometry(),
        type_spec=SPEC,
        masthead=False,
    )


def _spans(plan) -> list[int]:  # type: ignore[no-untyped-def]
    """The column span each block printed at, in block order."""
    return [placement.col_span for placement in plan.placements]


def test_a_half_width_block_prints_in_six_columns() -> None:
    plan = _solve(Block(key="one", items=(_item(),), width="half"))
    assert _spans(plan) == [6]


def test_two_half_width_blocks_share_a_band() -> None:
    """Width is a constraint the composer fills beside, not an empty gap."""
    plan = _solve(
        Block(key="left", items=(_item(),), width="half"),
        Block(key="right", items=(_item(),), width="half"),
    )
    first, second = plan.placements
    assert (first.col_span, second.col_span) == (6, 6)
    assert first.row == second.row


def test_a_wide_block_leaves_four_columns_beside_it() -> None:
    plan = _solve(
        Block(key="wide", items=(_item(),), width="wide"),
        Block(key="narrow", items=(_item(20, "podcast"),), width="narrow"),
    )
    assert _spans(plan) == [8, 4]


def test_a_lead_ignores_a_narrow_width_and_prints_a_story() -> None:
    """A role rule beats a width; the composer does not print a cut-down lead."""
    plan = _solve(Block(key="lead", items=(_item(80),), style="lead", width="narrow"))
    (placement,) = plan.placements
    assert placement.col_span >= 6
    assert placement.display["look"] == "story"


def test_automatic_width_still_uses_the_recipe() -> None:
    """Nothing pinned: the solve picks the arrangement exactly as before."""
    pinned = _solve(Block(key="one", items=(_item(),), width="auto"))
    free = _solve(Block(key="one", items=(_item(),)))
    assert _spans(pinned) == _spans(free)


def test_a_reader_look_reaches_the_printed_block() -> None:
    """The lead is pinned by its role; every other block prints what was chosen."""
    plan = _solve(
        Block(key="lead", items=(_item(80),), style="lead"),
        Block(key="listen", items=(_item(20, "podcast"),), look="line"),
    )
    assert plan.placements[-1].display["look"] == "line"


def test_place_still_takes_an_explicit_pattern() -> None:
    """`place` is the grid mechanics; a width is the solve's business."""
    plan = place(
        sections=[Section(key="front", blocks=(Block(key="one", items=(_item(),), width="full"),))],
        geometry=PageGeometry(),
        type_spec=SPEC,
        spans=[[4]],
        masthead=False,
    )
    assert _spans(plan) == [4]


# --- What a past edition still says (design §11, §18 D3) -------------------


def test_a_role_beat_is_frozen_on_the_placement() -> None:
    """A lead asked for Narrow prints at six and keeps the reason, for T5."""
    plan = _solve(Block(key="lead", items=(_item(80),), style="lead", width="narrow"))
    (placement,) = plan.placements
    assert placement.display["presented_as"] == {
        "look": "story",
        "width": "narrow",
        "span": placement.col_span,
        "width_because": "role",
    }


def test_an_automatic_block_freezes_its_own_facts() -> None:
    """Every placement says how it was presented, so "Why here?" never guesses."""
    plan = _solve(Block(key="one", items=(_item(),)))
    (placement,) = plan.placements
    assert placement.display["presented_as"] == {
        "look": "story",
        "width": "auto",
        "span": placement.col_span,
    }


def test_a_chosen_look_and_width_are_frozen_together() -> None:
    plan = _solve(
        Block(key="lead", items=(_item(80),), style="lead"),
        Block(key="listen", items=(_item(20, "podcast"),), look="line", width="half"),
    )
    presented = plan.placements[-1].display["presented_as"]
    assert presented == {"look": "line", "width": "half", "span": 6}


def test_a_saved_layout_reaches_the_printed_span() -> None:
    """The whole path: layout dict → blocks → solve → the columns it prints at.

    This is what "change a block, recompose, see the change" means without a
    database: the composer reads the same two keys the editor saves.
    """
    section = {
        "key": "listen",
        "title": "Listening",
        "blocks": [
            {"key": "podcasts", "selection": {"types": ["podcast"]}, "look": "row", "width": "half"}
        ],
    }
    specs = blocks_of(section, 3)
    blocks = tuple(
        Block(
            key=spec.key,
            items=(_item(20, "podcast"),),
            style=spec.style,
            look=spec.look,
            width=spec.width,
        )
        for spec in specs
    )
    # A second section, so the listening block is not the paper's implicit lead:
    # a lead is pinned to a story whatever the reader chose.
    lead = Section(
        key="front", pages=1, blocks=(Block(key="lead", items=(_item(80),), style="lead"),)
    )
    plan = solve(
        sections=[lead, Section(key="listen", pages=1, blocks=blocks)],
        geometry=PageGeometry(),
        type_spec=SPEC,
        masthead=False,
    )
    (placement,) = [one for one in plan.placements if one.section_key == "listen"]
    assert placement.display["look"] == "row"
    assert placement.col_span == 6
