"""The triple a block prints as when the layout names nothing (ADR-0076; Q49, Q50).

A person writes `{key, style, max}`: which slots, in what order, and what each
slot holds. The look, the width and the height are the composer's, and
`composition.block_defaults` states them once. These tests hold that statement
to the composer, because a default that disagrees with the composer would show a
reader a look, a width or a height the paper does not print — the surface would
promise one thing and the page do another.

The fixtures are read from their sources, not restated here: every block a
fixture layout writes in `backend/tests`, and every kind the slice fixtures name
in `scripts/slice/fixtures/`. A copy of those layouts in this file would drift
from the ones the suite composes, and a hard-coded expectation would then agree
with the copy instead of with the composer.
"""

from __future__ import annotations

import ast
import json
import uuid
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any, cast

import pytest

from app.composition.block_defaults import block_defaults
from app.composition.capability import look_fields
from app.composition.heights import AUTOMATIC_HEIGHT, HEIGHTS, height_rows
from app.composition.layout import (
    Block,
    BlockItem,
    PageGeometry,
    Section,
    blocks_of,
    solve,
)
from app.composition.looks import DEFAULT_LOOKS, LOOKS, resolve_look
from app.composition.measure import BLOCK_STYLES, PANEL_MEDIA
from app.composition.typography import TypeSpec
from app.composition.widths import AUTOMATIC, WIDEST, WIDTHS, resolve_width
from app.core.papers import DEFAULT_LAYOUT
from app.services.layouts import InvalidLayoutError, validate_layout, without_legacy_feed_keys

SPEC = TypeSpec()

TESTS = Path(__file__).parent
SLICE_FIXTURES = TESTS.parent.parent / "scripts" / "slice" / "fixtures"

#: The block keys a person does not have to write (Q49).
DERIVED_KEYS = ("look", "width", "height")

#: The style keys a fixture block may write. `style` is authored, not derived.
STYLE_KEY = "style"


# --- The fixtures, read from their sources ---------------------------------


def _is_layout(node: ast.Dict) -> bool:
    """Whether a dict literal is a layout: it declares a schema and sections."""
    keys = {key.value for key in node.keys if isinstance(key, ast.Constant)}
    return "schema" in keys and "sections" in keys


def _written(block: ast.Dict) -> dict[str, str]:
    """The keys of one fixture block that are literal strings, and their values."""
    written: dict[str, str] = {}
    for key, value in zip(block.keys, block.values, strict=True):
        if not (isinstance(key, ast.Constant) and isinstance(key.value, str)):
            continue
        if not (isinstance(value, ast.Constant) and isinstance(value.value, str)):
            continue
        if key.value in (*DERIVED_KEYS, STYLE_KEY):
            written[key.value] = value.value
    return written


def _blocks_in(layout: ast.Dict) -> list[dict[str, str]]:
    """Every block of a layout literal, as the keys it writes."""
    found: list[dict[str, str]] = []
    for key, value in zip(layout.keys, layout.values, strict=True):
        if not (isinstance(key, ast.Constant) and key.value == "sections"):
            continue
        if not isinstance(value, ast.List):
            continue
        for section in value.elts:
            if not isinstance(section, ast.Dict):
                continue
            for inner_key, inner_value in zip(section.keys, section.values, strict=True):
                if not (isinstance(inner_key, ast.Constant) and inner_key.value == "blocks"):
                    continue
                if not isinstance(inner_value, ast.List):
                    continue
                for block in inner_value.elts:
                    if isinstance(block, ast.Dict):
                        found.append(_written(block))
    return found


def _fixture_blocks() -> tuple[dict[str, str], ...]:
    """Every block the suite's fixture layouts write, in the order they are read."""
    found: list[dict[str, str]] = []
    for path in sorted(TESTS.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict) and _is_layout(node):
                found.extend(_blocks_in(node))
    return tuple(found)


def _without_repeats(blocks: Sequence[dict[str, str]]) -> tuple[dict[str, str], ...]:
    """Each distinct block shape once: the sweep is over shapes, not copies."""
    unique: list[dict[str, str]] = []
    for block in blocks:
        if block not in unique:
            unique.append(block)
    return tuple(unique)


