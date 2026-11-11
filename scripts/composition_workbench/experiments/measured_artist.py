"""Measured geometry probes for the three artist directions.

These are not the art-study renderer. They use the production layout stage and
its text/image measurer with three width recipes, then expose its rectangles to
the workbench reader. The reader cannot yet draw the proposed colour fields or
edition-wide voice; geometry is only a first, deliberately limited comparison.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.composition.errors import EditionPageLimitError
from app.composition.layout import Block, PageGeometry, Section, place
from app.composition.typography import TypeSpec

from ..model import Scenario
from ..results import COMPOSED, REFUSED, ExperimentResult, Page, Rect, Segment, block_role
from .baseline import _block_item, _omissions_for, _version


@dataclass(frozen=True, slots=True)
class MeasuredArtist:
    NAME: str
    LABEL: str
    lead_width: int
    story_width: int
    brief_width: int
    CAVEAT: str = (
        "Measured layout-stage geometry over preselected synthetic material. The artistic "
        "colour fields, image/title pairing and edition voice are not represented by these "
        "placements. The production reader must still be checked for overflow; this is not "
        "evidence of production selection, accessible reading order or a complete visual style."
    )

    def spans(self, scenario: Scenario) -> list[list[int]]:
        return [
            [
                self.lead_width
                if block.style == "lead"
                else self.brief_width
                if block.style in {"brief", "rail", "compact"}
                else self.story_width
                for block in section.blocks
            ]
            for section in scenario.sections
        ]

    def compose(self, scenario: Scenario) -> ExperimentResult:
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
                spans=self.spans(scenario),
                masthead=True,
                allow_ceiling_loss=True,
            )
        except EditionPageLimitError:
            return ExperimentResult(
                name=self.NAME,
                label=self.LABEL,
                caveat=self.CAVEAT,
                pages=(),
                warnings=("The layout stage refused this edition at the page ceiling.",),
                status=REFUSED,
            )
        by_version = {_version(scenario, item_id): item_id for item_id in scenario.all_item_ids()}
        styles = {
            item_id: block.style
            for section in scenario.sections
            for block in section.blocks
            for item_id in block.item_ids
        }
        page_order: dict[str, int] = {}
        grouped: dict[str, list[Segment]] = {}
        for placement in plan.placements:
            page_order.setdefault(placement.page, len(page_order) + 1)
            item_id = by_version[placement.item_version_id]
            role = block_role(styles[item_id])
            grouped.setdefault(placement.page, []).append(
                Segment(
                    item_id=item_id,
                    block_start=placement.block_start,
                    block_end=placement.block_end,
                    layout="support-brief" if role == "brief" else "solver-story",
                    role=role,
                    span=placement.col_span,
                    part=placement.part,
                    parts=placement.parts,
                    note=placement.block_key,
                    rect=Rect(placement.row, placement.col, placement.col_span, placement.row_span),
                )
            )
        pages = tuple(
            Page(number=number, segments=tuple(grouped[ref]), note=ref)
            for ref, number in page_order.items()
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
        return ExperimentResult(
            name=self.NAME,
            label=self.LABEL,
            caveat=self.CAVEAT,
            pages=pages,
            omissions=omissions,
            decisions=(
                f"Authored lead, story, and brief widths: {self.lead_width}, "
                f"{self.story_width}, {self.brief_width} columns.",
                "The layout stage measures and places each block at its chosen span.",
            ),
            status=COMPOSED,
        )


EXPERIMENTS = {
    variant.NAME: variant
    for variant in (
        MeasuredArtist("artist-paired", "Paired impression — measured geometry", 8, 12, 4),
        MeasuredArtist("artist-ink", "Printed interruption — measured geometry", 12, 8, 4),
        MeasuredArtist("artist-passage", "Visual passage — measured geometry", 12, 12, 8),
    )
}
