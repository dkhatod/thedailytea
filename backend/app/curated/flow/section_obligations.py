"""Verify the hard relationship obligations of a procedural section layout."""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.procedural_section import SectionObligation, reason

from .section_result import BuiltBlock

REQUIRED_PARTS = {
    "release": ("picture", "title", "tracklist", "credit"),
    "article": ("title", "body"),
    "image": ("picture", "caption", "credit"),
    "events": ("timeline",),
}


def _refs(
    ref: str,
    blocks: Sequence[BuiltBlock],
    offsets: dict[str, int],
) -> list[tuple[str, str, tuple[int, int, int, int], int]]:
    source_id, _, part = ref.partition(":")
    found: list[tuple[str, str, tuple[int, int, int, int], int]] = []
    for block in blocks:
        if block.source_id == source_id or block.kind == source_id:
            if part:
                box = block.boxes.get(part)
                if box is None:
                    continue
                found.append((block.source_id, part, box, _first_index(block, box, offsets)))
            else:
                found.append(
                    (
                        block.source_id,
                        "block",
                        (0, 0, 0, 0),
                        offsets[block.source_id],
                    )
                )
    return found


def _first_index(block: BuiltBlock, box: tuple[int, int, int, int], offsets: dict[str, int]) -> int:
    offset = offsets[block.source_id]
    x, y, w, h = box
    for index, primitive in enumerate(block.primitives):
        px, py, pw, ph = primitive.x_px, primitive.y_px, primitive.w_px, primitive.h_px
        if px < x + w and x < px + pw and py < y + h and y < py + ph:
            return offset + index
    return offset


def _overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def _gap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> int:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    vertical = max(by - (ay + ah), ay - (by + bh))
    horizontal = max(bx - (ax + aw), ax - (bx + bw))
    return max(vertical, horizontal)


def check_obligations(
    obligations: Sequence[SectionObligation],
    blocks: Sequence[BuiltBlock],
    offsets: dict[str, int],
) -> list[Reason]:
    """Verify every hard relationship and every block's required members."""
    problems: list[Reason] = []
    for block in blocks:
        required = REQUIRED_PARTS[block.kind]
        missing = [part for part in required if part not in block.boxes]
        if missing:
            problems.append(
                reason(
                    "layout",
                    "block_incomplete",
                    source=block.source_id,
                    kind=block.kind,
                    missing=missing[0],
                )
            )
        ids = {primitive.item_id for primitive in block.primitives if primitive.item_id is not None}
        if ids and ids != {block.source_id}:
            problems.append(
                reason(
                    "layout",
                    "atomic_source_mixed",
                    source=block.source_id,
                    other=sorted(ids - {block.source_id})[0],
                )
            )
            continue
        start = offsets[block.source_id]
        for index, primitive in enumerate(block.primitives):
            if primitive.item_id != block.source_id:
                problems.append(
                    reason(
                        "layout",
                        "atomic_source_split",
                        source=block.source_id,
                        position=start + index,
                    )
                )
                break
    by_kind: dict[str, list[BuiltBlock]] = {}
    for block in blocks:
        by_kind.setdefault(block.kind, []).append(block)
    for obligation in obligations:
        code = obligation.code
        if code == "atomic":
            if obligation.a:
                selected = [
                    block
                    for block in blocks
                    if block.source_id == obligation.a or block.kind == obligation.a
                ]
            else:
                selected = list(blocks)
            for block in selected:
                required = REQUIRED_PARTS[block.kind]
                absent = [part for part in required if part not in block.boxes]
                if absent:
                    problems.append(
                        reason(
                            "layout",
                            "obligation_violated",
                            rule="atomic",
                            a=block.source_id,
                            b=absent[0],
                        )
                    )
            continue

        def known(ref: str) -> bool:
            head = ref.partition(":")[0]
            return any(block.source_id == head or block.kind == head for block in blocks)

        if not (known(obligation.a) and known(obligation.b)):
            continue
        left = _refs(obligation.a, blocks, offsets)
        right = _refs(obligation.b, blocks, offsets)
        if not left or not right:
            problems.append(
                reason(
                    "layout",
                    "obligation_unresolved",
                    rule=code,
                    a=obligation.a,
                    b=obligation.b,
                )
            )
            continue
        left_by_source = {source: (box, index) for source, _part, box, index in left}
        right_by_source = {source: (box, index) for source, _part, box, index in right}
        common = sorted(set(left_by_source) & set(right_by_source))
        pairs: list[tuple[str, tuple[int, int, int, int], int, tuple[int, int, int, int], int]] = []
        if common:
            for source in common:
                lbox, lindex = left_by_source[source]
                rbox, rindex = right_by_source[source]
                pairs.append((source, lbox, lindex, rbox, rindex))
        else:
            for lsource, lbox, lindex in ((s, b, i) for s, _p, b, i in left):
                for _rsource, rbox, rindex in ((s, b, i) for s, _p, b, i in right):
                    pairs.append((lsource, lbox, lindex, rbox, rindex))
        for source, lbox, lindex, rbox, rindex in pairs:
            violated = False
            if code == "before":
                violated = lindex >= rindex
            elif code == "together":
                if lindex >= rindex:
                    violated = True
                else:
                    gap = _gap(lbox, rbox)
                    if gap < obligation.min_gap_px or (
                        obligation.max_gap_px is not None and gap > obligation.max_gap_px
                    ):
                        violated = True
            elif code == "subordinate":
                if rbox[1] < lbox[1] + lbox[3]:
                    violated = True
                else:
                    gap = rbox[1] - (lbox[1] + lbox[3])
                    if gap < obligation.min_gap_px or (
                        obligation.max_gap_px is not None and gap > obligation.max_gap_px
                    ):
                        violated = True
            elif code == "protected":
                gap = _gap(lbox, rbox)
                if _overlap(lbox, rbox) or gap < obligation.min_gap_px:
                    violated = True
            if violated:
                problems.append(
                    reason(
                        "layout",
                        "obligation_violated",
                        rule=code,
                        a=obligation.a,
                        b=obligation.b,
                        source=source,
                    )
                )
    return problems