def _kinds_named(node: object, found: set[str]) -> None:
    """Collect every `kind` the fixture JSON names, item or body block."""
    if isinstance(node, dict):
        kind = node.get("kind")
        if isinstance(kind, str):
            found.add(kind)
        for value in node.values():
            _kinds_named(value, found)
    elif isinstance(node, list):
        for value in node:
            _kinds_named(value, found)


def _fixture_kinds() -> tuple[str, ...]:
    """Every item kind the fixtures name, plus the catalogue and one unknown.

    `lost-paragraphs.json` names body-block kinds (`paragraph`, `image`) as well
    as the item `kind`s, and an unknown type is what a plugin type gets, so both
    are worth resolving: they exercise the brief fallback.
    """
    found: set[str] = set()
    for path in sorted(SLICE_FIXTURES.rglob("*.json")):
        _kinds_named(json.loads(path.read_text(encoding="utf-8")), found)
    return tuple(sorted(found | set(DEFAULT_LOOKS) | {"a-kind-no-registry-names"}))


WRITTEN_BLOCKS = _fixture_blocks()
FIXTURE_BLOCKS = _without_repeats(WRITTEN_BLOCKS)
FIXTURE_KINDS = _fixture_kinds()


def _sweep(blocks: Iterable[dict[str, str]]) -> Iterable[tuple[str | None, str, str | None]]:
    """Each fixture block's style, every fixture kind and each panel media."""
    for block in blocks:
        style = block.get(STYLE_KEY)
        for kind in FIXTURE_KINDS:
            yield style, kind, None
            for media in sorted(PANEL_MEDIA):
                yield style, kind, media


# --- The derivation agrees with the composer -------------------------------


def test_the_fixtures_are_read_at_all() -> None:
    """A proof that reads nothing passes for the wrong reason, so say the counts."""
    assert len(WRITTEN_BLOCKS) >= 20
    assert len(FIXTURE_BLOCKS) >= 5
    assert len(FIXTURE_KINDS) >= len(DEFAULT_LOOKS)
    # The Q49 shape is in the fixtures: a block that writes its style alone.
    assert sum(1 for block in FIXTURE_BLOCKS if not any(k in block for k in DERIVED_KEYS))


def test_the_derived_look_is_the_look_the_composer_resolves_with_room() -> None:
    """Every fixture block, at the widest span: the derivation is the composer's.

    The expectation is computed by the composer's own resolution for an absent
    look, not written down here, so a change to the type table moves both sides.
    """
    checked = 0
    for style, kind, media in _sweep(FIXTURE_BLOCKS):
        derived = block_defaults(style=style, item_types=[kind], media=media)
        silent = resolve_look(WIDEST, [kind], style=style, media=media)
        assert derived.look == silent.look, (style, kind, media)
        checked += 1
    assert checked


def test_writing_the_derived_look_prints_the_same_look_at_every_span() -> None:
    """The default is the look with room; narrowing is the page's, not the table's.

    The sweep starts at the look's own minimum span, because below it two
    different statements are being compared: a block that names no look is
    pinned by its role (a lead prints a story even in four columns, rule 3 of
    `looks.resolve_look`), while a block that names one lets the span narrow it.
    That is a difference between *silence* and *a choice*, which is why the
    derivation is never written back into a layout.
    """
    for block in FIXTURE_BLOCKS:
        if block.get("look") is not None:
            # An authored look is the reader's statement, not a default.
            continue
        style = block.get(STYLE_KEY)
        for kind in FIXTURE_KINDS:
            for media in (None, *sorted(PANEL_MEDIA)):
                derived = block_defaults(style=style, item_types=[kind], media=media)
                floor = LOOKS[derived.look].min_span
                for span in range(floor, WIDEST + 1):
                    silent = resolve_look(span, [kind], style=style, media=media)
                    written = resolve_look(
                        span, [kind], look=derived.look, style=style, media=media
                    )
                    assert written.look == silent.look, (style, kind, media, span)


def test_every_derived_name_is_one_the_save_path_accepts() -> None:
    """A default the validator would refuse is a default no surface may offer."""
    for style, kind, media in _sweep(FIXTURE_BLOCKS):
        derived = block_defaults(style=style, item_types=[kind], media=media)
        assert derived.look in LOOKS
        assert derived.width in WIDTHS
        assert derived.height in HEIGHTS


