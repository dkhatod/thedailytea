"""The sequence reading: does one paper move, or print the same page twice?

Method §12 reads a paper at spread resolution: at most two loudness peaks and no adjacent
spreads with the same dominant signature and the same loudness. `Rhythm.pacing` and
`Rhythm.flatness` supply the loudness; the largest non-furniture primitive of each spread
supplies its `type:role` signature. A flat series is a cost, not a failure, and a paper
with no measured spreads is neutral. The structured reason names every number it used.
"""

from __future__ import annotations

from itertools import pairwise

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.score import ContourReading, EditionScore, Loudness

from .piece import FURNITURE
from .rhythm import pacing_of, rhythm

TOLERANCE = 0.0001
MAX_PEAKS = 2


def _signature(plan: PagePlan, numbers: tuple[int, ...]) -> str:
    """The spread's dominant primitive as `type:role`, furniture excluded."""
    by_number = {page.n: page for page in plan.pages}
    primitives = [
        one
        for number in numbers
        for one in by_number[number].primitives
        if one.role not in FURNITURE
    ]
    if not primitives:
        return ""
    dominant = max(primitives, key=lambda one: one.w_px * one.h_px)
    return f"{dominant.type}:{dominant.role}"


def measure(plan: PagePlan) -> tuple[float, int, int, float, tuple[float, ...], int]:
    """Cost, peaks, repeats, flatness, loudness series and measured spread count."""
    measured = rhythm(plan)
    loudness = pacing_of(measured)
    pages = len(loudness)
    signatures = tuple(_signature(plan, spread.pages) for spread in measured.spreads)
    peaks = sum(
        1
        for index in range(1, pages - 1)
        if loudness[index] > loudness[index - 1] and loudness[index] > loudness[index + 1]
    )
    repeats = sum(
        1
        for index in range(pages - 1)
        if signatures[index]
        and signatures[index] == signatures[index + 1]
        and abs(loudness[index] - loudness[index + 1]) <= TOLERANCE
    )
    flat = int(pages > 1 and measured.flatness == 0.0)
    cost = (max(0, peaks - MAX_PEAKS) + repeats + flat) / pages if pages else 0.0
    return cost, peaks, repeats, measured.flatness, loudness, pages


def cost(plan: PagePlan) -> float:
    """The share of measured spreads that carry a flat or repeated contour."""
    return measure(plan)[0]


def bind(score: EditionScore, plan: PagePlan, binding: str) -> EditionScore:
    """Write the measured contour into one ledger, or refuse a stale or false record.

    The predicted reading is a desk-block proxy at a different resolution, so the two are
    never compared as numbers. The owner's hard contour rule is adjacency: two peaks that
    touch are never a paper. A stale identity is refused too. Extra peaks and repeated
    spreads are contour costs in `measure`, not refusals, because peaks are earned.
    """
    cost, peaks, repeats, flatness, loudness, _ = measure(plan)
    defects: list[str] = []
    if score.binding != binding:
        defects.append("binding")
    measured = ContourReading(
        source="measured",
        loudness=tuple(
            Loudness(source="measured", at=index, value=value)
            for index, value in enumerate(loudness)
        ),
        peaks=peaks,
        repeats=repeats,
        flatness=flatness,
        cost=cost,
    )
    loud = [index for index, value in enumerate(loudness) if value >= score.peak_threshold]
    if any(b - a == 1 for a, b in pairwise(loud)):
        defects.append("adjacent_peaks")
    if defects:
        return score.model_copy(
            update={
                "reasons": (
                    *score.reasons,
                    Reason(
                        kind="critic",
                        code="critic.score_binding_mismatch",
                        params={"defects": ",".join(defects), "peaks": peaks},
                    ),
                )
            }
        )
    return score.model_copy(
        update={
            "measured": measured,
            "reasons": (
                *score.reasons,
                Reason(
                    kind="critic",
                    code="critic.sequence",
                    params={
                        "pages": len(loudness),
                        "peaks": peaks,
                        "repeats": repeats,
                        "flatness": flatness,
                        "loudness": ",".join(str(one) for one in loudness),
                    },
                ),
                Reason(
                    kind="critic",
                    code="critic.score_binding",
                    params={"binding": binding[:12], "peaks": peaks, "repeats": repeats},
                ),
            ),
        }
    )


def reason(plan: PagePlan) -> Reason:
    """The contour as a structured reason, with scalar params the style can state."""
    _, peaks, repeats, flatness, loudness, pages = measure(plan)
    return Reason(
        kind="critic",
        code="critic.sequence",
        params={
            "pages": pages,
            "peaks": peaks,
            "repeats": repeats,
            "flatness": flatness,
            "loudness": ",".join(str(one) for one in loudness),
        },
    )
