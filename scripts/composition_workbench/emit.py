"""Emit experiment results as edition documents the production reader can draw.

The workbench does not need its own renderer if the reader can draw its output.
`PlacedSheet.svelte` already draws a frozen page from stored placements and
measures nothing, so the honest test of an experiment is: emit placements, open
them in the reader, and look.

Row counts come from the production measurer (`backend/app/composition/measure.py`)
rather than the experiment's own estimate. That is deliberate: the experiment
decides *which page each block is on*, and the production measurement decides how
tall it prints. When those disagree, the sheet overflows in the reader and the
disagreement is visible instead of being papered over.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.composition.measure import ROLES, BlockItem, Measurer, Role
from app.composition.sheet import PageGeometry
from app.composition.typography import TypeSpec

from .model import Item, Scenario
from .results import ExperimentResult, Segment, page_ref

_NAMESPACE = uuid.UUID("6f9619ff-8b86-d011-b42d-00c04fc964ff")

SECTION_SPAN = 12


# The page's soft bottom (`backend/app/composition/page_bounds.py`): a page may
# end this many rows short and still read as finished. Beyond it, the sheet is
# simply not filled, which is what a reader sees as blank paper.
from app.composition.page_bounds import STRIP_ROWS as SOFT_BOTTOM_ROWS  # noqa: E402


def page_fill(
    document: dict[str, Any], *, rows_per_page: int, strip_rows: int = SOFT_BOTTOM_ROWS
) -> dict[str, Any]:
    """How much of each page the experiment actually used.

    Read from the emitted document, so it cannot disagree with what the reader
    draws. The last page is exempt: the paper is allowed to end short. Every
    other page, including a continuation, must reach within `strip_rows` of the
    bottom (docs/paper-design §6; `page_check.py` skips continuations, which is
    why an abandoned story leaves half a sheet and nothing says so).
    """
    used: dict[str, int] = {}
    for entry in document["items"]:
        bottom = int(entry["row"]) + int(entry["row_span"])
        used[entry["page"]] = max(used.get(entry["page"] or "", 0), bottom)
    pages = list(used)
    last = pages[-1] if pages else None
    short = [
        {"page": page, "used": bottom, "blank": rows_per_page - bottom}
        for page, bottom in used.items()
        if page != last and bottom < rows_per_page - strip_rows
    ]
    # A placement can be taller than the sheet it sits on. The production solver
    # refuses such a plan (`page_check.grid_rows`), but an experiment that measures
    # with a different model than it draws with can still emit one, and the reader
    # then paints past the foot of the page. Reporting it as fill (a negative
    # blank) hid it: one page in a 24-page control run printed 46 rows of a
    # 39-row page and nothing but the browser said so.
    over: dict[str, int] = {}
    for entry in document["items"]:
        bottom = int(entry["row"]) + int(entry["row_span"])
        if bottom > rows_per_page:
            over[str(entry["page"])] = max(over.get(str(entry["page"]), 0), bottom)
    return {
        "rows_per_page": rows_per_page,
        "pages": len(used),
        "short": sorted(short, key=lambda item: item["blank"], reverse=True),
        "blank_rows": sum(max(0, rows_per_page - bottom) for bottom in used.values()),
        "wasted_outside_last": sum(item["blank"] for item in short),
        "over": [
            {"page": page, "bottom": bottom, "excess": bottom - rows_per_page}
            for page, bottom in sorted(over.items())
        ],
    }


def page_rows() -> int:
    """How many rows of type one page holds, per the page contract.

    Every experiment paginates to this number, and the reader's sheet is the same
    height. Deriving it from `PageGeometry`/`TypeSpec` is the only way the two
    cannot disagree; a convenience default (58) made every workbench page 33%
    taller than the paper and every placement clipped its own overflow.
    """
    geometry = PageGeometry()
    return geometry.rows_per_page(TypeSpec().leading_px)


def _block_item(scenario: Scenario, item: Item, *, plate: bool = True) -> BlockItem:
    """The unit as the plan measured it.

    A page whose plan dropped the promoted plate must be *measured* and *drawn*
    without it. The version id names the treatment because the measurer caches
    rows by it: a no-plate measurement sharing an id with the plate one would
    draw the plate's rows on a page that has no plate (581,396 paginations taught
    me to look at the id before the arithmetic).
    """
    return BlockItem(
        item_version_id=uuid.uuid5(
            _NAMESPACE, f"{scenario.name}:{item.id}:{'plate' if plate else 'text'}"
        ),
        text="\n\n".join(str(block.get("text", "")) for block in item.body),
        blocks=tuple(dict(block) for block in item.body),
        title=item.title,
        summary=item.deck,
        byline=item.byline,
        source=item.source,
        image_url=item.image if plate else None,
    )


def _derived_plan(
    measurer: Measurer,
    block_item: BlockItem,
    segment: Segment,
    span: int,
    role: Role,
    plated: bool,
) -> dict[str, Any]:
    """The drawing the emitter computes for an experiment that names none.

    Kept beside `edition_document` because it is *its* answer, not the
    experiment's: the plate decision, the model that charged the rows, and the
    runs the reader follows.
    """
    display: dict[str, Any] = {
        "unit": segment.role,
        "look": "brief" if _brief(segment) else "story",
        # What the reader draws, not how the page was measured: a continuation
        # never draws the plate, and a cover the contract refuses to promote never
        # draws one either.
        "plate": (
            segment.plate
            if segment.plate is not None
            else measurer.plate(block_item, span, role)
        ),
        # The model that charged this placement's rows. Two placements on one page
        # may disagree: an unplated continuation and a plated opening. Exposed so
        # the review instrument can compare plan, emission and reader per
        # placement instead of per page.
        "plate_model": plated,
        # The drawing plan. Without it the reader re-breaks the text itself and
        # clips the placement, so the page looks like it fits while hiding the end
        # of the story.
        "runs": measurer.runs(block_item, segment.block_start, segment.block_end, span, role),
    }
    # A brief prints the headline and body the composer clipped, never the full
    # text: the contract charges two lines and the rail draws two.
    display.update(measurer.display(block_item, role, span))
    if segment.summary:
        # A pointer is allowed to clip (ADR-0065, proposed): the story it names
        # prints in full on a later page. The pointer names that page so the
        # excerpt is identifiable and can be followed.
        display["summary"] = True
        if segment.pointer:
            display["pointer"] = segment.pointer
    return display


def edition_document(
    result: ExperimentResult,
    scenario: Scenario,
    *,
    rows_per_page: int,
) -> dict[str, Any]:
    """One experiment as an edition the reader's page components accept."""
    geometry = PageGeometry()
    spec = TypeSpec()
    leading = spec.leading_px
    capacity = geometry.rows_per_page(leading)
    measurer = Measurer(geometry, spec)

    sections = [
        {
            "key": section.key,
            "title": section.title,
            "span": SECTION_SPAN,
            "style": section.style,
            "blocks": [{"key": block.key, "style": block.style} for block in section.blocks],
        }
        for section in scenario.sections
    ]
    section_of = {
        item_id: section.key for section in scenario.sections for item_id in section.item_ids
    }
    block_of = {
        item_id: block.key
        for section in scenario.sections
        for block in section.blocks
        for item_id in block.item_ids
    }

    entries: list[dict[str, Any]] = []
    # Position is unique within a section and follows reading order: the page
    # components key their rows by `section:position`.
    positions: dict[str, int] = {}
    for page in result.pages:
        row = 0
        for segment in page.segments:
            item = scenario.item(segment.item_id)
            # Two questions, and conflating them cost a page thirteen rows. *Which
            # model measured this page* is the page's answer and applies to every
            # segment on it, continuations included: their rows were charged by the
            # same model, so measuring them the other way draws a taller page than
            # the plan reserved. *Does this placement draw a plate* is the
            # segment's answer, and a continuation never does.
            plated = True if segment.plate_model is None else segment.plate_model
            block_item = _block_item(scenario, item, plate=plated)
            placed = segment.rect
            # An experiment that already has a drawing plan keeps it. The
            # production control reads the solver's measured placement; measuring it
            # again here gave one placement 46 rows on a 39-row page and painted
            # past the foot of the sheet, because the two used different models.
            own = segment.display if segment.display and "runs" in segment.display else None
            # A shaped page names the region; a run does not. Either way the
            # measured height is what prints, so a region the experiment sized
            # too small overflows in the reader instead of being tidied away.
            span = (
                placed.span
                if placed
                else (segment.span if segment.layout == "support-brief" else SECTION_SPAN)
            )
            charged = measurer.rows(block_item, span, _role_for(segment.role))
            height = (
                placed.rows
                if own is not None and placed is not None
                else charged_height(
                    block_item.blocks,
                    charged,
                    segment.block_start,
                    segment.block_end,
                    clearance=True,
                )
            )
            role = _role_for(segment.role)
            if own is not None:
                # Publish the experiment's own plan. One placement, one drawing:
                # a second opinion here is a page nobody printed.
                display: dict[str, Any] = dict(own)
            else:
                display = {}
            if own is None:
                display.update(_derived_plan(measurer, block_item, segment, span, role, plated))
            section_key = section_of.get(item.id, scenario.sections[0].key)
            positions[section_key] = positions.get(section_key, 0) + 1
            entries.append(
                {
                    "item_id": item.id,
                    "type": "article",
                    "title": item.title,
                    "url": None,
                    "source": item.source,
                    "author": item.byline,
                    "summary": item.deck,
                    "body": [dict(block) for block in item.body],
                    "image": (
                        {
                            "url": item.image,
                            "width": item.image_width,
                            "height": item.image_height,
                        }
                        if item.image
                        else None
                    ),
                    "reasons": [],
                    "section_key": section_key,
                    "position": positions[section_key],
                    "page": page_ref(page.number),
                    "row": placed.row if placed else min(row, capacity - 1),
                    "col": placed.col if placed else 0,
                    "col_span": span,
                    "row_span": height,
                    "lines": height,
                    "block_key": block_of.get(item.id),
                    "role": "main",
                    "part": segment.part,
                    "parts": segment.parts,
                    "block_start": segment.block_start,
                    "block_end": segment.block_end,
                    "display": display,
                }
            )
            row += height

    return {
        "number": 1,
        "composed_at": datetime.now(UTC).isoformat(),
        "status": "ready",
        "frozen_layout": {"schema": 3, "name": f"workbench · {result.name}", "sections": sections},
        "frozen_sources": {},
        "items": entries,
        "quiet_sections": [],
        "page_count": len(result.pages),
        "geometry": geometry.to_json(),
        "type_spec": spec.to_json(),
        "composer_version": f"workbench:{result.name}",
        "cuts": [],
        "workbench": {
            "experiment": result.name,
            "label": result.label,
            "caveat": result.caveat,
            "decisions": list(result.decisions),
            "metrics": result.metrics,
            "warnings": list(result.warnings),
            "omissions": [
                {
                    "item_id": omission.item_id,
                    "code": omission.code,
                    "detail": omission.detail,
                    "block_start": omission.block_start,
                    "block_end": omission.block_end,
                }
                for omission in result.omissions
            ],
            "pages": len(result.pages),
            "rows_per_page": rows_per_page,
            "shapes": [
                {
                    "number": page.number,
                    "shape": page.shape,
                    "regions": [
                        {
                            "item": segment.item_id,
                            "row": segment.rect.row,
                            "col": segment.rect.col,
                            "span": segment.rect.span,
                            "rows": segment.rect.rows,
                        }
                        for segment in page.segments
                        if segment.rect is not None
                    ],
                }
                for page in result.pages
                if page.shape
            ],
        },
    }


