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
from app.curated.contracts.breaks import state_breaks
from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, LedgerNumber
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import (
    WordAtom,
    floor_quarter,
    printed_atom_words,
    printed_words_by_item,
    reading_minutes,
)
from app.curated.contracts.style import Style

from .placement_errors import FlowError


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


def prefix_words(cut: BodyCut, end_block: int) -> int:
    """The one body counter over the prefix a frame may actually print."""
    editor_end = cut.end_block or end_block
    end_block = min(end_block, editor_end)
    if end_block == editor_end:
        return cut.body_words
    if end_block not in cut.block_indices:
        raise FlowError(f"layout.cut.no_fit: {end_block} is not in the edited cut")
    stop = cut.block_indices.index(end_block) + 1
    atoms = [
        WordAtom(
            words=block.words or 0,
            role="body",
            block_kind=block.kind,
            group_id=f"body:{index}",
        )
        for block, index in zip(cut.blocks[:stop], cut.block_indices[:stop], strict=True)
    ]
    return printed_atom_words(atoms, body_only=True)


def numbers(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame_id: str,
    cut_ends: Mapping[str, int] | None = None,
) -> dict[str, LedgerNumber]:
    """The two keyed figures each edited cut in this frame may print."""
    out: dict[str, LedgerNumber] = {}
    for feature in plan.features:
        cut = feature.cut
        if cut is None or cut.kind != "at_break":
            continue
        key = identity(plan, facts, style.body_cut, feature.item_id, cut, frame_id)
        end = cut_ends.get(feature.item_id, cut.end_block or 0) if cut_ends else cut.end_block or 0
        body_words = prefix_words(cut, end)
        for suffix, value in (
            ("printed", floor_quarter(body_words / style.words_per_minute)),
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
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame_id: str,
    cut_ends: Mapping[str, int] | None = None,
) -> EditorialPlan:
    """Put the frame's cut figures in the ledger before any label is built.

    A re-compose prices the prefix it will print, so no pass states a figure left over
    from a cut the frame no longer prints.
    """
    found = numbers(plan, facts, style, frame_id, cut_ends=cut_ends)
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
    # The figure is the words this page printed, from the one counter, not a pre-pass
    # estimate: a head, a record and the ledger may not disagree about one cut's minutes.
    printed = plan.ledger.numbers[f"item.{feature_id}.cut.{key}.printed"].model_copy(
        update={"value": floor_quarter(body_words / style.words_per_minute)}
    )
    total = plan.ledger.numbers[f"item.{feature_id}.cut.{key}.total"]
    editor_end = cut.end_block or end_block
    if end_block < editor_end:
        legal = [
            break_
            for break_ in state_breaks(
                facts[feature_id].body,
                words_per_minute=style.words_per_minute,
                topic_shift_min=style.body_cut.topic_shift_min,
            )
            if break_.after_block == end_block
        ]
        if not legal:
            raise FlowError(f"cut.at_non_break: frame ended at {end_block}, not a scored break")
        break_at = legal[0]
        reason = Reason(
            kind="layout",
            code="layout.cut.shortened",
            params={
                "from_break": editor_end,
                "to_break": end_block,
                "from_words": cut.body_words,
                "to_words": body_words,
                "frame_id": frame_id,
                "cut_id": key,
            },
        )
    else:
        break_at = cut.break_at
    if cut.endings and end_block in cut.endings:
        # The page chose one of the editor's ordered endings; name its rank, never prose.
        reason = Reason(
            kind="layout",
            code="cut.page_fit",
            params={
                "item": feature_id,
                "ending": end_block,
                "rank": cut.endings.index(end_block),
                "body_words": body_words,
                "frame_id": frame_id,
            },
        )
    return PrintedBody(
        edition_id=plan.edition_id,
        frame_id=frame_id,
        item_id=feature_id,
        item_version_id=facts[feature_id].version_id,
        cut_id=key,
        cut=cut,
        end_block=end_block,
        break_at=break_at,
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
        """Every admissible end at or before the cap, in the editor's order."""
        ceiling = self.cap if upto is None else min(upto, self.cap)
        return tuple(break_ for break_ in self.breaks if break_ <= ceiling)


def legal_ends(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    feature_id: str,
) -> tuple[int, ...]:
    """The editor's good endings first; older plans fall back to every legal break."""
    cut = next(item.cut for item in plan.features if item.item_id == feature_id)
    if cut is None or cut.kind != "at_break" or cut.end_block is None:
        return ()
    if cut.endings:
        legal = {
            break_.after_block
            for break_ in state_breaks(
                facts[feature_id].body,
                words_per_minute=style.words_per_minute,
                topic_shift_min=style.body_cut.topic_shift_min,
            )
        }
        return tuple(end for end in cut.endings if end in legal and end <= cut.end_block)
    return tuple(
        break_.after_block
        for break_ in state_breaks(
            facts[feature_id].body,
            words_per_minute=style.words_per_minute,
            topic_shift_min=style.body_cut.topic_shift_min,
        )
        if break_.after_block <= cut.end_block
    )


def too_many_pages(plan: EditorialPlan, style: Style, pages: object) -> tuple[str, ...]:
    """Articles whose printed body crosses more pages than the house allows."""
    out: list[str] = []
    for feature in plan.features:
        if feature.cut is None or feature.cut.kind != "at_break":
            continue
        leader = feature.item_id == plan.lead
        allowed = (
            style.body_cut.lead_max_continuations if leader else style.body_cut.max_continuations
        ) + 1
        used = len(
            {
                page.n
                for page in pages  # type: ignore[union-attr]
                for primitive in page.primitives
                if primitive.item_id == feature.item_id
                and (primitive.group_id or "").startswith("body:")
            }
        )
        if used > allowed:
            out.append(feature.item_id)
    return tuple(out)


def pass_bound(plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> int:
    """Allow every body's cap to move, then allow the recomposed ledger to settle.

    The page cap can lower to a paragraph the editor did not offer, and a page can
    expose one story only after another has moved. Count all body blocks across all
    cuts, not the largest list of offered endings. Two final passes let the last
    move be composed and its fingerprint checked for stability.
    """
    return 2 + sum(
        len(facts[feature.item_id].body) + 1 for feature in plan.features if feature.cut is not None
    )


def lower_caps(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    caps: Mapping[str, int],
    bodies: Mapping[str, PrintedBody],
    *,
    allow_exhausted: bool = False,
) -> dict[str, int]:
    """Move each conflicting cut to the next earlier legal break; never later.

    A cut whose cap cannot move leaves the ratchet's finite set, so the caller must
    refuse with `layout.cut.no_fit` instead of re-composing the same paper for ever.
    """
    out = dict(caps)
    for item_id in bodies:
        breaks = legal_ends(plan, facts, style, item_id)
        if not breaks:
            continue
        feature = next(item for item in plan.features if item.item_id == item_id)
        editor_end = (feature.cut.end_block if feature.cut is not None else None) or bodies[
            item_id
        ].end_block
        cap = out.get(item_id, editor_end)
        ratchet = Ratchet(breaks, cap)
        earlier = [end for end in ratchet.legal_ends() if end < cap]
        if not earlier:
            if allow_exhausted:
                continue
            raise FlowError(
                f"layout.cut.no_fit: cap {cap}, attempted end {bodies[item_id].end_block}"
            )
        # An ordered list runs latest first: its next earlier entry is the first one.
        # Old single-cut plans use the ascending body order and take the nearest break.
        next_end = (
            earlier[0] if tuple(breaks) == tuple(sorted(breaks, reverse=True)) else max(earlier)
        )
        lowered = ratchet.try_end(next_end)
        out[item_id] = lowered.cap
    if out == dict(caps) and not allow_exhausted:
        raise FlowError("layout.cut.no_fit: no earlier legal break remains")
    return out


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
                if prim.item_id == feature.item_id and (prim.group_id or "").startswith("body:")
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
            reason=Reason(kind="editor", code="cut.at_break", params={"after_block": end}),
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
