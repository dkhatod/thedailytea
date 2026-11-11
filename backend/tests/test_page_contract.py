"""The page contract, proven on the real paper (docs/page-contract.md).

**Written before the fix** (TDD, TASK-DK0038). Edition No. 1 is the evidence:
13 pages for 3 items, seven placements spilling off the 12-column grid, a
four-row band on the front page, and two articles set as "briefs" that ran 20
to 38 rows across thirteen pages.

The fixture `harness/corpus/page-contract-edition-no1.json` is that edition as
it printed. It stores the placements and the *lengths* of the items' text, not
the articles: the replay needs the measurements, not the words.

The same checker runs on the stored edition (fail first), on the edition
recomposed from its own items (pass after), and as the composer's own assertion.
"""

from __future__ import annotations

import json
import uuid
from itertools import pairwise
from pathlib import Path

import pytest

from app.composition.layout import (
    INSIDE_ROWS,
    MASTHEAD_ROWS,
    Block,
    BlockItem,
    PageGeometry,
    Section,
    item_text,
    place,
    solve,
    text_columns,
)
from app.composition.page_contract import (
    BRIEF_BODY_LINES,
    BRIEF_HEADLINE_LINES,
    BRIEF_ROWS_MAX,
    EDITION_PAGES_MAX,
    MIN_MEASURE_CHARS,
    ROLE_TYPE_PX,
    TYPE_LADDER,
    PageSnapshot,
    PlacementRow,
    Violation,
    brief_text,
    check,
    clip_lines,
    measure_of,
)
from app.composition.typography import TypeSpec, lines_of

FIXTURE = Path(__file__).parents[2] / "harness" / "corpus" / "page-contract-edition-no1.json"
SPEC = TypeSpec()


def test_quiet_note_counts_as_printed_content_for_head_rows() -> None:
    rows = (
        PlacementRow("a", "front", "lead", "A1", 0, 0, 12, 2),
        PlacementRow("b", "news", "lead", "B1", 4, 0, 12, 2),
    )
    without = PageSnapshot(rows=rows, page_count=2, rows_per_page=50)
    assert any(v.code == "head_rows" and v.page == "B1" for v in check(without, type_spec=SPEC))
    with_note = PageSnapshot(rows=rows, page_count=2, rows_per_page=50, notes=(("B1", 2),))
    assert not any(
        v.code == "head_rows" and v.page == "B1" for v in check(with_note, type_spec=SPEC)
    )
    assert PageSnapshot.from_json(with_note.to_json()).notes == (("B1", 2),)
    assert PageSnapshot.from_json(without.to_json()).notes == ()


def test_media_header_counts_as_printed_content_for_head_rows() -> None:
    rows = (
        PlacementRow("a", "front", "lead", "A1", 0, 0, 12, 2),
        PlacementRow("b", "media", "grid", "B1", 4, 0, 4, 5, role="tile"),
    )
    snapshot = PageSnapshot(rows=rows, page_count=2, rows_per_page=50)
    assert not any(
        v.code == "head_rows" and v.page == "B1" for v in check(snapshot, type_spec=SPEC)
    )


def _fixture() -> dict:
    return json.loads(FIXTURE.read_text())


# --- Fail first: the edition that printed ----------------------------------


def test_edition_no1_breaks_the_contract_in_its_symptoms() -> None:
    fixture = _fixture()
    snapshot = PageSnapshot.from_json(fixture["snapshot"])
    violations = check(snapshot, type_spec=SPEC)
    codes = {violation.code for violation in violations}

    # 1. The grid: A7-A13 started at column 8 and spanned 12.
    off_grid = {violation.page for violation in violations if violation.code == "grid_column"}
    assert off_grid == {"A7", "A8", "A9", "A10", "A11", "A12", "A13"}
    assert "continuation_width" in codes

    # 2. Briefs printed as full stories: 20 to 38 rows each, in up to 7 parts.
    assert "brief_rows" in codes
    assert "brief_parts" in codes

    # And the band: six nameplate rows plus four band rows is one over budget.
    head = [v for v in violations if v.code == "head_rows"]
    assert head and "10 rows" in head[0].detail
    assert any(v.severity == "error" for v in violations)

    # The page count is content-driven now (ADR-0019): 13 pages is inside the
    # ceiling, so the paper's length is not the violation. Seven of those pages
    # were a rail entry printed as an article, and that is what the brief bound
    # refuses.
    assert "edition_page_ceiling" not in codes


