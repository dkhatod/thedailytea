"""A table block draws ruled, honest and whole at both measures (bars 3-5, addendum §2-3)."""

from __future__ import annotations

from pathlib import Path

from app.curated.flow.book import cuts_for
from app.curated.flow.column_items import body_items
from app.curated.flow.measure.block_layout import height_of
from app.curated.flow.table_part import table_items
from app.curated.styles import load_style
from tests.curated_fixture import load_facts
from thedailytea_sdk.blocks import html_to_blocks

STYLE = load_style()
CUTS = cuts_for(STYLE)
FACTS = next(iter(load_facts().values()))
FIXTURES = Path(__file__).parent / "fixtures" / "tables"


def _block(html: str | None = None):
    from app.curated.facts.body import cleaned

    table = html_to_blocks(html or (FIXTURES / "latent-table.html").read_text())
    body = cleaned(table)
    return next(b for b in body.blocks if b.kind == "table")


def _parts(style, block, measure: int):
    items = table_items(style, block, 0, FACTS, CUTS, measure)
    return items, [p for item in items for p in item.parts]


def _texts(parts) -> list[str]:
    return [line.text for p in parts for line in p.lines]


def test_latent_table_draws_ruled_at_desktop_and_phone() -> None:
    block = _block()
    for measure in (646, 330):
        items, parts = _parts(STYLE, block, measure)
        assert items and all(i.block_kind == "table" for i in items)
        texts = _texts(parts)
        assert "MAIN SET" in texts  # band row, full width, caps by row
        assert any("GEMINI" in t for t in texts)  # header caps (lines break)
        assert any("6.1%" in t for t in texts)
        rules = [p for p in parts if p.type == "rule"]
        assert rules and {p.height_px for p in rules} <= {
            STYLE.table_rules.header_rule_px,
            STYLE.table_rules.hairline_px,
        }
        # 0 cells past the column, at both measures.
        assert all(p.x_px + p.w_px <= measure for p in parts if p.type == "text")
        assert all(line.width_px <= p.w_px + 1 for p in parts for line in p.lines)
        # Band spans the measure.
        band = next(p for p in parts if p.lines and p.lines[0].text == "MAIN SET")
        assert band.x_px == 0 and band.w_px == measure


def test_numeric_columns_right_align_to_their_edges() -> None:
    _items, parts = _parts(STYLE, _block(), 646)
    numeric = [p for p in parts if p.lines and p.lines[0].text == "6.1%"]
    assert numeric and numeric[0].align == "right"
    # Right-aligned figures in a column share a right edge.
    col = [p for p in parts if p.lines and p.align == "right" and p.x_px == numeric[0].x_px]
    assert len({p.x_px + p.w_px for p in col}) == 1 and len(col) > 3


def test_height_estimate_is_the_drawn_height() -> None:
    block = _block()
    for measure in (646, 330):
        items, _parts_list = _parts(STYLE, block, measure)
        estimated = sum(i.height_px for i in items)
        drawn = sum(height_of(item.parts) for item in items)
        assert estimated == drawn
        assert abs(estimated - drawn) / drawn <= 0.10
        # No overlaps within a chunk: parts end where the next reasoning begins
        # is not required across columns, but every part sits inside the chunk.
        assert all(p.y_px + p.height_px <= i.height_px for i in items for p in i.parts)


def test_wide_strategy_parameter_flips_stack_vs_fit() -> None:
    # 25 columns cannot step down into 330px: the default stacks, labels repeated.
    cells25 = "".join(f"<td>col{i} value{i}</td>" for i in range(25))
    block25 = _block(f"<table><tr>{cells25}</tr><tr>{cells25}</tr></table>")
    _i1, default_parts = _parts(STYLE, block25, 330)
    assert any(": col" in line.text for p in default_parts for line in p.lines)
    assert all(p.x_px + p.w_px <= 330 for p in default_parts if p.type == "text")
    # The same measure, the strategy flipped by data alone: fit keeps columns
    # side by side (narrow), stack repeats the label column per row.
    cells = "".join(f"<td>col{i} value{i}</td>" for i in range(10))
    block = _block(f"<table><tr>{cells}</tr><tr>{cells}</tr></table>")
    fit_style = STYLE.model_copy(
        update={"table_rules": STYLE.table_rules.model_copy(update={"wide_strategy": "fit"})}
    )
    stack_style = STYLE.model_copy(
        update={"table_rules": STYLE.table_rules.model_copy(update={"wide_strategy": "stack"})}
    )
    _i2, fit_parts = _parts(fit_style, block, 330)
    _i3, stack_parts = _parts(stack_style, block, 330)
    assert len({p.x_px for p in fit_parts if p.type == "text"}) > 3
    assert not any(": col" in line.text for p in fit_parts for line in p.lines)
    assert any(": col" in line.text for p in stack_parts for line in p.lines)
    assert all(p.x_px + p.w_px <= 330 for p in fit_parts if p.type == "text")


def test_parameters_change_the_drawing() -> None:
    block = _block()
    heavy = STYLE.model_copy(
        update={
            "table_rules": STYLE.table_rules.model_copy(
                update={"header_rule_px": 5, "numeric_right": False, "zebra": True}
            )
        }
    )
    _items, parts = _parts(heavy, block, 646)
    assert any(p.type == "rule" and p.height_px == 5 for p in parts)
    assert not [p for p in parts if p.align == "right"]
    assert any(p.tone == "soft" for p in parts if p.type == "text")


