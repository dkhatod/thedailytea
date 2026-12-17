"""The settle's ending ladder: how a printed page asks for a fuller or a closer end.

The ratchet in `compose_settle` moves caps and floors; this module decides WHICH
ending the editor stated is the page worth printing: the deepest whole thought
that fits the cap, the section end that closes a thought for the cost of a few
lines, and the fill ladder that measures the editor's own endings against the
page the reader gets. Pure movement from `compose_settle` — the ratchet calls
it; the names it exports are the ladder's surface.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from app.curated.contracts.breaks import state_breaks
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style

from .page_keep import keeps_pages
from .settle_measure import (
    _body_pages,
    _desk_page_cap,
    _fill,
    _fill_share,
    _last_body_page,
    _lines_share,
    _over_cap,
    _over_patience,
)

FILL_FLOOR = 0.80

#: The share the ladder aims at before it stops measuring endings. It is the same target the
#: editor's own ending choice states (`flow.main_article.choose_ending`, `target_fill`): a page
#: over the owner's floor but under this one is a page worth one more measured ending.
FILL_TARGET = 0.90


def _paragraph_ends(
    plan: EditorialPlan, facts: Mapping[str, ItemFacts], style: Style, item_id: str
) -> tuple[int, ...]:
    """Every paragraph end that closes a whole thought, in body order (owner, D149).

    A capped read may end at ANY paragraph the author closed — not only the editor's ordered
    endings and not only a section end — because page 2 wants the fullest whole thought it can
    hold. `state_breaks` is the one scorer: a break that ends a thought, stands before a subhead
    or at the author's divider scores highest, and this reader keeps every one of them.
    """
    return tuple(
        break_.after_block
        for break_ in state_breaks(
            facts[item_id].body,
            words_per_minute=style.words_per_minute,
            topic_shift_min=style.body_cut.topic_shift_min,
        )
    )


def _lower_to_paragraphs(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    caps: Mapping[str, int],
    over: Sequence[str],
    paper: PagePlan,
) -> dict[str, int]:
    """Move each over-cap body one paragraph end earlier, never past the editor's window.

    The move is the smallest one that can bring the body inside its cap, so the last page keeps
    the fullest whole thought it may: the deepest paragraph end below the printed one (D149).
    """
    out = dict(caps)
    for item_id in over:
        printed = paper.printed_bodies[item_id].end_block
        feature = next(one for one in plan.features if one.item_id == item_id)
        cut = feature.cut
        editor_end = (cut.end_block if cut is not None else None) or printed
        floor = cut.start_block if cut is not None else 0
        legal = [
            end
            for end in _paragraph_ends(plan, facts, style, item_id)
            if floor <= end <= editor_end
        ]
        earlier = [end for end in legal if end < printed]
        if earlier:
            out[item_id] = max(earlier)
    return out


SECTION_BREAKS = ("author_divider", "topic_shift", "before_subhead")


def _section_end(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    item_id: str,
    fitted: int,
) -> int | None:
    """The deepest section end at or before `fitted`, or None when there is none to prefer.

    Every end before `fitted` prints inside the same cap, so the choice costs no page: it only
    decides whether the story closes on a whole thought (owner, D138).
    """
    feature = next((one for one in plan.features if one.item_id == item_id), None)
    cut = feature.cut if feature is not None else None
    if cut is None or not cut.endings:
        return None
    section = {
        break_.after_block
        for break_ in state_breaks(
            facts[item_id].body,
            words_per_minute=style.words_per_minute,
            topic_shift_min=style.body_cut.topic_shift_min,
        )
        if any(reason.code in SECTION_BREAKS for reason in break_.reasons)
    }
    ends = [end for end in cut.endings if end <= fitted and end in section]
    if not ends:
        return None
    deepest = max(ends)
    return deepest if deepest < fitted else None


def _depth(plan: EditorialPlan) -> str:
    """The reader's length, as the edition shape names it (`preset.time`)."""
    return plan.inputs.preset.time


