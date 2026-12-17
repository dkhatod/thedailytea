"""The conformance check: one rule per bound, and `check()` over a snapshot.

`check()` reports violations; it never raises, so the same function serves the

tests, the CLI and the composer. `place()` (`layout.py`) calls it and turns a

non-empty result into `PageContractError`: a composed page satisfies the

contract by construction, not by hope.

"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.composition.page_bounds import (
    BRIEF_ROWS_MAX,
    ENTRY_MAX_PER_PAGE,
    FURNITURE_ROWS_MAX,
    MIN_MEASURE_CHARS,
    NAMEPLATE_ROWS_MAX,
    PAGE_ROWS_MIN,
    PANEL_HEADER_ROWS,
    POINTER_MAX_LINES,
    ROLE_TYPE_PX,
    STRIP_ROWS,
    TYPE_LADDER,
    TYPE_SIZES_PER_PAGE_MAX,
)
from app.composition.page_measure import (
    measure_of,
    text_columns,
)
from app.composition.page_snapshot import PageSnapshot, PlacementRow, Violation
from app.composition.typography import TypeSpec
from app.core.edition_limits import edition_pages_max

# --- The check -------------------------------------------------------------


def _rectangles_overlap(a: PlacementRow, b: PlacementRow) -> bool:
    if a.page != b.page:
        return False
    across = a.col < b.col + b.span and b.col < a.col + a.span
    down = a.row < b.bottom and b.row < a.bottom
    return across and down


def _check_grid(
    rows: Sequence[PlacementRow], columns: int, rows_per_page: int, out: list[Violation]
) -> None:
    """1. Grid confinement: a page is a grid, and nothing prints outside it."""
    for row in rows:
        if row.span < 1 or row.span > columns:
            out.append(
                Violation(
                    "grid_span",
                    row.page,
                    f"{row.block} spans {row.span} of {columns} columns",
                )
            )
        if row.col < 0 or row.col + row.span > columns:
            out.append(
                Violation(
                    "grid_column",
                    row.page,
                    f"{row.block} starts at column {row.col} and spans {row.span}, "
                    f"past column {columns}",
                )
            )
        if row.rows < 1:
            out.append(Violation("grid_rows", row.page, f"{row.block} prints {row.rows} rows"))
        if row.row < 0 or row.bottom > rows_per_page:
            out.append(
                Violation(
                    "grid_rows",
                    row.page,
                    f"{row.block} prints rows {row.row} to {row.bottom} of {rows_per_page}",
                )
            )


def _check_overlaps(rows: Sequence[PlacementRow], out: list[Violation]) -> None:
    """Two blocks may share a band, never a cell."""
    for index, row in enumerate(rows):
        for other in rows[index + 1 :]:
            if _rectangles_overlap(row, other):
                out.append(
                    Violation(
                        "overlap",
                        row.page,
                        f"{row.block} overlaps {other.block} "
                        f"(rows {max(row.row, other.row)} to {min(row.bottom, other.bottom)})",
                    )
                )


def _check_continuation(rows: Sequence[PlacementRow], columns: int, out: list[Violation]) -> None:
    """2. A continuation takes the full width, from column 0."""
    for row in rows:
        if row.part > 1 and (row.col != 0 or row.span != columns):
            out.append(
                Violation(
                    "continuation_width",
                    row.page,
                    f"{row.block} part {row.part} starts at column {row.col} "
                    f"spanning {row.span}; a continuation takes the full width",
                )
            )


def _check_page_budget(
    snapshot: PageSnapshot, by_page: Mapping[str, Sequence[PlacementRow]], out: list[Violation]
) -> None:
    """3. The paper is finite, the sections are not (ADR-0019)."""
    ceiling = edition_pages_max()
    if len(by_page) > ceiling:
        out.append(
            Violation(
                "edition_page_ceiling",
                ", ".join(sorted(by_page)),
                f"the paper prints {len(by_page)} pages; the ceiling is {ceiling}",
            )
        )
    if snapshot.page_count != len(by_page):
        out.append(
            Violation(
                "page_count",
                "—",
                f"the plan says {snapshot.page_count} pages; the rows are on {len(by_page)}",
            )
        )


def _check_units(rows: Sequence[PlacementRow], out: list[Violation]) -> None:
    """4. Reading units stay within their bounds."""
    for row in rows:
        if row.role in ("brief", "rail") and row.rows > BRIEF_ROWS_MAX:
            out.append(
                Violation(
                    "brief_rows",
                    row.page,
                    f"{row.block} prints {row.rows} rows as a brief; "
                    f"the maximum is {BRIEF_ROWS_MAX}",
                )
            )
        if row.role in ("brief", "rail") and (row.parts > 1 or row.part > 1):
            out.append(
                Violation("brief_parts", row.page, f"{row.block} is a brief in {row.parts} parts")
            )
        if row.role == "pointer" and row.rows > POINTER_MAX_LINES:
            out.append(
                Violation(
                    "pointer_lines",
                    row.page,
                    f"{row.block} prints {row.rows} rows as a pointer; "
                    f"the maximum is {POINTER_MAX_LINES}",
                )
            )


def _check_type(by_page: Mapping[str, Sequence[PlacementRow]], out: list[Violation]) -> None:
    """5a. A page holds at most `TYPE_SIZES_PER_PAGE_MAX` reading sizes, all on the ladder."""
    for page, page_rows in by_page.items():
        sizes = {ROLE_TYPE_PX.get(row.role, ROLE_TYPE_PX["story"]) for row in page_rows}
        if len(sizes) > TYPE_SIZES_PER_PAGE_MAX:
            out.append(
                Violation(
                    "type_sizes",
                    page,
                    f"{len(sizes)} reading sizes "
                    f"({', '.join(str(size) for size in sorted(sizes))})",
                )
            )
        outside = sorted(size for size in sizes if size not in TYPE_LADDER)
        if outside:
            out.append(Violation("type_ladder", page, f"sizes outside the ladder: {outside}"))


def _check_measure(
    snapshot: PageSnapshot,
    type_spec: TypeSpec,
    rows: Sequence[PlacementRow],
    out: list[Violation],
) -> None:
    """5b. No reading unit is set below the minimum measure."""
    for row in rows:
        count = 1 if row.role in ("brief", "rail", "pointer") else text_columns(row.span)
        chars = measure_of(
            row.span,
            count,
            type_spec,
            content_width_px=snapshot.content_width_px,
            columns=snapshot.columns,
            gutter_px=snapshot.gutter_px,
        )
        if chars < MIN_MEASURE_CHARS:
            out.append(
                Violation(
                    "measure",
                    row.page,
                    f"{row.block} sets {chars} characters per line; the minimum is "
                    f"{MIN_MEASURE_CHARS}",
                )
            )


def _check_furniture(
    snapshot: PageSnapshot, by_page: Mapping[str, Sequence[PlacementRow]], out: list[Violation]
) -> None:
    """6. Furniture rows, entry points per page, and the page's foot."""
    first_page = next(iter(by_page))
    last_page = max(by_page, key=lambda page: page)
    for page, page_rows in by_page.items():
        head = min(
            [row.row - (PANEL_HEADER_ROWS if row.role == "tile" else 0) for row in page_rows]
            + [row for note_page, row in snapshot.notes if note_page == page]
        )
        allowance = (
            NAMEPLATE_ROWS_MAX + FURNITURE_ROWS_MAX if page == first_page else FURNITURE_ROWS_MAX
        )
        if head > allowance:
            out.append(
                Violation(
                    "head_rows",
                    page,
                    f"furniture takes {head} rows; the budget is {allowance}",
                )
            )
        entries = [row for row in page_rows if row.part == 1]
        if len(entries) > ENTRY_MAX_PER_PAGE:
            out.append(
                Violation(
                    "entry_points",
                    page,
                    f"{len(entries)} entry points; the maximum is {ENTRY_MAX_PER_PAGE}",
                )
            )
        if not entries:
            # A continuation page, already counted by rule 2.
            continue
        bottoms = max(row.bottom for row in page_rows)
        if page != last_page and bottoms < snapshot.rows_per_page - STRIP_ROWS:
            out.append(
                Violation(
                    "page_fill",
                    page,
                    f"the page ends at row {bottoms} of {snapshot.rows_per_page} "
                    f"and is not the paper's last",
                    severity="warn",
                )
            )