def charged_height(
    blocks: Any, rows: tuple[int, ...], start: int, end: int, *, clearance: bool = True
) -> int:
    """The rows a placement costs: its blocks, plus the gap the reader closes it with.

    The reader ends a text run with its paragraph gap, which the per-block rows do
    not carry past the last block. Charging it here — in one place — keeps the
    experiment that reserves the space and the document that draws it in step
    (a placement measured 338 px and drawn at 348 px on page A4 of `shapes`).
    """
    height = max(1, sum(rows[start : end + 1]))
    return height + (_trailing_clearance(blocks, end) if clearance else 0)


def _trailing_clearance(blocks: Any, end: int) -> int:
    """One row when the printed range ends in body text, else none."""
    if not blocks or end < 0 or end >= len(blocks):
        return 0
    last = blocks[end]
    kind = last.get("kind") if isinstance(last, dict) else None
    return 1 if kind in {"paragraph", "list", "quote"} else 0


def _role_for(role: str) -> Any:
    """The production role a segment prints at, for measurement only."""
    if role in ROLES:
        return ROLES[role]
    return ROLES["brief"] if role in {"support", "rail"} else ROLES["story"]


def _brief(segment: Any) -> bool:
    return segment.layout == "support-brief" or segment.role in {"support", "brief", "rail"}


