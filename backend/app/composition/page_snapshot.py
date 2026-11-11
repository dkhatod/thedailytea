"""The shapes the check reads: a printed row, a page snapshot, a violation.

`PlacementRow` and `PageSnapshot` are the data the conformance check works

on (the composer builds the same snapshot the CLI and the tests read); a

`Violation` is one broken bound, and `PageContractError` is the composer's

refusal of a plan that has one.

"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.composition.page_bounds import GRID_COLUMNS, GRID_GUTTER_PX

# --- The snapshot the check reads ------------------------------------------


@dataclass(frozen=True, slots=True)
class PlacementRow:
    """One printed row, as the check and the database see it.

    `role` is the reading unit the row prints at, not the column default the
    database stores: the caller derives it from the frozen layout's block style
    and the block's span, exactly as the composer did.
    """

    item: str
    section: str
    block: str
    page: str
    row: int
    col: int
    span: int
    rows: int
    part: int = 1
    parts: int = 1
    role: str = "story"

    @property
    def bottom(self) -> int:
        return self.row + self.rows


@dataclass(frozen=True, slots=True)
class PageSnapshot:
    """One edition's placements, plus the page plan they were made under."""

    rows: tuple[PlacementRow, ...]
    page_count: int
    rows_per_page: int
    section_pages: Mapping[str, int | None] = None  # type: ignore[assignment]
    columns: int = GRID_COLUMNS
    content_width_px: int = 0
    gutter_px: int = GRID_GUTTER_PX
    notes: tuple[tuple[str, int], ...] = ()

    def __post_init__(self) -> None:
        if self.section_pages is None:
            object.__setattr__(self, "section_pages", {})

    @property
    def pages(self) -> tuple[str, ...]:
        seen: list[str] = []
        for row in self.rows:
            if row.page not in seen:
                seen.append(row.page)
        return tuple(seen)

    def to_json(self) -> dict[str, object]:
        """The snapshot as data: the format the replay fixture and the CLI use."""
        return {
            "page_count": self.page_count,
            "rows_per_page": self.rows_per_page,
            "columns": self.columns,
            "content_width_px": self.content_width_px,
            "gutter_px": self.gutter_px,
            "section_pages": dict(self.section_pages),
            "notes": [{"page": page, "row": row} for page, row in self.notes],
            "rows": [
                {
                    "item": row.item,
                    "section": row.section,
                    "block": row.block,
                    "page": row.page,
                    "row": row.row,
                    "col": row.col,
                    "span": row.span,
                    "rows": row.rows,
                    "part": row.part,
                    "parts": row.parts,
                    "role": row.role,
                }
                for row in self.rows
            ],
        }

    @classmethod
    def from_json(cls, payload: Mapping[str, object]) -> PageSnapshot:
        """Read a snapshot written by `to_json` (a fixture, or the CLI)."""
        raw_rows = payload.get("rows")
        rows = (
            tuple(
                PlacementRow(
                    item=str(entry["item"]),
                    section=str(entry["section"]),
                    block=str(entry["block"]),
                    page=str(entry["page"]),
                    row=int(entry["row"]),  # type: ignore[arg-type]
                    col=int(entry["col"]),  # type: ignore[arg-type]
                    span=int(entry["span"]),  # type: ignore[arg-type]
                    rows=int(entry["rows"]),  # type: ignore[arg-type]
                    part=int(entry.get("part", 1)),  # type: ignore[arg-type]
                    parts=int(entry.get("parts", 1)),  # type: ignore[arg-type]
                    role=str(entry.get("role", "story")),
                )
                for entry in raw_rows
                if isinstance(entry, Mapping)
            )
            if isinstance(raw_rows, list)
            else ()
        )
        section_pages = payload.get("section_pages")
        raw_notes = payload.get("notes")
        notes = (
            tuple(
                (str(entry["page"]), int(entry["row"]))  # type: ignore[arg-type]
                for entry in raw_notes
                if isinstance(entry, Mapping)
            )
            if isinstance(raw_notes, list)
            else ()
        )
        return cls(
            rows=rows,
            page_count=int(payload.get("page_count", 0)),  # type: ignore[arg-type]
            rows_per_page=int(payload.get("rows_per_page", 0)),  # type: ignore[arg-type]
            section_pages=(
                {
                    str(key): (value if isinstance(value, int) else None)
                    for key, value in section_pages.items()
                }
                if isinstance(section_pages, Mapping)
                else {}
            ),
            columns=int(payload.get("columns", GRID_COLUMNS)),  # type: ignore[arg-type]
            content_width_px=int(payload.get("content_width_px", 0)),  # type: ignore[arg-type]
            gutter_px=int(payload.get("gutter_px", GRID_GUTTER_PX)),  # type: ignore[arg-type]
            notes=notes,
        )


@dataclass(frozen=True, slots=True)
class Violation:
    """One broken bound. `code` is stable; the UI renders `detail`.

    `severity` separates a broken bound ("error": the page is wrong and the
    composer refuses it) from an advisory one ("warn": the page prints but a
    reader would notice). Density and fill are advisory because a paper with a
    single long read on a page is legitimate; clipping and off-grid rows are
    not.
    """

    code: str
    page: str
    detail: str
    severity: str = "error"

    def __str__(self) -> str:
        return f"{self.severity}: {self.page}: {self.code} — {self.detail}"


class PageContractError(Exception):
    """A placement set that does not satisfy the contract.

    Raised by `place()`, which means the composer would rather fail than store
    a page the renderer has to clip.
    """

    def __init__(self, violations: tuple[Violation, ...]) -> None:
        self.violations = violations
        super().__init__("; ".join(str(v) for v in violations))