def check(snapshot: PageSnapshot, *, type_spec: TypeSpec | None = None) -> tuple[Violation, ...]:
    """Every violation of the contract in one snapshot, in page order.

    The checker is the only implementation of these bounds. `place()` calls it
    and refuses a plan with any violation; the CLI calls it on stored editions;
    the tests call it on both. Each rule is one function, in the order the
    contract states them; `check` is their walk.
    """
    violations: list[Violation] = []

    if snapshot.rows_per_page < PAGE_ROWS_MIN:
        violations.append(
            Violation(
                code="page_rows",
                page="—",
                detail=(
                    f"{snapshot.rows_per_page} rows per page, below the {PAGE_ROWS_MIN} minimum"
                ),
            )
        )

    rows = snapshot.rows
    if not rows:
        return tuple(violations)

    by_page: dict[str, list[PlacementRow]] = {}
    for row in rows:
        by_page.setdefault(row.page, []).append(row)

    _check_grid(rows, snapshot.columns, snapshot.rows_per_page, violations)
    _check_overlaps(rows, violations)
    _check_continuation(rows, snapshot.columns, violations)
    _check_page_budget(snapshot, by_page, violations)
    _check_units(rows, violations)
    _check_type(by_page, violations)
    if type_spec is not None:
        _check_measure(snapshot, type_spec, rows, violations)
    _check_furniture(snapshot, by_page, violations)
    return tuple(violations)
