"""Response models for the edition routes (app/api/v1/editions.py).

Data shapes only — no routing, no errors, no I/O. Importable by tests,
workers and future route modules without pulling in the router.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class EditionSummary(BaseModel):
    id: str
    number: int
    composed_at: datetime
    status: str
    item_count: int
    cut_window_count: int
    cut_seen_count: int
    cut_count: int


class EditionListResponse(BaseModel):
    items: list[EditionSummary]
    next_cursor: str | None = None


class FacetArt(BaseModel):
    """A picture and the box it reserves, as `[width, height]`."""

    url: str
    aspect: tuple[int, int]


class FacetView(BaseModel):
    """The one typed view of an item a look draws (ADR-0039, design §4.1)."""

    title: str
    subtitle: str | None = None
    art: FacetArt | None = None
    # The item's time axis: `published` for a publication, `starts` for an
    # event. Null when the item carries no usable instant.
    when: datetime | None = None
    when_kind: str = "published"
    duration_s: int | None = None
    place: str | None = None
    badge: str | None = None
    summary: str | None = None


class EditionItemEntry(BaseModel):
    section_key: str
    position: int
    item_id: str | None = None
    # The immutable snapshot this row prints; the reader anchors marks to it.
    item_version_id: str | None = None
    type: str | None = None
    title: str | None = None
    url: str | None = None
    open_at: Literal["reader", "source"] = "reader"
    published_at: datetime | None = None
    source: str | None = None
    # The frozen snapshot's stable source id (slice D/G2): identity for the
    # Atlas comes from here, never from matching display names.
    source_id: str | None = None
    summary: str | None = None
    body: list[dict[str, object]] | None = None
    author: str | None = None
    image: dict[str, object] | None = None
    reasons: list[dict[str, object]]
    # A sample the preview's sketch composed, not a stored item: the reader draws
    # placeholder type in the rows the composer measured (ADR-0047 §4). `body` is
    # empty for it, because the words were borrowed to measure, not to print.
    sketch: bool = False
    # Where the composer placed this item (docs/composer-design.md §5.1). Null
    # on editions composed before schema 3, which the reader still flows.
    page: str | None = None
    # A page row: 0 is the paper's top edge, so the masthead band is included.
    row: int | None = None
    col: int | None = None
    col_span: int | None = None
    row_span: int | None = None
    block_key: str | None = None
    role: str | None = None
    part: int | None = None
    parts: int | None = None
    continues_on_page: str | None = None
    continued_from_page: str | None = None
    # The body blocks this row prints; the title is not a block (ADR-0013 §11).
    block_start: int | None = None
    block_end: int | None = None
    lines: int | None = None
    # What the reading unit prints when the composer bounded it: a brief's
    # clipped headline and text (`brief`), or a cut story's foot (`truncated`).
    display: dict[str, object] | None = None
    # Derived on read from the stored version, so every edition has it. T3
    # freezes it on the placement; this field then reads the frozen copy.
    # Absent on a curated edition's detail: the page plan draws the row.
    facets: FacetView | None = None


class SectionHeldBack(BaseModel):
    """Posts one section would have considered but for their paywall proof.

    `source` is the profile's alias (stable across a rename, and unique per
    paper); `name` is what the reader sees. The count is scoped to this section:
    its feed, its window and the paper's seen set (docs/adr/0070), so it answers
    the question the fill line asks beside it.
    """

    source: str
    name: str
    # A paid post the paper holds no whole copy of.
    paid: int
    # A post whose paywall nobody could check.
    unverified: int


class SectionFill(BaseModel):
    """What one section may spend, spent, and had to choose from.

    The preview turns this into the sentence under the sheet ("2 of 4 pages —
    your sources hold 9 items since 12 October"), which is what separates a quiet
    section from a broken source (`docs/paper-flow-design.md` §5).

    `pages_allowance` is `null` for a section that may take the rest of the
    paper ("as needed", last section only), and `pages_used` counts the pages a
    section starts a unit on — the same rule its allowance is measured by.
    """

    section_key: str
    title: str
    pages_allowance: int | None
    pages_used: int
    # The letter the section begins at, derived after the page is solved. `None`
    # for a quiet section: the paper charges it no page, so there is no map to
    # give (ADR-0047).
    starts_on: str | None = None
    items_placed: int
    # What the section could print before its cap and its pages, under the
    # mode's rules: the window's items in `today`, everything still held in
    # `fullest`.
    items_available: int
    quiet: bool
    # What this section would have printed, but could not prove printable.
    held_back: list[SectionHeldBack] = []


class QuietSection(BaseModel):
    """A section that printed nothing, and the sentence that says so."""

    section_key: str
    title: str
    empty: str


class EditionNote(BaseModel):
    """A quiet section's line, where the composer charged it (ADR-0047).

    A note is not an item: it names the section, the sentence the section itself
    carries, and the page and row it takes. The renderer draws it there and
    measures nothing, the same rule every other row follows.
    """

    section_key: str
    title: str
    text: str
    page: str
    row: int


class EditionDetailResponse(BaseModel):
    id: str
    profile_id: str
    number: int
    composed_at: datetime
    status: str
    frozen_layout: dict[str, object]
    frozen_sources: dict[str, object]
    cut_window_count: int
    cut_seen_count: int
    items: list[EditionItemEntry]
    # Sections the layout had that this edition printed nothing for. No band and
    # no page was spent on them; the page says so instead.
    quiet_sections: list[QuietSection] = Field(default_factory=list)
    # The same quiet sections as a line each, with the page and row they print
    # on. Absent for an edition composed before notes existed.
    notes: list[EditionNote] = Field(default_factory=list)
    # The page the edition was composed for, frozen with it.
    page_count: int | None = None
    geometry: dict[str, object] | None = None
    type_spec: dict[str, object] | None = None
    composer_version: str | None = None
    # The rows the plan reserved for the index line (`pages[].index.rows`); `null` when it
    # states none, and then the reader counts them itself (`TASK-DK0351`).
    plan_index_rows: int | None = None
    # The reader's clearing generations when this detail was read (slice D):
    # act writes present them back, and a forget since then fences them out.
    # `paper_generation` is scoped to this edition's paper.
    read_generation: int = 0
    paper_generation: int = 0


class EditionPreviewResponse(EditionDetailResponse):
    """An edition the composer has drawn but not written.

    The same shape as a stored edition, so the reader's own components draw it.
    `id` is empty, `number` is 0, and `status` is `preview`. `ms` is how long the
    plan took, so the page can decide whether a preview is affordable.
    """

    ms: int
    # Which question this preview answered: `today` (window and seen set as
    # authored), `fullest` (both off, every cap kept, real items only) or
    # `sketch` (the allowance met with sample type).
    mode: str = "today"
    fill: list[SectionFill] = Field(default_factory=list)
    # A shape that needs more paper than any paper holds stops at the ceiling
    # instead of being refused: the drawing is honest, and `ceiling_cuts` says
    # how many stories the last page could not take.
    page_ceiling: int
    ceiling_cuts: int = 0
    # A curated paper's plan, inline, for the frame it counts its pages on (ADR-0089 §6):
    # the plan *is* the page, so the preview draws it with no edition to ask. `None` for a
    # legacy preview; the whole set of frames is refused as too big to carry inline.
    page_plans: dict[str, object] | None = None


class EditionCutEntry(BaseModel):
    section_key: str
    item_id: str | None = None
    item_version_id: str | None = None
    source_id: str | None = None
    title: str | None = None
    url: str | None = None
    reasons: list[dict[str, object]]


class EditionCutsResponse(BaseModel):
    items: list[EditionCutEntry]
