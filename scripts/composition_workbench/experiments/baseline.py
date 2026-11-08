"""The production layout solver, run on an already-selected set of items.

This experiment answers one question honestly: *what does today's solver do with
this material?* It is the layout stage only — selection, ranking and the reader's
saved choices are not re-run here — and the pages are drawn by the workbench
renderer, not by the production Svelte reader. Those two limits are stated in the
result's caveat so a comparison cannot quietly claim more.
"""

from __future__ import annotations

import uuid
from typing import Any

from app.composition.errors import EditionPageLimitError
from app.composition.layout import (
    Block,
    BlockItem,
    PageGeometry,
    Section,
    item_text,
    place,
)
from app.composition.typography import TypeSpec

from ..model import Scenario
from ..results import COMPOSED, REFUSED, ExperimentResult, Omission, Page, Segment

NAME = "production-solver"

_NAMESPACE = uuid.UUID("6f9619ff-8b86-d011-b42d-00c04fc964ff")

#: One span per block, per section: full width. `solve` would choose an
#: arrangement itself, which would compare one editorial choice against an
#: arbitrary one; this experiment shows what the solver does with the material as
#: given.
_PATTERN = 12


def _version(scenario: Scenario, item_id: str) -> uuid.UUID:
    return uuid.uuid5(_NAMESPACE, f"{scenario.name}:{item_id}")


def _block_item(scenario: Scenario, item_id: str) -> BlockItem:
    item = scenario.item(item_id)
    return BlockItem(
        item_version_id=_version(scenario, item_id),
        text=item_text(item.title, {"body": [dict(block) for block in item.body]}),
        blocks=tuple(dict(block) for block in item.body),
        title=item.title,
        summary=item.deck,
        byline=item.byline,
        source=item.source,
        image_url=item.image,
    )


def compose(scenario: Scenario) -> ExperimentResult:
    sections = [
        Section(
            key=section.key,
            pages=None,
            blocks=tuple(
                Block(
                    key=block.key,
                    items=tuple(_block_item(scenario, item_id) for item_id in block.item_ids),
                    style=block.style,
                )
                for block in section.blocks
            ),
        )
        for section in scenario.sections
    ]
    try:
        plan = place(
            sections=sections,
            geometry=PageGeometry(),
            type_spec=TypeSpec(),
            spans=[[_PATTERN for _ in section.blocks] for section in scenario.sections],
            masthead=True,
            # The workbench draws a shape and reports what it lost (ADR-0051).
            # Refusing here would hide the only interesting fact: which stories
            # the paper could not hold.
            allow_ceiling_loss=True,
        )
    except EditionPageLimitError:
        # The solver's own policy, reported as a result rather than a crash: a
        # paper over the page limit is not laid out at all. That is a real
        # comparison point, and the workbench shows it instead of hiding it.
        return ExperimentResult(
            name=NAME,
            label="Production solver (layout stage)",
            caveat=(
                "The solver refused this material under the edition page limit, so "
                "there are no pages to compare. This is the solver's policy, not a "
                "renderer failure."
            ),
            pages=(),
            warnings=(
                "The production solver refused the paper: it exceeds the edition page limit.",
                "Reduce the stories per section, or split them across more sections, then re-run.",
            ),
            metrics={"page_count": 0, "placements": 0},
            status=REFUSED,
        )

    by_version = {_version(scenario, item_id): item_id for item_id in scenario.all_item_ids()}
    order: dict[str, int] = {}
    for placement in plan.placements:
        order.setdefault(placement.page, len(order) + 1)

    grouped: dict[str, list[Segment]] = {page: [] for page in order}
    for placement in plan.placements:
        item_id = by_version.get(placement.item_version_id)
        if item_id is None:  # pragma: no cover - the solver only places our items
            continue
        display: dict[str, Any] = dict(placement.display)
        grouped[placement.page].append(
            Segment(
                item_id=item_id,
                block_start=placement.block_start,
                block_end=placement.block_end,
                layout="solver-story",
                role=str(display.get("unit") or "story"),
                span=placement.col_span,
                note=placement.block_key,
            )
        )

    pages = tuple(
        Page(number=number, segments=tuple(grouped[page_ref]), note=page_ref)
        for page_ref, number in order.items()
    )

    printed: dict[str, list[int]] = {}
    for page in pages:
        for segment in page.segments:
            printed.setdefault(segment.item_id, []).extend(
                range(segment.block_start, segment.block_end + 1)
            )
    omissions = tuple(
        omission
        for cut in plan.cuts
        for omission in _omissions_for(cut, scenario, by_version, printed)
    )
    decisions = [
        f"{len(plan.placements)} placements across {len(order)} pages",
        f"{len(plan.cuts)} cuts reported by the solver",
        "one full-width block per authored block; the solver's own arrangement was not used",
    ]
    decisions.extend(f"note: {_note_text(note)}" for note in plan.notes)
    return ExperimentResult(
        name=NAME,
        label="Production solver (layout stage)",
        caveat=(
            "Runs today's solver on items that are already selected and assigned to "
            "sections, then draws them with the workbench renderer. Selection, ranking "
            "and the production reader are not exercised. Ceiling losses are allowed "
            "and reported as omissions rather than refusing the shape (ADR-0051)."
        ),
        pages=pages,
        omissions=omissions,
        decisions=tuple(decisions),
        metrics={"page_count": plan.page_count, "placements": len(plan.placements)},
        status=COMPOSED,
    )


def _omissions_for(
    cut: Any,
    scenario: Scenario,
    by_version: dict[uuid.UUID, str],
    printed: dict[str, list[int]],
) -> list[Omission]:
    """Turn a solver cut into the exact source blocks the paper did not print.

    The solver records a cut when a story stops partway: the reader saw the
    opening and the tail never ran. Reporting that as a whole-story omission both
    hides the tail and looks, to the checks, like the story printed twice. The
    complement of the printed indices is the honest range, split into contiguous
    runs so no omitted range claims a block that did print.
    """
    item_id = by_version.get(cut.item_version_id, str(cut.item_version_id))
    params = dict(getattr(cut, "params", {}) or {})
    detail = ", ".join(f"{key}={value}" for key, value in sorted(params.items())) or "no detail"
    seen = set(printed.get(item_id, []))
    if item_id not in scenario.items or not seen:
        return [Omission(item_id=item_id, code=cut.code, detail=detail)]
    body_length = len(scenario.item(item_id).body)
    absent = [index for index in range(body_length) if index not in seen]
    if not absent:
        return [Omission(item_id=item_id, code=cut.code, detail=detail)]
    return [
        Omission(
            item_id=item_id,
            code=cut.code,
            detail=f"printed {min(seen)}..{max(seen)}; {detail}",
            block_start=start,
            block_end=end,
        )
        for start, end in _runs(absent)
    ]


def _runs(indices: list[int]) -> list[tuple[int, int]]:
    """Split a sorted index list into contiguous `(start, end)` runs."""
    runs: list[tuple[int, int]] = []
    for index in indices:
        if runs and index == runs[-1][1] + 1:
            runs[-1] = (runs[-1][0], index)
        else:
            runs.append((index, index))
    return runs


def _note_text(note: object) -> str:
    return str(getattr(note, "text", note))