def _text(chars: int) -> str:
    """Text of a recorded length, for measurement only (the fixture has no words)."""
    words = max(1, chars // 6)
    return " ".join(["reading"] * words)[: max(1, chars)]


def _sections(fixture: dict) -> tuple[Section, ...]:
    """The edition's own items, as the composer receives them."""
    layout = fixture["edition"]["frozen_layout"]
    grouped: dict[tuple[str, str], list[dict]] = {}
    for source in fixture["sources"]:
        grouped.setdefault((source["section"], source["block"]), []).append(source)
    sections: list[Section] = []
    for section in layout["sections"]:
        built: list[Block] = []
        for spec in section.get("blocks") or [{"key": section["key"]}]:
            entries = grouped.get((section["key"], spec["key"]), [])
            items = []
            for entry in entries:
                bodies: list[dict[str, object]] = [
                    {"kind": body["kind"], "text": _text(body.get("chars", 0))}
                    for body in entry["blocks"]
                    if body["kind"] != "image"
                ]
                title = _text(entry["title_chars"])
                items.append(
                    BlockItem(
                        item_version_id=uuid.UUID(entry["item"]),
                        text=item_text(title, {"body": bodies}),
                        blocks=tuple(bodies),
                        title=title,
                        summary=(_text(entry["summary_chars"]) if entry["summary_chars"] else None),
                        byline=_text(entry["byline_chars"]) if entry["byline_chars"] else None,
                    )
                )
            built.append(Block(key=spec["key"], items=tuple(items), style=spec.get("style")))
        pages = section.get("pages")
        sections.append(
            Section(
                key=section["key"],
                blocks=tuple(built),
                pages=pages if isinstance(pages, int) else None,
            )
        )
    return tuple(sections)


def _recomposed(fixture: dict) -> PageSnapshot:
    geometry = PageGeometry(
        page=fixture["edition"]["geometry"]["page"],
        columns=fixture["edition"]["geometry"]["columns"],
        gutter_px=fixture["edition"]["geometry"]["gutter_px"],
    )
    plan = solve(sections=_sections(fixture), geometry=geometry, type_spec=SPEC)
    roles = {
        (section.key, block.key): block.style
        for section in _sections(fixture)
        for block in section.blocks
    }
    rows = tuple(
        PlacementRow(
            item=str(placement.item_version_id),
            section=placement.section_key,
            block=placement.block_key,
            page=placement.page,
            row=placement.row,
            col=placement.col,
            span=placement.col_span,
            rows=placement.row_span,
            part=placement.part,
            parts=placement.parts,
            role=(roles.get((placement.section_key, placement.block_key)) or "story"),
        )
        for placement in plan.placements
    )
    return PageSnapshot(
        rows=rows,
        page_count=plan.page_count,
        rows_per_page=geometry.rows_per_page(SPEC.leading_px),
        section_pages={section.key: section.pages for section in _sections(fixture)},
        columns=geometry.columns,
        content_width_px=geometry.content_width_px,
        gutter_px=geometry.gutter_px,
    )


def test_edition_no1_recomposed_conforms_and_finishes_its_lead() -> None:
    snapshot = _recomposed(_fixture())
    errors = tuple(v for v in check(snapshot, type_spec=SPEC) if v.severity == "error")
    assert errors == ()
    # The section declares one page; the lead needs more and gets them
    # (ADR-0019). Nothing is cut: the paper is as long as its content.
    assert 2 < snapshot.page_count <= EDITION_PAGES_MAX
    assert snapshot.page_count == len({row.page for row in snapshot.rows})

    # No placement leaves the grid, and every continuation takes the full width.
    for row in snapshot.rows:
        assert row.col + row.span <= snapshot.columns
        if row.part > 1:
            assert (row.col, row.span) == (0, snapshot.columns)

    # The paper's first page carries the nameplate, the index line, and no
    # section band: the nameplate already names the paper
    # (docs/page-contract.md §7).
    first_rows = [row for row in snapshot.rows if row.page == "A1"]
    assert min(row.row for row in first_rows) == MASTHEAD_ROWS + INSIDE_ROWS

    # Briefs are bounded and atomic.
    briefs = [row for row in snapshot.rows if row.role == "brief"]
    assert briefs and all(row.rows <= BRIEF_ROWS_MAX for row in briefs)
    assert all(row.parts == 1 for row in briefs)


def test_the_recomposed_lead_finishes_and_prints_no_foot_line() -> None:
    sections = _sections(_fixture())
    geometry = PageGeometry()
    plan = solve(sections=sections, geometry=geometry, type_spec=SPEC)
    lead = [p for p in plan.placements if p.section_key == "front" and p.block_key == "lead"]
    # The lead spans more pages than the section declares, in order, with no
    # gap and no cut (ADR-0019).
    assert len({p.page for p in lead}) > 2
    assert [p.part for p in lead] == list(range(1, len(lead) + 1))
    assert all(placement.display.get("truncated") is None for placement in lead)
    # The continuation keeps its reading unit: a lead is still set at the lead's
    # type on every page it lands on.
    assert {placement.display.get("unit") for placement in lead} == {"lead"}
    # The parts cover the whole body, in order, with no gap.
    for previous, following in pairwise(lead):
        assert following.block_start == previous.block_end + 1


# --- The contract's own units ----------------------------------------------


def test_a_brief_prints_exactly_the_lines_it_is_charged_for() -> None:
    body = " ".join(["reading"] * 900)
    geometry = PageGeometry()
    block_px = geometry.span_px(4)
    spec = TypeSpec(column_px=block_px, size_px=ROLE_TYPE_PX["brief"], italic=True)
    clipped = brief_text(body, spec)
    assert clipped.truncated
    assert clipped.lines == BRIEF_BODY_LINES
    assert clipped.text.endswith("…")
    # The stored text, measured again, is the charged line count: one rule.
    assert lines_of(clipped.text, spec) == clipped.lines


def test_a_brief_is_measured_after_clipping_not_before() -> None:
    long_item = BlockItem(
        item_version_id=uuid.uuid4(),
        text=" ".join(["reading"] * 2000),
        blocks=tuple({"kind": "paragraph", "text": " ".join(["reading"] * 200)} for _ in range(10)),
        title="A brief headline that is short",
    )
    plan = place(
        sections=(
            Section(
                key="front",
                blocks=(Block(key="rail", items=(long_item,), style="brief"),),
                pages=1,
            ),
        ),
        geometry=PageGeometry(),
        type_spec=SPEC,
        spans=[[4]],
    )
    brief = plan.placements[0]
    assert brief.row_span <= BRIEF_ROWS_MAX
    assert brief.parts == 1
    stored = brief.display["brief"]
    assert isinstance(stored, dict)
    measure = PageGeometry().span_px(4)
    # The headline is clipped too: at most two lines, at the rail's 13 px step.
    head_spec = TypeSpec(column_px=measure, size_px=ROLE_TYPE_PX["brief"])
    assert lines_of(str(stored["headline"]), head_spec) <= BRIEF_HEADLINE_LINES
    # The body prints italic at the rail's step: the renderer's face, so the
    # charged lines are the printed lines.
    body_spec = TypeSpec(column_px=measure, size_px=ROLE_TYPE_PX["brief"], italic=True)
    assert lines_of(str(stored["text"]), body_spec) == stored["body_lines"]


def test_clip_lines_is_bounded_deterministic_and_keeps_the_ellipsis() -> None:
    text = " ".join(f"word{i}" for i in range(500))
    first = clip_lines(text, SPEC, 3)
    second = clip_lines(text, SPEC, 3)
    assert first == second
    assert first.truncated
    assert first.lines <= 3
    assert first.text.endswith("…")


def test_the_minimum_measure_decides_two_columns() -> None:
    geometry = PageGeometry()
    for span in (4, 6, 7, 8, 12):
        count = text_columns(span)
        chars = measure_of(
            span,
            count,
            SPEC,
            content_width_px=geometry.content_width_px,
            columns=geometry.columns,
            gutter_px=geometry.gutter_px,
        )
        assert chars >= MIN_MEASURE_CHARS, (span, count, chars)
    assert text_columns(6) == 1
    assert text_columns(7) == 2


def test_a_placed_page_never_crosses_the_grid_or_continues_narrow() -> None:
    def story(blocks: int) -> Block:
        return Block(
            key="lead",
            items=(
                BlockItem(
                    item_version_id=uuid.uuid4(),
                    text="",
                    blocks=tuple(
                        {"kind": "paragraph", "text": "word " * 120} for _ in range(blocks)
                    ),
                    title="Headline",
                ),
            ),
        )

    for spans in ([12, 12], [8, 4], [6, 6], [4, 4, 4], [9, 3]):
        for pages in (1, 2, None):
            blocks = tuple(story(14) for _ in spans)
            plan = place(
                sections=(
                    Section(
                        key="front",
                        blocks=blocks,
                        pages=pages,
                    ),
                ),
                geometry=PageGeometry(),
                type_spec=SPEC,
                spans=[spans],
            )
            for placement in plan.placements:
                assert placement.col >= 0
                assert placement.col + placement.col_span <= 12
                assert placement.row + placement.row_span <= PageGeometry().rows_per_page(
                    SPEC.leading_px
                )
                if placement.part > 1:
                    assert (placement.col, placement.col_span) == (0, 12)


def test_a_brief_does_not_print_its_own_headline_in_its_body() -> None:
    item = BlockItem(
        item_version_id=uuid.uuid4(),
        text="A headline\nThe body text of the brief.",
        blocks=({"kind": "paragraph", "text": "The body text of the brief."},),
        title="A headline",
    )
    plan = place(
        sections=(
            Section(
                key="front",
                blocks=(Block(key="rail", items=(item,), style="brief"),),
                pages=1,
            ),
        ),
        geometry=PageGeometry(),
        type_spec=SPEC,
        spans=[[4]],
    )
    stored = plan.placements[0].display["brief"]
    assert isinstance(stored, dict)
    assert stored["headline"] == "A headline"
    assert "A headline" not in str(stored["text"])
    assert str(stored["text"]).startswith("The body text")


def test_a_brief_with_an_empty_body_still_prints_one_row() -> None:
    plan = place(
        sections=(
            Section(
                key="front",
                blocks=(
                    Block(
                        key="rail",
                        items=(BlockItem(item_version_id=uuid.uuid4(), text=""),),
                        style="brief",
                    ),
                ),
                pages=1,
            ),
        ),
        geometry=PageGeometry(),
        type_spec=SPEC,
        spans=[[4]],
    )
    assert plan.placements[0].row_span >= 1


def test_type_ladder_is_five_sizes_and_a_floor() -> None:
    assert TYPE_LADDER == (38, 22, 17, 13, 10)
    assert min(TYPE_LADDER) >= 10


def test_the_doc_constants_match_the_code() -> None:
    """The contract document cannot drift from the module (docs/page-contract.md §8)."""
    doc = (FIXTURE.parents[2] / "docs" / "page-contract.md").read_text()
    from app.composition import page_contract as module

    marked = doc.split("<!-- contract:constants", 1)[1]
    table = marked.splitlines()
    seen: set[str] = set()
    for line in table:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 2 or not cells[0].isupper():
            continue
        name, value = cells
        seen.add(name)
        assert hasattr(module, name), f"{name} is in the document but not in page_contract.py"
        expected = getattr(module, name)
        assert str(expected) == value, f"{name}: document says {value}, code says {expected}"
    for name in (
        "GRID_COLUMNS",
        "PAGE_ROWS_MIN",
        "BRIEF_ROWS_MAX",
        "MIN_MEASURE_CHARS",
        "SECTION_BAND_ROWS",
        "FURNITURE_ROWS_MAX",
        "EDITION_PAGES_MAX",
    ):
        assert name in seen, f"{name} must be tabulated in docs/page-contract.md §8"
    ladder = "38, 22, 17, 13, 10"
    assert ladder in doc
    assert [str(size) for size in TYPE_LADDER] == ladder.split(", ")


def test_a_violation_prints_its_page_and_code() -> None:
    violation = Violation("grid_column", "A7", "rail starts at column 8")
    assert "A7" in str(violation) and "grid_column" in str(violation)


@pytest.mark.parametrize("severity", ["error", "warn"])
def test_violation_severity_defaults_to_error(severity: str) -> None:
    violation = Violation("page_fill", "A1", "short", severity=severity)
    assert violation.severity == severity