def _section_ends(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    caps: dict[str, int],
    paper: PagePlan,
    again: Callable[[Mapping[str, int] | None], PagePlan],
) -> tuple[dict[str, int], PagePlan]:
    """Close each capped story on a section end when it costs no page (owner, D138/D149).

    `_lower_to_paragraphs` already leaves the fullest whole thought that fits the cap; a section
    end is a better CLOSE, so it is taken only when page 2 loses no more than a few lines for it.
    """
    for item_id, body in paper.printed_bodies.items():
        if _desk_page_cap(plan, style, item_id) is None:
            continue
        end = _section_end(plan, facts, style, item_id, body.end_block)
        if end is None:
            continue
        moved = again({**caps, item_id: end})
        printed = moved.printed_bodies.get(item_id)
        cap = _desk_page_cap(plan, style, item_id) or 0
        if printed is None or printed.end_block != end or _body_pages(moved, item_id) > cap:
            continue
        before = _fill_share(paper, style, item_id)
        after = _fill_share(moved, style, item_id)
        if before - after > _lines_share(style, body.frame_id, _depth(plan)):
            continue
        caps, paper = {**caps, item_id: end}, moved
    return caps, paper


def _fill_settled(
    plan: EditorialPlan,
    style: Style,
    caps: dict[str, int],
    paper: PagePlan,
    again: Callable[[Mapping[str, int] | None], PagePlan],
    tried: set[str],
    executor: object | None = None,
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
            while searched < len(ends):
                window = ends[searched : searched + width]
                if executor is not None and len(window) > 1:
                    papers = executor.map(  # type: ignore[attr-defined]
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


def _fill_openings(style: Style, paper: PagePlan, tried: set[str]) -> dict[str, list[int]]:
    """The endings a short main may try, on both sides of the one it printed.

    A page under `FILL_TARGET` is worth measuring, not only one under the owner's floor
    (`FILL_FLOOR`, the share the art-direction loop fails): the aim is the page the reader
    gets, and the floor is the least the paper may print.

    The move is measured against the end the pages printed (never the cap a pass asked
    for): the last body page stands under the aim, so a later ending may fill it, and an
    ending one step earlier may end the body on the page before — already full — instead.
    Both sides run NEAREST first, so the ending the ladder keeps is the smallest change to
    the editor's own choice, and the later ending wins a tie (owner, 29 November 2026).

    A body this pass already tried is left alone, and each side is bounded by
    `FILL_TRIES`, so the settle makes a measured move and never hunts (ruling 11,
    30 November 2026: the promise precedes the preference). The page-break end the first
    version looked for is simply the deepest shallower ending, so one window states both.
    """
    openings: dict[str, list[int]] = {}
    for item_id, body in paper.printed_bodies.items():
        if item_id in tried:
            continue
        frame = next((one for one in style.frames if one.frame_id == body.frame_id), None)
        if frame is None:
            continue
        page = _last_body_page(paper, item_id)
        if page is None or _fill(page, frame, item_id) >= FILL_TARGET:
            continue
        printed = body.end_block
        later = sorted(end for end in body.cut.endings if end > printed)[:FILL_TRIES]
        earlier = sorted((end for end in body.cut.endings if end < printed), reverse=True)
        ends = later + earlier[:FILL_TRIES]
        if ends:
            openings[item_id] = ends
    return openings


def _fill_kept(
    plan: EditorialPlan,
    before: PagePlan,
    after: PagePlan,
    moves: Mapping[str, int],
    style: Style,
) -> float | None:
    """The share of the last page the move earns, or None when the move is refused.

    A move is refused when it does not print the ending it promises, when it does not fill
    more than it replaced, or when it buys reading the house refuses: a full page is never
    paid for with a story past the style's patience (ruling D32, 1 December 2026).
    """
    allowed = set(_over_patience(plan, style, before.printed_bodies))
    if set(_over_patience(plan, style, after.printed_bodies)) - allowed:
        return None
    # A fuller page is never paid for with a story past its desk's page cap (D128).
    capped_before = set(_over_cap(plan, style, before))
    if set(_over_cap(plan, style, after)) - capped_before:
        return None
    earned: list[float] = []
    for item_id, end in moves.items():
        body = after.printed_bodies.get(item_id)
        if body is None or body.end_block != end:
            return None
        if not keeps_pages(before, after, item_id):
            return None
        frame = next((one for one in style.frames if one.frame_id == body.frame_id), None)
        page, old = _last_body_page(after, item_id), _last_body_page(before, item_id)
        if frame is None or page is None or old is None:
            return None
        share = _fill(page, frame, item_id)
        if share <= _fill(old, frame, item_id):
            return None
        earned.append(share)
    return min(earned) if earned else None
