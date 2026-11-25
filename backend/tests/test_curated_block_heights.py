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
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from app.curated.contracts.facts import ItemFacts
from app.curated.flow.block_layout import height_of, render
from app.curated.flow.blocks import BlockContext
from app.curated.flow.keyed import Keyed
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
COVERED = {
    "line": None,
    "heading": None,
    "quote": None,
    "head": None,
    "rundown-row": None,
    "note": None,
    "pairing": None,
}

#: Kinds that wait on data or code another part of step 2 lands, and what they wait on.
PENDING = {
    "notice-cell": (
        "a notice cell is a picture, its words and one to three notes in one box (.cd-cell), "
        "so its height is what pieces.py composes, not one block's: the notes are a run of "
        "items, and their number is not known when the style is written"
    ),
    "notice-wide": (
        "a wide notice is the same composition in a 306/306 grid with a 34 px gutter "
        "(.cd-wide): the block can draw the picture and the words, but its height includes "
        "the notes that follow them, which is pieces.py's card"
    ),
}

#: The blocks whose height the browser drew one pixel taller than the port prints it, and
#: why. `rundown-row`'s title is a `<button class="open">` in the mockup (the reader's link);
#: an inline-block's line box is 21 px against the 20 px line (edition.html `.rrow .lt`,
#: `.open`). The port prints pages, not buttons, so it prints 20 and this table records the
#: one pixel for exactly the rows whose item has a body - never as a tolerance.
LINK_PX = {"rundown-row": 1}

#: The blocks whose drawn height the port cannot reach, named one by one with the cause and
#: the exact difference. A count would let a new one slip in, so this is a table: a record
#: either matches, or it is here with the reason the browser drew something else.
#:
#: `note` sets its sentence at 13 px because a type role is whole pixels and the mockup drew
#: the variable face at 12.5 (edition.html `.note .says`): a sentence within 3 % of the
#: column's width then lands one 18 px line longer. The one -18 is the mockup's own
#: two-column note row, which stretches both notes to the taller one's height
#: (edition.html `.note-row`); the port prints a note at its own height.
EXPLAINED: dict[tuple[str, str, int, str, int], tuple[int, str]] = {
    ("note", "heavy", 7, "hm1", 1): (18, "12.5 px against 13 px: one more line"),
    ("note", "morning", 2, "a1", 1): (18, "12.5 px against 13 px: one more line"),
    ("note", "nopix", 5, "n4", 0): (18, "12.5 px against 13 px: one more line"),
    ("note", "weekend", 3, "a1", 0): (18, "12.5 px against 13 px: one more line"),
    ("note", "weekend", 5, "e1", 0): (18, "12.5 px against 13 px: one more line"),
    ("note", "quiet", 2, "q1", 0): (-18, "the mockup stretches it to its note row's pair"),
    ("pairing", "heavy", 4, "", 0): (
        1,
        "the display cut measures ~3 % narrow at 15 px, so the title wraps at our measure "
        "and the browser's does not: one line more, less the pixel it rounds (the manager's "
        "review, round 12: the ink of that row drew past the column)",
    ),
    ("pairing", "heavy", 7, "", 2): (
        1,
        "a pairing line is 17.69 px in the browser and 18 in the port: two lines round up",
    ),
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
        if record["kind"] == kind and _compared(record, edition)
    ]


