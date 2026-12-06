"""The picture census: how many pictures an edition owns, offers, measures and prints.

A paper looks flat when its pictures never reach the negotiation, before any taste call
(TASK-DK0556). This counts every stage so the aim is a number: what the material holds, what
the beat negotiation is offered today, what the scene gate refuses and why, and how large the
biggest printed picture is. The material is counted by `flow/picture_offer`, the one offer.

Read only. It composes nothing the paper does not already compose, and it states counts, not
verdicts: a stage that shrinks is a finding for the milestone that owns it.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.frame import Frame
from app.curated.contracts.page_plan import PagePlan
from app.curated.flow.beat.gates import scene_gate
from app.curated.flow.beat.offer import edition_stills
from app.curated.flow.beat.pool import BeatStill
from app.curated.flow.picture_offer import pictures_of_all


@dataclass(frozen=True)
class Census:
    """One edition's pictures by stage. Each stage names what it counts."""

    items: int
    #: Pictures the material holds: an item's own picture and its body stills, once per address.
    material: int
    material_top: int
    material_body: int
    #: What the beat negotiation is offered today (body stills of the ordered stories).
    offered_to_beat: int
    #: Of the material, the pictures the engine measured (`affordance.measured`).
    measured: int
    #: The scene gate's refusals over the material, by its code and cause.
    refused: Mapping[str, int] = field(default_factory=dict)
    #: Of what the beat is offered today, the pictures the scene gate lets through.
    usable_offered: int = 0
    #: Of the pictures the gate lets through, those whose story the plan orders: the rest sit in
    #: desks' rows (a video's thumbnail) and meet no beat.
    usable_in_order: int = 0
    #: Pictures printed (one per primitive) and the largest as a share of its page's area.
    printed: int = 0
    largest_share: float = 0.0
    largest_page: int | None = None
    #: The critic's findings on the art, by code (an error here is an open art fault).
    art_findings: Mapping[str, int] = field(default_factory=dict)

    @property
    def unoffered(self) -> int:
        """Material the beat never sees: the gap GAP-53 names."""
        return max(0, self.material - self.offered_to_beat)

    def rows(self) -> list[tuple[str, str]]:
        """The census as label and value, in stage order, for a table."""
        refused = ", ".join(f"{code} {count}" for code, count in sorted(self.refused.items()))
        found = ", ".join(f"{code} {count}" for code, count in sorted(self.art_findings.items()))
        return [
            ("items in the pool", str(self.items)),
            (
                "pictures in the material",
                f"{self.material} ({self.material_top} own, {self.material_body} body)",
            ),
            ("offered to the beat today", f"{self.offered_to_beat} of {self.material}"),
            ("measured and usable", f"{self.measured} of {self.material}"),
            ("  of those, in a story the plan orders", str(self.usable_in_order)),
            ("  of those, offered to the beat today", str(self.usable_offered)),
            ("refused by the scene gate", refused or "none"),
            ("printed", str(self.printed)),
            (
                "largest printed picture",
                f"{self.largest_share:.0%} of page {self.largest_page}" if self.printed else "none",
            ),
            ("art findings", found or "none"),
        ]


def _cause(still: BeatStill) -> str:
    reason = scene_gate(still)
    if reason is None:
        return ""
    return f"{reason.code}:{reason.params.get('refusal') or reason.params.get('reason')}"


def census(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    paper: PagePlan | None = None,
    frame: Frame | None = None,
    findings: Sequence[object] = (),
) -> Census:
    """Count one edition's pictures.

    `paper` with its `frame` adds the printed stages; `findings` adds the critic's.
    """
    offers = pictures_of_all(facts.values())
    top = sum(1 for one in offers if one.source == "top")
    offered = edition_stills(facts, plan, set())
    refused: Counter[str] = Counter()
    measured = 0
    ordered = {*plan.order, *([plan.lead] if plan.lead else [])}
    in_order = 0
    for offer in offers:
        still = BeatStill(
            item_id=offer.item_id,
            block_index=offer.block_index if offer.block_index is not None else -1,
            url=offer.url,
            facts=offer.facts,
            salience=0.0,
        )
        cause = _cause(still)
        if cause:
            refused[cause] += 1
        else:
            measured += 1
            in_order += offer.item_id in ordered
    printed = 0
    largest = 0.0
    largest_page: int | None = None
    if paper is not None:
        area = frame.width_px * frame.height_px if frame is not None else 0
        for page in paper.pages:
            for part in page.primitives:
                if part.type != "picture" or part.role == "ground":
                    continue
                printed += 1
                if area:
                    share = (part.w_px * part.h_px) / area
                    if share > largest:
                        largest, largest_page = share, page.n
    art = Counter(
        row.code  # type: ignore[attr-defined]
        for row in findings
        if str(getattr(row, "code", "")).startswith(("art.", "ghost.", "legible.", "ma."))
    )
    return Census(
        items=len(facts),
        material=len(offers),
        material_top=top,
        material_body=len(offers) - top,
        offered_to_beat=len(offered),
        usable_offered=sum(1 for still in offered if scene_gate(still) is None),
        usable_in_order=in_order,
        measured=measured,
        refused=dict(refused),
        printed=printed,
        largest_share=largest,
        largest_page=largest_page,
        art_findings=dict(art),
    )
