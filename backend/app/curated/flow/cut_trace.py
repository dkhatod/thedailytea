"""The frame's one record of an edited cut, its cap and its settle fingerprint.

Flow reports what it printed; it never re-decides the editor's window. A cap only
moves earlier, so a head that shrinks cannot free room to lengthen the cut again
(ADR-0088 amendment 13 §2, §6).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.curated.contracts.body_cut import BodyCut, CutRule, PrintedBody, cut_id
from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, LedgerNumber
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import (
    floor_quarter,
    printed_words_by_item,
    reading_minutes,
)
from app.curated.contracts.style import Style

from .errors import FlowError


def identity(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    rule: CutRule,
    item_id: str,
    cut: BodyCut,
    frame_id: str,
) -> str:
    """The cut's key in this edition and frame, from facts and style."""
    item = facts[item_id]
    return cut_id(
        edition_id=plan.edition_id,
        frame_id=frame_id,
        item_id=item_id,
        item_version_id=item.version_id,
        kind=cut.kind,
        end_block=cut.end_block,
        break_after=cut.break_at.after_block if cut.break_at is not None else None,
        rule=rule,
    )


def numbers(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame_id: str,
) -> dict[str, LedgerNumber]:
    """The two keyed figures each edited cut in this frame may print."""
    out: dict[str, LedgerNumber] = {}
    for feature in plan.features:
        cut = feature.cut
        if cut is None or cut.kind != "at_break":
            continue
        key = identity(plan, facts, style.body_cut, feature.item_id, cut, frame_id)
        for suffix, value in (
            ("printed", floor_quarter(cut.body_words / style.words_per_minute)),
            ("total", float(reading_minutes(cut.total_words) or 0)),
        ):
            number = LedgerNumber(
                key=f"item.{feature.item_id}.cut.{key}.{suffix}",
                value=value,
                unit="minutes",
                sitting_minutes=int(plan.ledger.sitting.value),
                item_ids=(feature.item_id,),
            )
            out[number.key] = number
    return out


def bind_numbers(
    plan: EditorialPlan, facts: Mapping[str, ItemFacts], style: Style, frame_id: str
) -> EditorialPlan:
    """Put the frame's cut figures in the ledger before any label is built."""
    found = numbers(plan, facts, style, frame_id)
    if not found or not plan.ledger.numbers:
        return plan
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **found}})
    return plan.model_copy(update={"ledger": ledger})


def record(
    *,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame_id: str,
    feature_id: str,
    end_block: int,
    printed_words: int,
    body_words: int,
    reason: Reason,
) -> PrintedBody:
    """The one body record this frame states, after its atoms are known."""
    feature = next(item for item in plan.features if item.item_id == feature_id)
    cut = feature.cut
    if cut is None:
        raise FlowError("a printed cut has no editor decision")
    key = identity(plan, facts, style.body_cut, feature_id, cut, frame_id)
    printed = plan.ledger.numbers[f"item.{feature_id}.cut.{key}.printed"]
    total = plan.ledger.numbers[f"item.{feature_id}.cut.{key}.total"]
    return PrintedBody(
        edition_id=plan.edition_id,
        frame_id=frame_id,
        item_id=feature_id,
        item_version_id=facts[feature_id].version_id,
        cut_id=key,
        cut=cut,
        end_block=end_block,
        break_at=cut.break_at if end_block == cut.end_block else None,
        printed_words=printed_words,
        body_words=body_words,
        printed_minutes=printed.value,
        printed_number=printed,
        total_number=total,
        reason=reason,
        label_key=cut.label_key,
    )


def fingerprint(record_: PrintedBody, atoms: Iterable[object], scale: float) -> tuple[Any, ...]:
    """What must repeat for a settle pass to be stable; no figure from an earlier pass."""
    return (
        record_.cut_id,
        record_.end_block,
        record_.body_words,
        record_.label_key,
        tuple(str(atom) for atom in atoms),
        scale,
        (record_.printed_number.value, record_.total_number.value),
    )


@dataclass(frozen=True)
class Ratchet:
    """One cut's cap, which may only move to an earlier legal break."""

    breaks: tuple[int, ...]
    cap: int
    passes: tuple[int, ...] = field(default_factory=tuple)

    def try_end(self, end: int) -> Ratchet:
        """Accept a legal earlier end; refuse any attempt to lengthen this cut."""
        if end > self.cap:
            raise FlowError(f"layout.cut.no_fit: cap {self.cap}, attempted end {end}")
        if end not in self.breaks:
            raise FlowError(f"layout.cut.no_fit: cap {self.cap}, attempted end {end}")
        return Ratchet(self.breaks, end, (*self.passes, end))

    def legal_ends(self, upto: int | None = None) -> tuple[int, ...]:
        """Every legal break at or before the current cap, in body order."""
        ceiling = self.cap if upto is None else min(upto, self.cap)
        return tuple(break_ for break_ in self.breaks if break_ <= ceiling)


def records(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame_id: str,
    pages: object,
) -> dict[str, PrintedBody]:
    """One record per edited body this frame actually printed."""
    all_words = printed_words_by_item(pages)  # type: ignore[arg-type]
    body_words = printed_words_by_item(pages, body_only=True)  # type: ignore[arg-type]
    out: dict[str, PrintedBody] = {}
    for feature in plan.features:
        cut = feature.cut
        if cut is None or cut.kind != "at_break" or body_words.get(feature.item_id, 0) == 0:
            continue
        end = max(
            (
                prim.block_index or 0
                for page in pages  # type: ignore[union-attr]
                for prim in page.primitives
                if prim.item_id == feature.item_id
                and (prim.group_id or "").startswith("body:")
            ),
            default=cut.end_block or 0,
        )
        out[feature.item_id] = record(
            plan=plan,
            facts=facts,
            style=style,
            frame_id=frame_id,
            feature_id=feature.item_id,
            end_block=end,
            printed_words=all_words.get(feature.item_id, 0),
            body_words=body_words[feature.item_id],
            reason=Reason(
                kind="editor", code="cut.at_break", params={"after_block": end}
            ),
        )
    return out


def page_fingerprints(
    bodies: Mapping[str, PrintedBody], pages: object, scale: float
) -> tuple[tuple[object, ...], ...]:
    """Only emitted pages state a fingerprint; a refused pass emits none."""
    tails = tuple(
        prim
        for page in pages  # type: ignore[union-attr]
        for prim in page.primitives
        if (prim.group_id or "").startswith("tail")
    )
    return tuple(
        fingerprint(
            body,
            [body.body_words, len(tails)],
            scale,
        )
        for body in bodies.values()
    )
