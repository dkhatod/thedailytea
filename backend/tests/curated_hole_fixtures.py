"""A measured terminal-page hole: real frames, real typesetting, a stated free share.

The band tests used to read whichever hole a fixture happened to leave. This builder asks for a
free share of the page end, varies the last printed paragraph's word count within a bounded
search, and measures the free area from the composed page itself. Supply is controlled separately
through `left_in_more`, so a test can prove both a printed band and a stated-air ending on the
same page geometry.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.curated.contracts.page_plan import PagePlan
from app.curated.flow import cut_trace
from app.curated.flow.book import compose
from tests.curated_band_fixtures import band_spares, left_in_more
from tests.curated_editor_fixtures import edit, edition, facts, with_a_stated_break

BAND_GROUPS = ("preview:band:", "band:", "preview:band-rows:")
STORY = "a2"
PROSE = (
    "harbour",
    "crew",
    "counted",
    "boats",
    "pier",
    "spring",
    "fleet",
    "quay",
    "leak",
    "town",
    "sailing",
    "ticket",
    "winter",
    "price",
    "editor",
    "paper",
    "reader",
    "source",
    "story",
    "page",
    "column",
    "measure",
    "type",
    "line",
    "book",
    "desk",
    "issue",
    "morning",
    "train",
    "signal",
    "river",
    "market",
    "garden",
    "window",
    "coffee",
    "letter",
    "number",
    "street",
    "bridge",
    "station",
    "school",
    "library",
    "doctor",
    "weather",
    "season",
    "record",
    "minute",
    "value",
    "picture",
    "colour",
)

TEMPLATES: dict[str, dict[str, Any]] = {
    "a4": {"p0": 60, "tuned": 1, "p2": 400, "range": (30, 240)},
    "phone": {"p0_fixed": 100, "tuned": 0, "p2": 400, "range": (30, 170)},
}


class HoleInfeasible(AssertionError):
    """The fixture could not reach the requested free share within its stated tolerance."""

    def __init__(
        self,
        message: str,
        *,
        requested: float,
        closest: float,
        tolerance: float,
        frame_id: str,
        attempts: list[tuple[int, float]],
    ) -> None:
        super().__init__(message)
        self.requested = requested
        self.closest = closest
        self.tolerance = tolerance
        self.frame_id = frame_id
        self.attempts = attempts


@dataclass(frozen=True)
class MeasuredHole:
    """One composed page whose terminal free share was measured from the emitted geometry."""

    style: Any
    plan: Any
    facts: dict[str, Any]
    paper: PagePlan
    frame_id: str
    page: int
    story: str
    requested: float
    achieved: float
    tolerance: float
    final_words: int
    attempts: tuple[tuple[int, float], ...]


def prose(words: int, offset: int = 0) -> str:
    out = [PROSE[(offset + index) % len(PROSE)] for index in range(max(1, words))]
    out[0] = out[0].capitalize()
    return " ".join(out) + "."


def _story(index: int, sizes: tuple[int, int, int]) -> Any:
    item = with_a_stated_break(
        facts(f"a{index}", minutes=8, words=600, ways=3, source=f"a{index}"),
        paragraph_words=100,
    )
    blocks = list(item.body)
    for block_index, (words, offset) in enumerate(zip(sizes, (0, 7, 13), strict=True)):
        blocks[block_index] = blocks[block_index].model_copy(
            update={"text": prose(words, offset + index * 3), "words": words}
        )
    return item.model_copy(update={"body": tuple(blocks)})


def _built(style: Any, frame_id: str, final_words: int, spares: int) -> MeasuredHole:
    template = TEMPLATES.get(frame_id)
    if template is None:
        raise ValueError(f"no measured-hole template for frame {frame_id!r}")
    if template["tuned"] == 0:
        sizes = (final_words, int(template["p0_fixed"]), int(template["p2"]))
    else:
        sizes = (int(template["p0"]), final_words, int(template["p2"]))
    pool = [_story(index, sizes) for index in range(4)]
    pool += band_spares(spares)
    plan = edit(edition(*pool, source_desks={item.source_id: "news" for item in pool}), style=style)
    item_facts = {item.item_id: item for item in pool}
    found = cut_trace.numbers(plan, item_facts, style, frame_id)
    plan = plan.model_copy(
        update={
            "ledger": plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **found}})
        }
    )
    plan = left_in_more(
        plan, [item.item_id for item in pool if item.item_id.startswith("m")], item_facts
    )
    paper = compose(style=style, plan=plan, facts=item_facts, frame_id=frame_id)
    frame = next(one for one in style.frames if one.frame_id == frame_id)
    foot = frame.height_px - frame.margin_bottom_px
    pages = [
        page
        for page in paper.pages
        if any(
            primitive.item_id == STORY and (primitive.group_id or "").startswith("body:")
            for primitive in page.primitives
        )
    ]
    assert len(pages) == 1, f"{frame_id}: story {STORY} printed on pages {[p.n for p in pages]}"
    page = pages[0]
    body = [
        primitive
        for primitive in page.primitives
        if primitive.item_id == STORY and (primitive.group_id or "").startswith(("body:", "pull:"))
    ]
    bottom = max(
        (primitive.y_px + primitive.h_px for primitive in body), default=frame.margin_top_px
    )
    tail = [
        primitive
        for primitive in page.primitives
        if primitive.item_id == STORY and (primitive.group_id or "") == "tail"
    ]
    top = bottom + (10 + max((one.h_px for one in tail), default=0) if tail else 0)
    achieved = max(0, foot - top) / max(1, foot)
    return MeasuredHole(
        style=style,
        plan=plan,
        facts=item_facts,
        paper=paper,
        frame_id=frame_id,
        page=page.n,
        story=STORY,
        requested=0.0,
        achieved=achieved,
        tolerance=0.0,
        final_words=final_words,
        attempts=(),
    )


def measured_hole(
    *,
    style: Any,
    frame_id: str = "a4",
    free_share: float,
    tolerance: float = 0.01,
    spares: int = 3,
    max_attempts: int = 10,
) -> MeasuredHole:
    """Compose a fixture whose terminal page has `free_share` of the foot as free area.

    The search is bounded by `max_attempts` and measures every trial from the emitted page; an
    unreachable request raises `HoleInfeasible` with the closest measured share. It never edits
    the style or fabricates a band.
    """
    template = TEMPLATES.get(frame_id)
    if template is None:
        raise ValueError(f"no measured-hole template for frame {frame_id!r}")
    lo, hi = int(template["range"][0]), int(template["range"][1])
    attempts: list[tuple[int, float]] = []
    best: MeasuredHole | None = None
    while lo <= hi and len(attempts) < max_attempts:
        mid = (lo + hi) // 2
        trial = _built(style, frame_id, mid, spares)
        attempts.append((mid, trial.achieved))
        if best is None or abs(trial.achieved - free_share) < abs(best.achieved - free_share):
            best = trial
        if abs(trial.achieved - free_share) <= tolerance:
            best = trial
            break
        if trial.achieved > free_share:
            lo = mid + 1
        else:
            hi = mid - 1
    assert best is not None, "the bounded search must try at least one composition"
    if abs(best.achieved - free_share) > tolerance:
        raise HoleInfeasible(
            f"measured_hole could not reach {free_share:.3f} ±{tolerance:.3f} on {frame_id}: "
            f"closest measured {best.achieved:.3f} at final_words={best.final_words} "
            f"after {len(attempts)} bounded attempt(s)",
            requested=free_share,
            closest=best.achieved,
            tolerance=tolerance,
            frame_id=frame_id,
            attempts=attempts,
        )
    return MeasuredHole(
        style=best.style,
        plan=best.plan,
        facts=best.facts,
        paper=best.paper,
        frame_id=best.frame_id,
        page=best.page,
        story=best.story,
        requested=free_share,
        achieved=best.achieved,
        tolerance=tolerance,
        final_words=best.final_words,
        attempts=tuple(attempts),
    )