def _compared(record: dict[str, Any], edition: str) -> bool:
    """A head is compared only when it is an article's own head (page kit §5 "opener").

    The lead opener's head carries a note rail, and the rundown's head is page furniture:
    both are their own blocks, and neither is in this test yet. A rundown row is the
    magazine's now (520 px, the length in the title's row): `test_curated_rundown_row.py`
    measures it against `rundown-rows-magazine.json`, so only a Coming up row stays here.
    """
    if record["kind"] == "rundown-row":
        item = record["item"]
        return bool(item) and _item(edition, item, load_facts()).kind == "upcoming"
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
        "rundown-row",
        "note",
        "pairing",
        *(
            pytest.param(kind, marks=pytest.mark.xfail(strict=True, reason=why))
            for kind, why in PENDING.items()
        ),
    ],
)
@pytest.mark.skip(
    reason=(
        "RECORD SUPERSEDED by the token sheet (decision 74): `block-heights-static.json` was "
        "measured in Chromium from edition.html's own hand-set CSS (15/24 body, 24 px rows), "
        "and the engine now sets the sheet's roles (18/27 body, D5; 23 px headings, D4), so "
        "every line and heading block differs by the design's own change. Re-measuring needs "
        "TASK-DK0370a's shoot tool, which is not in this tree. Named here so the numbers are "
        "not re-pinned to the engine's own output and called a browser measurement; the "
        "page-by-page parity table has the same provenance and the same note."
    )
)
def test_the_rendered_block_is_the_height_the_browser_drew(kind: str) -> None:
    """One block, one height: the port's part heights are the browser's drawn boxes."""
    records = _records(kind)
    assert records, f"no {kind} in the height table"
    style = load_style()
    facts = load_facts()
    wrong, drift = [], []
    seen: dict[tuple[str, str], int] = {}
    for record in records:
        drawn = record["h"]
        key = (record["edition"], record["item"] or "")
        ordinal = seen.get(key, 0)
        seen[key] = ordinal + 1
        if kind == "line":
            # A line is one line: the row the flow breaks a paragraph into, at its own lead.
            rendered = line_px = style.types["body"].line_px
        else:
            parts = _parts(style, kind, record, facts, ordinal)
            rendered = height_of(parts)
            line_px = max(part.line_px for part in parts)
        if kind in LINK_PX and _is_link(kind, record, facts):
            drawn -= LINK_PX[kind]
        where = f"{record['edition']} p{record['page']} {record['item']}@{record['w']}"
        if rendered == drawn:
            continue
        explained = EXPLAINED.get(
            (kind, record["edition"], record["page"], record["item"] or "", ordinal)
        )
        if explained is not None:
            difference, cause = explained
            assert rendered - drawn == difference, f"{where}: {cause} ({rendered} vs {drawn})"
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


def _parts(
    style: Any, kind: str, record: dict[str, Any], facts: dict[str, ItemFacts], ordinal: int = 0
) -> Any:
    """The port's height for the block this record measured."""
    if kind == "note":
        note = _note_for(style, record, facts, ordinal)
        return render(
            style,
            "margin-note",
            BlockContext(
                values={
                    "note.n": str(note.n),
                    "note.sentence": note.says,
                    "note.control": note.setby,
                },
                open=note.open,
            ),
            record["w"],
            cuts(),
        )
    if kind == "pairing":
        # A pairing prints one flowing line a paired item, so the style has a block for each
        # count it can hold (page kit §5: "one line for each paired item").
        values = _pairing_for(style, record, facts)
        count = len([key for key in values if key.endswith(".title")])
        block = {1: "pairing", 2: "pairing-two", 3: "pairing-three"}[count]
        return render(style, block, BlockContext(values=values), record["w"], cuts())
    item = (
        _item_by_title(record, facts)
        if kind == "head"
        else _item(record["edition"], record["item"] or "", facts)
    )
    if kind == "head":
        return render(
            style,
            "article-head",
            BlockContext(values=_item_words(style, item), item=item),
            record["w"],
            cuts(),
        )
    if kind == "rundown-row":
        # A Coming up row is its own block: its date sits on the title's line and its
        # creator under it (edition.html `.urow` against `.rrow`).
        block = "coming-up-row" if item.kind == "upcoming" else "rundown-row"
        return render(
            style,
            block,
            BlockContext(values=_item_words(style, item), item=item),
            record["w"],
            cuts(),
        )
    block = style.body_blocks[kind]
    body = item.body[record["block_index"]]
    ctx = BlockContext(values={"block.text": body.text, "block.by": body.by or ""}, item=item)
    return render(style, block, ctx, record["w"], cuts())