def test_the_derived_width_and_height_leave_the_page_to_the_composer() -> None:
    """Width and height are Automatic: a pin would overrule the arrangement.

    `arrange.honours_roles` reads any pinned width as the reader overruling the
    lead-and-rail promise, so a width derived from a style would not be a
    default — it would be a layout decision taken by the derivation.
    """
    for style in (None, *sorted(BLOCK_STYLES)):
        derived = block_defaults(style=style, item_types=["article"])
        assert (derived.width, derived.height) == (AUTOMATIC, AUTOMATIC_HEIGHT)


def test_the_derived_width_and_height_are_the_absent_keys_the_composer_reads() -> None:
    """Every fixture block: the derived width and height resolve as absence does.

    A width that asks for nothing and a height that asks for no share are what
    the composer already reads when the layout is silent, so the derived names
    must resolve to the same span and the same rows — not merely be legal names.
    """
    for style, kind, media in _sweep(FIXTURE_BLOCKS):
        derived = block_defaults(style=style, item_types=[kind], media=media)
        look = resolve_look(WIDEST, [kind], style=style, media=media).look
        assert resolve_width(derived.width, look=look, style=style) == resolve_width(
            None, look=look, style=style
        )
        for rows_per_page in (1, 40, 137):
            assert height_rows(derived.height, rows_per_page) == height_rows(None, rows_per_page)


# --- Nothing a reader sees changes ----------------------------------------


def _item(kind: str) -> BlockItem:
    return BlockItem(
        item_version_id=uuid.uuid4(),
        text=" ".join(["word"] * 24),
        title="A headline the walk can measure",
        item_type=kind,
    )


def _solve(*blocks: Block):  # type: ignore[no-untyped-def]
    """A paper whose first block is a lead, so the block under test is not the lead.

    The walk makes the paper's opening block a lead whatever its style (ADR-0017);
    that is a fact about the paper, not about the block's defaults.
    """
    opening = Block(key="opening", items=(_item("article"),), style="lead")
    return solve(
        sections=[Section(key="front", pages=None, blocks=(opening, *blocks))],
        geometry=PageGeometry(),
        type_spec=SPEC,
        masthead=False,
    )


def _visible(plan) -> list[tuple[object, ...]]:  # type: ignore[no-untyped-def]
    """What a reader can tell apart: where each block printed and how it looked.

    The record of *why* a look moved is left out on purpose. A reader who wrote
    the derived look chose it, so the composer records no adjustment; a reader
    who wrote nothing gets the reason the look narrowed. That difference is the
    composer telling the truth about two different statements, and it is why the
    derivation is never written back.
    """
    return [
        (
            placement.section_key,
            placement.block_key,
            placement.page,
            placement.row,
            placement.col,
            placement.row_span,
            placement.col_span,
            placement.display["look"],
            placement.display["presented_as"]["look"],
            placement.display["presented_as"]["width"],
        )
        for placement in plan.placements
    ]


def test_writing_the_derived_triple_prints_the_same_page() -> None:
    """The whole path, both ways: a block with no triple and one with the derived triple."""
    compared = 0
    for style in (None, *sorted(BLOCK_STYLES)):
        for kind in FIXTURE_KINDS:
            silent = _solve(Block(key="one", items=(_item(kind),), style=style))
            derived = block_defaults(style=style, item_types=[kind])
            written = _solve(
                Block(
                    key="one",
                    items=(_item(kind),),
                    style=style,
                    look=derived.look,
                    width=derived.width,
                    height=derived.height,
                )
            )
            assert _visible(silent) == _visible(written), (style, kind)
            compared += 1
    assert compared


def _narrowings(look: str) -> tuple[str, ...]:
    """A look and everything it narrows to, in order (story, brief, line)."""
    chain: list[str] = []
    name: str | None = look
    while name is not None and name not in chain:
        chain.append(name)
        entry = LOOKS.get(name)
        name = entry.narrower if entry is not None else None
    return tuple(chain)


