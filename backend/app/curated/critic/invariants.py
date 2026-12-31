"""Canonical deterministic layout invariants, read from the emitted plan.

The one entrypoint is `check_invariants`; the checks live in the sibling
`invariant_*` modules so each file stays inside the module budget. It reads only the
contracts and the critic's geometry/reading helpers, never the flow.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style

from .invariant_identity import _item_once, _picture_once, _text_repeat
from .invariant_layout import (
    _band,
    _continuation,
    _measured_text,
    _space_fill,
    _title_policy,
)
from .invariant_model import (
    BLIND_COLUMN_BALANCE_RATIO,
    BLIND_INTERIOR_GAP_SHARE,
    INVARIANT_CODES,
    InvariantFinding,
    InvariantOutcome,
    _finding,
)
from .invariant_truth import _colophon, _contents, _furniture, _gallery, _order
from .rules.rule_finding import Context

__all__ = [
    "BLIND_COLUMN_BALANCE_RATIO",
    "BLIND_INTERIOR_GAP_SHARE",
    "INVARIANT_CODES",
    "InvariantFinding",
    "InvariantOutcome",
    "check_invariants",
    "frame_parity",
]


def check_invariants(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
) -> InvariantOutcome:
    """Every canonical invariant this frame's plan earns, as structured findings."""
    ctx = Context.of(plan, editorial, facts, style)
    findings: list[InvariantFinding] = []
    _item_once(ctx, findings)
    _picture_once(ctx, findings)
    _text_repeat(ctx, findings)
    _continuation(ctx, findings)
    _band(ctx, findings)
    _title_policy(ctx, findings)
    _measured_text(ctx, findings)
    _space_fill(ctx, findings)
    _gallery(ctx, findings)
    _contents(ctx, findings)
    _colophon(ctx, findings)
    _furniture(ctx, findings)
    _order(ctx, findings)
    return InvariantOutcome(
        frame=plan.frame_id,
        pages=len(plan.pages),
        findings=tuple(
            sorted(
                findings,
                key=lambda one: (
                    one.code,
                    one.page or 0,
                    str(sorted(one.params.items())),
                ),
            )
        ),
    )


def frame_parity(style: Style, measured: Sequence[str]) -> tuple[InvariantFinding, ...]:
    """Report every frame the style declares that this run did not measure."""
    needed = tuple(frame.frame_id for frame in style.frames)
    seen = set(measured)
    return tuple(
        _finding(
            "frames.parity",
            None,
            frame_id,
            value=0,
            threshold=1,
            check="missing_frame",
            expected=frame_id,
        )
        for frame_id in needed
        if frame_id not in seen
    )