def _is_link(kind: str, record: dict[str, Any], facts: dict[str, ItemFacts]) -> bool:
    """A row's title is a button in the mockup when the item has a body (flow.js `rundownRow`)."""
    if kind != "rundown-row" or not record["item"]:
        return False
    return bool(_item(record["edition"], record["item"], facts).body)


@dataclass(frozen=True)
class _Note:
    """One note as the paper prints it: its number, its sentence, and who set it."""

    n: int
    says: str
    setby: str
    open: bool


@cache
def _note_plan() -> dict[str, dict[str, list[_Note]]]:
    """Each edition's notes by item, in reading order (flow.js `noteFrom`, page kit §5).

    A note's sentence is the style's reason sentence with the reason's own values filled
    in; its control is the reader choice that would change it; its number runs 1..N through
    the edition, notes printing with their own feature only.
    """
    style = load_style()
    out: dict[str, dict[str, list[_Note]]] = {}
    for key, edition in EDITIONS.items():
        plan = next(p for p in load_editions() if p.edition_id == edition)
        ordered = sorted(plan.features, key=lambda feature: feature.item_id != plan.lead)
        number = 0
        for feature in ordered:
            for reason in feature.reasons:
                number += 1
                text = style.reason_text[reason.code]
                says = text.says
                for name, value in reason.params.items():
                    says = says.replace("{" + name + "}", str(value))
                out.setdefault(key, {}).setdefault(feature.item_id, []).append(
                    _Note(
                        n=number,
                        says=says,
                        setby=style.labels.get(f"setby.{text.control.lower()}", text.control),
                        open=False,
                    )
                )
    return out


def _note_for(
    style: Any, record: dict[str, Any], facts: dict[str, ItemFacts], ordinal: int
) -> _Note:
    """The note this record measured: the k-th note of its item, in document order."""
    item = _item(record["edition"], record["item"] or "", facts)
    notes = _note_plan()[record["edition"]][item.item_id]
    return replace(notes[ordinal], open=_opens_a_rail(record, item, ordinal))


def _opens_a_rail(record: dict[str, Any], item: ItemFacts, ordinal: int) -> bool:
    """The lead's first note sits in the rail beside its picture, and the rail has no rule.

    edition.html `.lead-row .rail .note:first-child {border-top:0;padding-top:0}` draws that
    note 9 px shorter than its siblings, so the block must know it opens its column (page
    kit §7.3: a rule is dropped at the top of a column).
    """
    plan = next(p for p in load_editions() if p.edition_id == EDITIONS[record["edition"]])
    return item.item_id == plan.lead and item.picture is not None and ordinal == 0


@cache
def _membership() -> dict[str, list[dict[str, Any]]]:
    """The baseline's per-page membership: which item each line of the mockup printed.

    The fixture's editorial plans carry no pairings (`flow.js` decided them while it drew),
    so the one record of what the mockup paired is this: the baseline's own page membership.
    """
    raw = json.loads(
        (
            Path(__file__).parent.parent.parent
            / "docs"
            / "mockups"
            / "curated-edition"
            / "baseline-static.json"
        ).read_text()
    )
    return {
        key: edition["membership"]
        for key, edition in raw["editions"].items()
        if isinstance(edition, dict)
    }


