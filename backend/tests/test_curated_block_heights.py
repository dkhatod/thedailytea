"""The per-block height table: the block renderer against what the browser actually drew.

`block-heights-static.json` was measured in Chromium from `edition.html` on the static cuts
(TASK-DK0370a): for every block `flow.js` drew, its kind, its item, the width it was drawn
at and its height. This test renders the same block from the style's data and asks for the
same height, within a pixel.

It is the block-by-block half of step 2's proof. The page-by-page half is
`test_curated_parity.py`. Kinds the port cannot print yet are marked strict-xfail with what
they wait on, so the list of what is unproved is in the test, not in a report.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from app.curated.contracts.facts import ItemFacts
from app.curated.flow.blocks import BlockContext, height_of, render
from app.curated.flow.errors import FlowError
from app.curated.flow.pieces import length_label
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut
from tests.curated_fixture import EDITIONS, load_editions, load_facts

TABLE = (
    Path(__file__).parent.parent.parent
    / "docs"
    / "mockups"
    / "curated-edition"
    / "block-heights-static.json"
)

#: How many blocks of each kind draw one line more or fewer than the browser (see below).
#: The count is recorded, not tolerated: a change in it fails this test.
DRIFT = {"quote": 4}

#: Kinds this test compares, and the style block each one is.
COVERED = {"line": None, "heading": None, "quote": None, "head": None}

#: Kinds that wait on data or code another part of step 2 lands, and what they wait on.
PENDING = {
    "note": "the note's sentence needs the editorial plan's reasons (sections.py)",
    "pairing": "the pairing block's rows need pieces.py (lane A)",
    "rundown-row": "the row's two-line layout needs pieces.py (lane A)",
    "notice-cell": "the notice card's nested row and notes need pieces.py (lane A)",
    "notice-wide": "the wide notice's picture-and-words grid is not in the block data yet",
    "picture": "a picture's height is its width times its aspect, not a block",
}


@cache
def table() -> dict[str, list[dict[str, Any]]]:
    return json.loads(TABLE.read_text())["editions"]


@cache
def cuts() -> dict[str, Cut]:
    style = load_style()
    return {font.metrics_id: load_cut(font.metrics_id) for font in style.fonts.values()}


def _records(kind: str) -> list[dict[str, Any]]:
    """Every record of one kind, except the lead opener's head (it carries a note rail)."""
    return [
        {**record, "edition": edition}
        for edition, records in sorted(table().items())
        for record in records
        if record["kind"] == kind and _compared(record)
    ]


def _compared(record: dict[str, Any]) -> bool:
    """A head is compared only when it is an article's own head (page kit §5 "opener").

    The lead opener's head carries a note rail, and the rundown's head is page furniture:
    both are their own blocks, and neither is in this test yet.
    """
    if record["kind"] != "head":
        return True
    return "sp-head" in record["classes"]


def _item_by_title(record: dict[str, Any], facts: Any) -> ItemFacts:
    """The item a head prints, from the title its text starts with (a page may hold two)."""
    matches = [item for item in facts.values() if record["text"].startswith(item.title)]
    assert len(matches) == 1, f"{record['text']!r} names {[m.item_id for m in matches]}"
    return matches[0]


def _item(edition: str, short: str, facts: Any) -> ItemFacts:
    """The fact whose id the mockup's short id names, in this edition's own item ids."""
    plan = next(p for p in load_editions() if p.edition_id == EDITIONS[edition])
    named = {
        *plan.order,
        *plan.coming_up,
        *(item for pairing in plan.pairings for item in pairing.item_ids),
        *(item for group in plan.rundown for item in group.item_ids),
    }
    matches = [item for item in named if item == short or item.endswith("-" + short)]
    assert len(matches) == 1, f"{edition}: `{short}` names {matches}"
    return facts[matches[0]]


@pytest.mark.parametrize(
    "kind",
    [
        "line",
        "heading",
        "quote",
        "head",
        *(
            pytest.param(kind, marks=pytest.mark.xfail(strict=True, reason=why))
            for kind, why in PENDING.items()
        ),
    ],
)
def test_the_rendered_block_is_the_height_the_browser_drew(kind: str) -> None:
    """One block, one height: the port's part heights are the browser's drawn boxes."""
    records = _records(kind)
    assert records, f"no {kind} in the height table"
    style = load_style()
    facts = load_facts()
    wrong, drift = [], []
    for record in records:
        drawn = record["h"]
        if kind == "line":
            # A line is one line: the row the flow breaks a paragraph into, at its own lead.
            rendered = line_px = style.types["body"].line_px
        else:
            parts = _parts(style, kind, record, facts)
            rendered = height_of(parts)
            line_px = max(part.line_px for part in parts)
        where = f"{record['edition']} p{record['page']} {record['item']}@{record['w']}"
        if rendered == drawn:
            continue
        if line_px and abs(rendered - drawn) == line_px:
            # One line more or fewer: the cut's optical size, not the block's geometry. The
            # 44 cut measures 2.7 % narrow at 21 px where the mockup drew the variable face
            # at opsz 21 (evidence/dk0370/font-cuts.md §3), which is a page-plan difference
            # and an explained one - never a box that is the wrong shape.
            drift.append(where)
            continue
        wrong.append(f"{where} {rendered} != {drawn}")
    assert not wrong, f"{len(wrong)} of {len(records)} {kind} blocks differ: {wrong[:4]}"
    assert len(drift) == DRIFT.get(kind, 0), (
        f"{kind}: {len(drift)} blocks drift by a line, expected {DRIFT.get(kind, 0)}: {drift}"
    )


def _parts(style: Any, kind: str, record: dict[str, Any], facts: dict[str, ItemFacts]) -> Any:
    """The port's height for the block this record measured."""
    item = (
        _item_by_title(record, facts)
        if kind == "head"
        else _item(record["edition"], record["item"] or "", facts)
    )
    if kind == "head":
        block = "article-head"
        ctx = BlockContext(values=_item_words(style, item), item=item)
    else:
        block = style.body_blocks[kind]
        body = item.body[record["block_index"]]
        ctx = BlockContext(values={"block.text": body.text, "block.by": body.by or ""}, item=item)
    return render(style, block, ctx, record["w"], cuts())


def _item_words(style: Any, item: ItemFacts) -> dict[str, str]:
    """The slots an item's head names, from the style's own words (page kit §4)."""
    return {
        "item.title": item.title,
        "item.creator": item.creator.name,
        "item.length": length_label(style, item),
        "item.deck": item.deck or "",
        "item.series": item.series or "",
        "item.when": "",
    }


def test_the_height_table_covers_the_seven_editions() -> None:
    """The oracle is the browser's record of every edition, not a hand-written sample."""
    assert sorted(table()) == [
        "heavy",
        "morning",
        "nopix",
        "quiet",
        "reading",
        "watching",
        "weekend",
    ]
    assert sum(len(records) for records in table().values()) > 200


def test_a_slot_nothing_filled_is_refused() -> None:
    """A block that prints `{typo}` must fail loudly, not print a hole."""
    style = load_style()
    with pytest.raises(FlowError, match="slot nothing filled"):
        render(style, "article-head", BlockContext(values={"item.typo": "x"}), 646, cuts())