def test_one_row_one_col_empty_and_capped_tables() -> None:
    one_row = _block("<table><tr><th>Only</th></tr><tr><td>a</td></tr></table>")
    assert _parts(STYLE, one_row, 330)[0]
    # Header-only is a stated refusal: facts drop it (a table needs rows),
    # named in the census, never drawn as prose.
    rows = "".join(f"<tr><td>r{i}</td><td>{i}</td></tr>" for i in range(1000))
    big = _block(f"<table><tr><th>N</th><th>V</th></tr>{rows}</table>")
    items, parts = _parts(STYLE, big, 646)
    findings = [p.finding for p in parts if p.finding is not None]
    assert findings and findings[0].code == "table.rows_capped"
    assert findings[0].params["shown"] == STYLE.table_rules.max_rows
    assert findings[0].params["total"] == 1000
    # Header repeats on later chunks of a long table.
    assert len(items) > 1
    assert sum(1 for p in parts if p.lines and p.lines[0].text == "N") == len(items)


def test_empty_table_is_refused_by_the_contract() -> None:
    # The parser drops a wordless table before it exists; the contract refuses
    # an empty one, so the draw never sees it. Stated, not silent.
    import pytest
    from pydantic import ValidationError

    from app.curated.contracts.facts import BodyBlock

    with pytest.raises(ValidationError):
        BodyBlock(kind="table", header=(), rows=())


def test_body_items_pours_the_table() -> None:
    block = _block()
    facts = FACTS.model_copy(update={"body": (block,)})
    items = body_items(STYLE, facts, CUTS, 646)
    assert any(i.block_kind == "table" for i in items)


def _header_parts(items):
    # Header cells precede the heavy rule in every chunk (and repeat per chunk).
    heads = []
    for item in items:
        for part in item.parts:
            if part.type == "rule":
                break
            heads.append(part)
    return heads


def test_header_has_no_short_orphan_last_line() -> None:
    # Round-2 polish: "GEMINI DECISION 1" wrapped GEMINI / DECISION / 1, a lone
    # short token right-aligned under the column, at both measures.
    for measure in (646, 330):
        items, _parts_list = _parts(STYLE, _block(), measure)
        heads = _header_parts(items)
        assert heads
        for part in heads:
            if len(part.lines) > 1:
                last = part.lines[-1].text.split()
                assert not (len(last) == 1 and len(last[0]) < 3), (
                    measure,
                    [line.text for line in part.lines],
                )
        gemini = next(p for p in heads if "GEMINI" in p.lines[0].text)
        assert gemini.lines[-1].text != "1"


def _label_parts(parts, measure):
    return [
        p
        for p in parts
        if p.type == "text" and p.x_px == 0 and p.w_px < measure and not p.caps and p.lines
    ]


def test_row_labels_fit_three_lines_at_both_measures() -> None:
    # Round-2 polish: row labels wrapped word-per-line (5-8 lines) in a starved
    # first column. The label column now carries a content-derived floor
    # (`label_max_lines` style row); figures give up the width they never used.
    block = _block()
    row_count = len([r for r in block.rows if not r.band])
    for measure in (646, 330):
        _items, parts = _parts(STYLE, block, measure)
        # Side by side, not stacked: some cell sits in a later column.
        assert any(p.x_px > 0 for p in parts if p.type == "text")
        # Stepping down stops at the style's minimum size, never below it.
        assert all(p.size_px >= STYLE.table_rules.min_size_px for p in parts if p.type == "text")
        labels = _label_parts(parts, measure)
        assert len(labels) == row_count
        worst = max(len(p.lines) for p in labels)
        assert worst <= STYLE.table_rules.label_max_lines, (
            measure,
            [(p.lines[0].text, len(p.lines)) for p in labels if len(p.lines) > 3],
        )


def test_label_max_lines_parameter_changes_the_label_column() -> None:
    # The second-consumer bar for the new row: data alone (3 -> 2 lines) widens
    # the label column so labels set in fewer, fuller lines.
    block = _block()
    two = STYLE.model_copy(
        update={"table_rules": STYLE.table_rules.model_copy(update={"label_max_lines": 2})}
    )
    _i1, parts3 = _parts(STYLE, block, 646)
    _i2, parts2 = _parts(two, block, 646)
    width3 = _label_parts(parts3, 646)[0].w_px
    width2 = _label_parts(parts2, 646)[0].w_px
    assert width2 > width3


def test_a4_column_measure_stays_ruled_side_by_side() -> None:
    # The a4 page sets this table in a 306px column (evidence still, page 11):
    # it must stay a ruled side-by-side table there, header orphan-free, with
    # every label but the longest (the 13-word cost gloss) in at most 3 lines.
    # At the minimum size that longest label takes the one line the measure
    # cannot spare it; stacking the whole table would be the worse bargain.
    block = _block()
    items, parts = _parts(STYLE, block, 306)
    assert any(p.x_px > 0 for p in parts if p.type == "text")
    for part in _header_parts(items):
        if len(part.lines) > 1:
            last = part.lines[-1].text.split()
            assert not (len(last) == 1 and len(last[0]) < 3)
    labels = _label_parts(parts, 306)
    counts = sorted((len(p.lines) for p in labels), reverse=True)
    assert counts[1] <= 3 and counts[0] <= 5
