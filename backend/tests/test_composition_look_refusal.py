"""TASK-DK0266: a refusal names the candidate it refused, and who was checked.

`look.unmet` used to say `{look, missing, has}` with `look` naming one candidate and `missing`
another, so a reviewer could not tell which decision the record was taken under, and a block-level
intersection was reported as each placement's own lack. These tests hold the three adversarial
shapes: all needs met (nothing refused), one field short (refused, naming it), and a block whose
items disagree (the eligible one still prints, the lacking one is named).
"""

from __future__ import annotations

import uuid
from typing import Any, cast

from app.composition.arrange import Block, resolve_block
from app.composition.capability import fields_of, look_fields
from app.composition.looks import LOOKS, resolve_look
from app.composition.measure import BlockItem


def _tile_item(*, title: str | None, art: bool) -> BlockItem:
    return BlockItem(
        item_version_id=uuid.uuid4(),
        text="A photo essay",
        title=title,
        item_type="photo",
        image_url="https://i.example/one.jpg" if art else None,
    )


def _refused(*items: BlockItem, look: str = "tile", span: int = 12) -> dict[str, Any] | None:
    """The refusal the walk would freeze, asked at the capability check itself."""
    one_unit = look in LOOKS and LOOKS[look].one_unit
    resolution = resolve_look(
        span,
        [row.item_type for row in items],
        look=look,
        fields=look_fields(items, one_unit=one_unit),
    )
    return cast(dict[str, Any] | None, resolution.refusal)


def _tile_item(*, title: str | None, art: bool) -> BlockItem:
    return BlockItem(
        item_version_id=uuid.uuid4(),
        text="A photo essay",
        title=title,
        item_type="photo",
        image_url="https://i.example/one.jpg" if art else None,
    )


def _refused(*items: BlockItem, look: str = "tile", span: int = 12) -> dict[str, Any] | None:
    """The refusal the walk would freeze, asked at the capability check itself."""
    resolution = resolve_look(
        span,
        [row.item_type for row in items],
        look=look,
        fields=look_fields(items, one_unit=look in LOOKS and LOOKS[look].one_unit),
    )
    return cast(dict[str, Any] | None, resolution.refusal)


def test_a_look_whose_needs_are_all_met_is_allowed_and_says_nothing() -> None:
    """Adversarial: the eligible look prints, and no refusal is invented for it."""
    assert _refused(_tile_item(title="A photo", art=True)) is None, "nothing was refused"


def test_a_look_missing_one_field_is_refused_naming_that_field() -> None:
    """Adversarial: one field short, and the refusal names it - this candidate, and what it had."""
    refused = cast(dict[str, Any], _refused(_tile_item(title="A photo", art=False)))["params"]

    assert refused["requested"] == "tile" and refused["look"] == "tile"
    assert refused["missing"] == ["art"], "the field it lacked is named"
    assert "title" in refused["has"], "and what it had, so the record is checkable"


def test_a_tile_without_a_title_is_refused_because_a_cell_needs_a_caption() -> None:
    """ADR-0078 §1: `title` is part of what a tile needs, so the block narrows to a row."""
    fields = look_fields((_tile_item(title="", art=True),), one_unit=True)
    resolution = resolve_look(12, ["photo"], look="tile", fields=fields)

    assert resolution.look != "tile", "a tile with no title is not a tile"
    assert resolution.missing == ("title",), f"the title is what it lacked: {resolution}"


def test_a_block_level_refusal_names_the_item_that_took_the_look() -> None:
    """A grid draws one unit, so one artless item refuses the block — and that item is named."""
    good = _tile_item(title="A photo", art=True)
    bad = _tile_item(title="No picture", art=False)
    block = Block(key="grid", items=(good, bad), look="tile")
    resolved, runs = resolve_block(block, 12, style=None)

    refusal = cast(dict[str, Any], resolved.refusal)["params"]
    assert refusal["requested"] == "tile" and refusal["look"] == "tile"
    assert refusal["missing"] == ["art"], "the field the block went without"
    assert refusal["subject"] == {
        "scope": "block",
        "block": "grid",
        "item": str(bad.item_version_id),
    }, refusal["subject"]
    assert [row.items for row in runs] == [(good, bad)], "a one-unit look prints the block whole"


def test_a_stacked_block_with_one_eligible_item_still_prints_it() -> None:
    """Adversarial: a refusal must not take the block, and the eligible item keeps its run."""
    with_body = BlockItem(
        item_version_id=uuid.uuid4(),
        text="A story",
        title="A story",
        item_type="article",
        blocks=("A paragraph of the story.",),
    )
    no_body = BlockItem(
        item_version_id=uuid.uuid4(), text="", title="A headline", item_type="article"
    )
    resolved, runs = resolve_block(
        Block(key="mixed", items=(with_body, no_body), look="story"), 12, style=None
    )

    assert resolved.look != "story" or resolved.because is None, "the eligible item still prints"
    assert [row.items for row in runs] == [(with_body,), (no_body,)], "both items have a run"
    own = [
        resolve_look(12, [row.item_type], look="story", fields=fields_of(row)).refusal
        for row in (with_body, no_body)
    ]
    assert own[0] is None, "the item with a body is not accused"
    assert own[1] is not None, "the item without one is named where it refused"