def write_run(
    out: Path,
    scenario: Scenario,
    results: dict[str, ExperimentResult],
    problems: dict[str, list[str]],
    *,
    rows_per_page: int,
    families: dict[str, str] | None = None,
) -> Path:
    """Write one index plus one edition document per experiment."""
    editions = out / "editions"
    editions.mkdir(parents=True, exist_ok=True)
    art = out / "art"
    art.mkdir(parents=True, exist_ok=True)
    for name, svg in _synthetic_art(scenario).items():
        path = art / f"{name}.svg"
        path.write_text(svg)
        path.chmod(0o600)
    experiments: list[dict[str, Any]] = []
    for name, result in results.items():
        document = edition_document(result, scenario, rows_per_page=rows_per_page)
        path = editions / f"{name}.edition.json"
        path.write_text(json.dumps(document, default=str))
        path.chmod(0o600)
        experiments.append(
            {
                "name": name,
                "label": result.label,
                "caveat": result.caveat,
                "status": result.status,
                "pages": len(result.pages),
                "placements": len(document["items"]),
                "problems": problems.get(name, []),
                "decisions": list(result.decisions),
                "metrics": result.metrics,
                "warnings": list(result.warnings),
                "edition": f"editions/{name}.edition.json",
                "family": (families or {}).get(name, ""),
                "fill": page_fill(document, rows_per_page=rows_per_page),
            }
        )
    index = out / "index.json"
    index.write_text(
        json.dumps(
            {
                "scenario": {
                    "name": scenario.name,
                    "blurb": scenario.blurb,
                    "origin": scenario.origin,
                    "stories": len(scenario.all_item_ids()),
                    "sources": scenario.source_count,
                    "sections": len(scenario.sections),
                },
                "generated_at": datetime.now(UTC).isoformat(),
                "experiments": experiments,
            },
            indent=2,
        )
    )
    index.chmod(0o600)
    return index


def _synthetic_art(scenario: Scenario) -> dict[str, str]:
    """The abstract SVG for every `art://` picture the scenario uses.

    A data URI is simpler, but the reader allows only http(s) URLs
    (`safeHref`), so synthetic art is served by the dev workbench route instead.
    """

    names: set[str] = set()
    for item in scenario.items.values():
        for url in (item.image, *(block.get("url") for block in item.body)):
            if isinstance(url, str) and url.startswith("art://"):
                names.add(url.removeprefix("art://"))
    return {name: _svg_for(name) for name in sorted(names)}


def _svg_for(name: str) -> str:
    from urllib.parse import unquote

    from .render import _art

    data = _art(name)
    return unquote(data.split(",", 1)[1])
