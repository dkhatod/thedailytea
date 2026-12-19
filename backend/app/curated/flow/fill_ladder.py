"""The settle's fill ladder: the ending that prints the fullest last page for an underfilled main.

Split out of `flow/settle/settle_ends.py` (at its recorded budget) so the ladder's windowed
fan-out and its early cut stay one small module; `settle_ends` imports `_fill_settled` back.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style
from app.curated.runtime.fanout import Executor

from . import budget
from .settle.settle_ends import FILL_TARGET, _fill_kept, _fill_openings


def _fill_settled(
    plan: EditorialPlan,
    style: Style,
    caps: dict[str, int],
    paper: PagePlan,
    again: Callable[[Mapping[str, int] | None], PagePlan],
    tried: set[str],
    executor: Executor | None = None,
) -> tuple[dict[str, int], PagePlan]:
    """Move each underfilled main to the ending that prints the fullest last page.

    Every rung of a body is measured (one recomposition each), and the best page over the
    owner's floor is kept: the first rung that reaches `FILL_TARGET` ends the search, so a
    page that can be full is not left merely acceptable. One move per body, because a body
    this round measured is in `tried`: the round count is the number of printed bodies, and
    the settle never hunts.

    The rungs of one body are independent composes, so they are measured in windows as wide
    as the fan-out executor and scanned in the editor's order; a window that reaches the
    target still stops the search at that rung, the same ending the serial ladder kept.
    """
    width = max(1, int(getattr(executor, "width", 1)))
    for _ in range(len(paper.printed_bodies) + 1):
        moved = False
        for item_id, ends in _fill_openings(style, paper, tried).items():
            tried.add(item_id)
            best: tuple[float, dict[str, int], PagePlan] | None = None
            searched = 0
            windows = 0
            while searched < len(ends):
                if budget.should_stop("fill", windows):
                    break
                windows += 1
                window = ends[searched : searched + width]
                if executor is not None and len(window) > 1:
                    papers = executor.map(
                        [
                            (
                                lambda end=end, caps=caps, item_id=item_id: again(
                                    {**caps, item_id: end}
                                )
                            )
                            for end in window
                        ]
                    )
                else:
                    papers = [again({**caps, item_id: end}) for end in window]
                reached = False
                for end, filled in zip(window, papers, strict=True):
                    share = _fill_kept(plan, paper, filled, {item_id: end}, style)
                    if share is None:
                        continue
                    if best is None or share > best[0]:
                        best = (share, {**caps, item_id: end}, filled)
                    if share >= FILL_TARGET:
                        reached = True
                        break
                if reached:
                    break
                searched += len(window)
            if best is not None:
                _, caps, paper = best
                moved = True
                break
        if not moved:
            break
    return caps, paper


FILL_TRIES = 8