def test_the_look_the_paper_prints_is_the_derived_look_or_a_narrowing_of_it() -> None:
    """The output, not the plan: the page prints the default, narrower only for room.

    This is the claim a settings surface makes when it shows a default: read the
    block, compose it, and the look on the page is the one the surface named — or
    the look that one narrows to because the page gave the block fewer columns.
    """
    compared = 0
    for block in FIXTURE_BLOCKS:
        style = block.get(STYLE_KEY)
        if block.get("look") is not None:
            continue
        for kind in FIXTURE_KINDS:
            items = (_item(kind),)
            # The surface is given the block's own fields, so the default it
            # names is one the material can carry: the same one the page prints.
            derived = block_defaults(
                style=style, item_types=[kind], fields=look_fields(items, one_unit=True)
            )
            plan = _solve(Block(key="one", items=items, style=style))
            (placement,) = [one for one in plan.placements if one.block_key == "one"]
            display = cast(dict[str, Any], placement.display)
            printed = cast(dict[str, str], display["presented_as"])["look"]
            assert printed in _narrowings(derived.look), (style, kind, placement.col_span)
            if placement.col_span >= LOOKS[derived.look].min_span:
                assert printed == derived.look, (style, kind, placement.col_span)
            compared += 1
    assert compared


# --- The save path stores what a person wrote, and nothing else ------------


def _minimal_layout(blocks: Sequence[dict[str, Any]]) -> dict[str, Any]:
    return {
        "schema": 3,
        "name": "Front page",
        "sections": [{"key": "front", "title": "Front Page", "blocks": list(blocks)}],
    }


def test_a_block_written_with_its_style_alone_saves_and_is_stored_as_written() -> None:
    """Q49: `{key, style, max}` is valid, and the save adds no derived key.

    The derivation is a default for the composer and the surface to read. If the
    save wrote it into the layout, every paper would freeze today's default and
    a look narrowed by the page would print as a reader's choice tomorrow.
    """
    written = [{"key": "lead", "style": "lead", "max": 1}, {"key": "rail", "style": "brief"}]
    layout = _minimal_layout(written)
    validate_layout(layout)
    stored = without_legacy_feed_keys(layout)
    assert stored["sections"][0]["blocks"] == written  # type: ignore[index]
    for block, spec in zip(written, blocks_of(stored["sections"][0], 3), strict=True):  # type: ignore[index]
        assert block["key"] == spec.key
        assert (spec.look, spec.width, spec.height) == (None, None, None)


def test_the_default_preset_is_a_layout_a_person_would_write() -> None:
    """The paper a new reader gets is the shape Q49 describes."""
    validate_layout(DEFAULT_LAYOUT)
    for section in DEFAULT_LAYOUT["sections"]:
        for block in section.get("blocks", []):
            assert not any(key in block for key in DERIVED_KEYS)


def test_an_explicit_value_wins_over_the_derivation() -> None:
    """Advanced stays advanced: a saved width is kept, and the page prints it."""
    saved = {"key": "rail", "style": "brief", "look": "line", "width": "wide", "height": "half"}
    layout = _minimal_layout([saved])
    validate_layout(layout)
    (spec,) = blocks_of(layout["sections"][0], 3)  # type: ignore[index]
    assert (spec.look, spec.width, spec.height) == ("line", "wide", "half")

    derived = block_defaults(style="brief")
    assert derived.look != spec.look
    plan = _solve(
        Block(
            key=spec.key,
            items=(_item("article"),),
            style=spec.style,
            look=spec.look,
            width=spec.width,
            height=spec.height,
        )
    )
    (placement,) = [one for one in plan.placements if one.block_key == spec.key]
    # The saved intent is kept, and the composer decides the page around it: a
    # rail is never four-and-a-half columns, so the width prints at the rail's
    # span and the record says the role moved it (Q50 rule 2).
    assert placement.display["presented_as"] == {
        "look": "line",
        "width": "wide",
        "span": 4,
        "width_because": "role",
    }


def test_a_present_but_unknown_value_is_still_refused() -> None:
    """Simpler is not looser: absent is derived, unknown is a bad value."""
    for key in DERIVED_KEYS:
        layout = _minimal_layout([{"key": "lead", "style": "lead", key: "newsprint"}])
        with pytest.raises(InvalidLayoutError) as caught:
            validate_layout(layout)
        assert caught.value.errors == [
            {"field": f"sections[0].blocks[0].{key}", "code": "bad_value"}
        ]
