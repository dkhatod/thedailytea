"""Two style values that used to fail silently are refused, or stated (G26).

A block's own text that takes a type role the page's furniture owns loses its words: the
reader resolves `"style": "folio"` to the folio role, and the folio pass rewrites the page
number over them (`flow/folios.py`). A `rule` whose `tone` is not one of the seven the reader
draws comes out in ink instead, and nobody is told (`frontend/src/lib/curated/page-plan.ts`
`RULE_TONES`).

Both are checked from the style itself, once, so a designer reads a block's name rather than a
blank: under tests and dev the style is refused (ADR-0117), and in the nightly the paper prints
with the block and the value stated as a finding.

Red at the base: neither value was checked anywhere, so a block's words vanished and a rule
drew a colour no row named.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

from app.curated.contracts.block_language import Block
from app.curated.contracts.block_rows import (
    FURNITURE_IN_A_BLOCK,
    RULE_TONES,
    UNKNOWN_RULE_TONE,
    check,
)
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.style import Style
from app.curated.editor.edition_plan import make_plan
from app.curated.flow.placement_errors import FlowError
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edition, facts


def _style_with(block: str, nodes: list[dict[str, object]]) -> Style:
    """The house style with one block swapped: the data a designer would have written."""
    house = load_style()
    blocks = dict(house.blocks)
    blocks[block] = Block.model_validate({"needs": ["title"], "primitives": nodes})
    return house.model_copy(update={"blocks": blocks})


def _rule(tone: str) -> list[dict[str, object]]:
    return [{"type": "rule", "tone": tone}]


def test_a_block_s_words_that_take_the_folio_role_are_refused() -> None:
    """`"style": "folio"` on a content block's text: the folio pass would eat the words."""
    style = _style_with(
        "cell-title", [{"type": "text", "style": "folio", "text": "{entry.series}"}]
    )
    found = check(style)
    assert [one.code for one in found] == [FURNITURE_IN_A_BLOCK]
    assert found[0].params["block"] == "cell-title"
    assert found[0].params["role"] == "folio"


def test_a_rule_tone_the_reader_does_not_draw_is_refused() -> None:
    """`"tone": "paper"` draws ink in the reader: the row says one thing and the page another."""
    style = _style_with("cell-title", _rule("paper"))
    found = check(style)
    assert [one.code for one in found] == [UNKNOWN_RULE_TONE]
    assert found[0].params == {"block": "cell-title", "tone": "paper"}


def test_the_seven_rule_tones_are_the_reader_s_own() -> None:
    """One fact, two statements: the loader's list and the reader's must not drift apart."""
    reader = Path(__file__).resolve().parents[2] / "frontend/src/lib/curated/page-plan.ts"
    source = reader.read_text(encoding="utf-8")
    block = re.search(r"const RULE_TONES = new Set<Tone>\(\[(.*?)\]\)", source, re.S)
    assert block is not None, "the reader states no RULE_TONES set"
    reader_tones = tuple(re.findall(r'"([a-z_]+)"', block.group(1)))
    assert reader_tones == RULE_TONES


def test_the_folio_block_itself_may_take_the_folio() -> None:
    """The block named for the role IS the furniture: its own number is not a lost word."""
    house = load_style()
    folio = house.blocks["folio"]
    assert [node for node in _walk(folio.primitives) if node.style == "folio"]
    assert [one for one in check(house) if one.params.get("block") == "folio"] == []


def _walk(nodes: list[Any]) -> list[Any]:
    """Every primitive of a block, depth first: a folio role stands inside a row, not on top."""
    out = []
    for node in nodes:
        out.append(node)
        out.extend(_walk(node.children or []))
    return out


def test_the_house_style_states_values_the_reader_draws() -> None:
    """The shipped style passes its own check: 15 cover rules stated `chalk`, which draws ink."""
    assert check(load_style()) == ()


def test_a_refused_style_raises_under_strict_and_is_stated_in_the_nightly() -> None:
    """ADR-0117: a contradiction raises where it is a bug and is a finding where a paper prints."""
    style = _style_with("cell-title", _rule("paper"))
    items = [facts("i1", title="One", source="src1")]
    plan = make_plan(
        edition(*items, source_desks={"src1": "news"}), cut_rule=HOUSE_RULE, style=style
    )
    by_id = {item.item_id: item for item in items}
    from app.curated.flow.book import compose

    with pytest.raises(FlowError) as refused:
        compose(style=style, plan=plan, facts=by_id)
    assert "cell-title" in str(refused.value)

    paper = compose(style=style, plan=plan, facts=by_id, strict=False)
    assert UNKNOWN_RULE_TONE in [one.code for one in paper.findings]


def test_the_check_reads_the_data_so_a_row_change_changes_the_answer() -> None:
    """The parameter: change only the style's data and the outcome changes, with no code."""
    assert check(_style_with("cell-title", _rule("paper"))) != ()
    assert check(_style_with("cell-title", _rule("head"))) == ()