def _pairing_for(style: Any, record: dict[str, Any], facts: dict[str, ItemFacts]) -> dict[str, str]:
    """The pairing this record measured: its heading's creator, and the items paired with it."""
    text = record["text"]
    page = next(one for one in _membership()[record["edition"]] if one["page"] == record["page"])
    paired = [
        _item(record["edition"], short, facts) for short in page.get("pairings") or [] if short
    ]
    for item in paired:
        heading = style.labels["pairing.creator"].replace("{creator}", item.creator.name)
        if not text.startswith(heading):
            continue
        # One record is one pairing line: a page may print two, and then each takes the
        # items of its own creator. A second item of the same kind and day belongs to the
        # line it was drawn under (`flow.js` `pairingFor`'s `more`), not to a line of its own.
        mine = [one for one in paired if one.creator.name == item.creator.name]
        spoken_for = _other_headings(style, record, paired)
        rows = mine + [
            one for one in paired if one not in mine and one.creator.name not in spoken_for
        ]
        values = {"pairing.heading": heading}
        for index, row in enumerate(rows[:3]):
            values[f"pairing.{index}.title"] = row.title
            values[f"pairing.{index}.kind"] = "coming up" if row.kind == "upcoming" else row.kind
            values[f"pairing.{index}.length"] = length_label(style, row)
        return values
    raise AssertionError(
        f"no pairing line on {record['edition']} p{record['page']} is {text[:30]!r}"
    )


def _other_headings(style: Any, record: dict[str, Any], paired: list[ItemFacts]) -> set[str]:
    """The creators another pairing record on this page prints a heading for."""
    texts = [
        other["text"]
        for other in _records("pairing")
        if other["edition"] == record["edition"] and other["page"] == record["page"]
    ]
    return {
        one.creator.name
        for one in paired
        if any(
            other.startswith(style.labels["pairing.creator"].replace("{creator}", one.creator.name))
            for other in texts
            if other != record["text"]
        )
    }


def _item_words(style: Any, item: ItemFacts) -> dict[str, str | Keyed]:
    """The slots an item's head names, from the style's own words (page kit §4)."""
    return {
        "item.title": item.title,
        "item.creator": item.creator.name,
        "item.length": length_label(style, item),
        "item.deck": item.deck or "",
        "item.series": item.series or "",
        "item.when": item.when.at.date().isoformat() if item.when else "",
    }


def test_a_picture_is_its_width_times_its_aspect() -> None:
    """A picture's box is its drawn width at its own aspect, never a block (page kit §5a).

    The table's `picture` rows are the `.art` boxes the browser drew: each one must be the
    width it was given times the item's aspect, to the pixel. There is no block here, so
    the port's rule is `blocks._picture`'s: width * (down / across), rounded.
    """
    records = [
        record for records in table().values() for record in records if record["kind"] == "picture"
    ]
    assert records
    facts = load_facts()
    by_label = {
        f"{item.picture.label}{item.picture.kind}": item.picture
        for item in facts.values()
        if item.picture is not None
    }
    wrong = []
    for record in records:
        drawn = record["text"].replace(" ", "")
        match = next(
            (picture for label, picture in by_label.items() if label.replace(" ", "") == drawn),
            None,
        )
        assert match is not None, f"no fact draws the picture the table calls {record['text']!r}"
        assert match.aspect is not None, f"the picture {record['text']!r} has no aspect"
        across, down = (int(side) for side in match.aspect.split(":"))
        expected = round(record["w"] * down / across)
        if expected != record["h"]:
            wrong.append(f"p{record['page']} {record['w']}x{record['h']} != {expected}")
    assert not wrong, f"{len(wrong)} pictures differ from their aspect: {wrong[:4]}"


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


def test_a_slot_nothing_filled_prints_and_is_named() -> None:
    """A block that prints `{typo}` prints what it can and records the slot it could not fill.

    A missing slot used to refuse the whole edition; a real paper's style and facts can drift
    apart, and one unfilled slot may not lose the paper (the manager's rule, round 15). The
    part carries `fit.block_slot_unfilled` naming the slot, so the page explains the hole.
    """
    style = load_style()
    parts = render(
        style,
        "article-head",
        BlockContext(values={"item.title": "A story", "item.typo": "x"}),
        646,
        cuts(),
    )
    assert parts, "the head still prints its other words"
    text = " ".join(line.text for part in parts for line in part.lines)
    assert "A story" in text
    findings = [part.finding for part in parts if part.finding is not None]
    assert findings and findings[0].code == "fit.block_slot_unfilled", findings
    slot = findings[0].params["slot"]
    assert isinstance(slot, str) and slot.startswith("item."), slot
