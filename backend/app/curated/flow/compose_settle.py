"""Settle the printed ledger of one composed book.

The first composition states the figures; this module re-composes with what the
paper actually printed until the masthead and the length labels agree. It owns
the variant rebind and the finite cap ratchet, so `book.py` only decides where
pages stand.

A settling pass composes the paper the search already chose (`pinned`), never a second
search: the ledger moves words and their figures, and re-deciding the arrangement there costs
the whole walk again (measured: 86% of an edition's compositions, up to twelve passes).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from types import SimpleNamespace
from typing import Any, cast

from app.curated.contracts.breaks import state_breaks
from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import printed_words_by_item
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style

from . import cut_trace
from .choices import Composed, Variant
from .errors import FlowError
from .page_keep import keeps_pages

Compose = Callable[[EditorialPlan, bool, Mapping[str, int] | None, tuple[Variant, ...]], Composed]
Pinned = Callable[[EditorialPlan, Composed, Mapping[str, int] | None], PagePlan]


def settle_winner(
    *,
    plan: EditorialPlan,
    variants: tuple[Variant, ...],
    facts: Mapping[str, ItemFacts],
    style: Style,
    winner: Composed,
    compose: Compose,
    pinned: Pinned,
    cut_ends: Mapping[str, int] | None = None,
) -> PagePlan:
    """Compose again with the ledger each printed page states, then return the book.

    `pinned` recomposes the choice `winner` already made at the step it was drawn at; `compose`
    is the whole walk, kept for an edition the walk made no choice for (no departments) and for
    the variant rebind below.

    `cut_ends` is what the print frame already decided: the words each story prints (`flow.book
    .printed_cut_ends`). A frame that received them lays the same words out and never re-decides
    them — no page-count cap, no fill ladder, only the ratchets that can shorten (ruling D134).
    """
    decides = not cut_ends

    def again(caps: Mapping[str, int] | None) -> PagePlan:
        """The settled paper: the same choice when there is one, else the walk."""
        if winner.candidate is None:
            return compose(plan, True, caps, variants).paper
        return pinned(plan, winner, caps)

    stable = 0
    caps: dict[str, int] = dict(cut_ends or {})
    paper = winner.paper
    #: Each body the page cap moved, and the end it printed before the cap bit.
    capped: dict[str, int] = {}
    #: Each read the empty floor shortened, and the end it printed before the floor bit.
    shortened: dict[str, int] = {}
    #: Reads whose floor move was refused because it would change a page the reader keeps.
    floor_refused: set[str] = set()
    #: Ends this pass already tried to fill a page with: one move per body, never a hunt.
    tried: set[str] = set()
    #: Each paper this settle composed, by its caps and cut fingerprint, with the plan it was
    #: composed under: a paper the walk returns to is a cycle, not a settle (see below).
    visited: dict[tuple[frozenset[tuple[str, int]], object], list[tuple[EditorialPlan, PagePlan]]]
    visited = {}
    cycled = False
    if plan.ledger is not None and plan.ledger.numbers:
        # The bound includes each body's possible cap moves and final stable passes.
        # Keep one extra pass per feature for the ledger and fill moves.
        bound = cut_trace.pass_bound(plan, facts) + len(plan.features)
        for _ in range(bound):
            words = printed_words_by_item(paper.pages)
            settled = plan.ledger.settle(words)
            before = cut_trace.page_fingerprints(
                paper.printed_bodies, paper.pages, paper.scale_step
            )
            extent = plan.extent.model_copy(update={"read": settled.numbers["edition.read"].value})
            plan = plan.model_copy(update={"ledger": settled, "extent": extent})
            if variants:
                first = variants[0]
                variants = (
                    cast(
                        Any,
                        SimpleNamespace(
                            axis=first.axis,
                            reason=first.reason,
                            lead_reason=first.lead_reason,
                            plan=plan,
                        ),
                    ),
                    *variants[1:],
                )
            paper = again(caps)
            after = cut_trace.page_fingerprints(paper.printed_bodies, paper.pages, paper.scale_step)
            if before and before == after:
                stable += 1
            else:
                stable = 0
            # **A figure that flips the paper that prints it is a cycle.** The ledger prices the
            # paper, the price sets the sitting, the sitting sets the peak budget, and the
            # budget can choose a paper that prints a different read: the two never agree, and
            # the walk used to run out its bound and raise. The page negotiates with its
            # material (ADR-0121): when a paper comes round again under the same caps, the
            # paper that prints the most of what the editor offered wins, and it says so.
            seen = visited.setdefault((frozenset(caps.items()), after), [])
            seen.append((plan, paper))
            if len(seen) > 1 and not stable:
                rounds = [
                    one
                    for key, ones in visited.items()
                    if key[0] == frozenset(caps.items())
                    for one in ones
                ]
                plan, paper = max(rounds, key=lambda one: len(one[1].printed_bodies))
                cycled = True
                break
            excess = _over_patience(plan, style, paper.printed_bodies)
            if excess and paper.printed_bodies:
                # A continuation the house forbids is a fit conflict: move to the next
                # ending in the editor's order, never to a break the editor did not state.
                next_caps = cut_trace.lower_caps(
                    plan,
                    facts,
                    style,
                    caps,
                    {item: paper.printed_bodies[item] for item in excess},
                    allow_exhausted=True,
                )
                if next_caps == caps:
                    break
                caps = next_caps
                stable = 0
                continue
            if decides:
                # The desk's page cap is a hard rule, not a score term (rulings D128/D134):
                # a body that prints past it is cut to the next earlier ending the editor
                # state, and the settle recomposes. The floor wins: `lower_caps` only ever
                # lands on a legal ending, so a cap no legal end fits is left as it printed
                # and stated (`layout.page_cap` with `pages` over `cap`).
                over = _over_cap(plan, style, paper)
                if over:
                    next_caps = _lower_to_paragraphs(plan, facts, style, caps, over, paper)
                    if next_caps != caps:
                        for item in over:
                            capped.setdefault(item, paper.printed_bodies[item].end_block)
                        caps = next_caps
                        stable = 0
                        continue
                empty = tuple(
                    one for one in _under_floor(plan, style, paper) if one not in floor_refused
                )
                if empty:
                    # A last page under the floor: the read ends one page earlier and the paper
                    # says why (owner, D183). The cap only ever moves earlier, and the move is
                    # refused when it would change a page the reader keeps (owner, D198: the
                    # floor may remove only the words that were on the last page, never more).
                    next_caps = _lower_to_paragraphs(plan, facts, style, caps, empty, paper)
                    moved = [one for one in empty if next_caps.get(one) != caps.get(one)]
                    if moved:
                        candidate = again(next_caps)
                        if all(keeps_pages(paper, candidate, one) for one in moved):
                            for item in moved:
                                shortened.setdefault(item, paper.printed_bodies[item].end_block)
                            caps = next_caps
                            stable = 0
                            continue
                        # The shortening would take words from the page it keeps: the page
                        # keeps its ink and states its air instead of printing a stub.
                        floor_refused.update(moved)
            # The end the page prints is the promise: the record and the byline both read
            # it. Write that end back before any filling end may be preferred, so a pass
            # can never price a cut the paper did not reach.
            written = _written_back(caps, paper)
            if written != caps:
                caps = written
                stable = 0
                continue
            if stable:
                # The caps have settled, so the paper below is the one the reader gets.
                # The fill ladder measures THAT paper, never this pass's (it used to run
                # here, where every pass had already been judged before the ratchet moved
                # the caps, and on a day whose caps cannot move it never ran at all).
                break
            if paper.printed_bodies and not any(
                feature.cut is not None and feature.cut.endings for feature in plan.features
            ):
                # Older single-cut plans still let a label conflict lower the cap. An
                # ordered ending is moved only by a measured page-fit conflict below.
                lowered = cut_trace.lower_caps(
                    plan, facts, style, caps, paper.printed_bodies, allow_exhausted=True
                )
                if lowered == caps:
                    break
                caps = lowered
        else:
            if paper.printed_bodies:
                raise FlowError(
                    "layout.cut.label_mismatch: the label figures did not settle",
                )
        # A main that ends on a page under the floor wasted the page the reader paid for:
        # the promise is honest, and the editor's own endings may set a full page instead.
        # The ladder runs once, here, on the SETTLED paper (ruling D32, 1 December 2026).
        # Only the frame that decides the words fills: a later frame lays the same words out,
        # so a rung it climbed would print a different story on the phone (ruling D134).
        if decides:
            caps, paper = _fill_settled(plan, style, caps, paper, again, tried)
            # A cut story ends like a chapter, not like a truncation (owner, D138): among the
            # endings that print inside the cap, the deepest SECTION end wins over the deepest
            # paragraph, because a section end closes a thought. It runs last, so the fill
            # ladder cannot trade the whole ending for a fuller page.
            caps, paper = _section_ends(plan, facts, style, caps, paper, again)
    if plan.ledger is not None and plan.ledger.numbers and not cycled:
        # A row's length label is a printed atom, but the settled figure can make that
        # label disappear: the first pass prices it, the next paper drops it, and the
        # cut fingerprints still match. Settle that remaining drift without moving a
        # cap, so the masthead states the words the final paper actually prints.
        for _ in range(3):
            words = printed_words_by_item(paper.pages)
            settled = plan.ledger.settle(words)
            read = settled.number("edition.read").value
            if read == plan.ledger.number("edition.read").value:
                break
            extent = plan.extent.model_copy(update={"read": read})
            plan = plan.model_copy(update={"ledger": settled, "extent": extent})
            paper = again(caps)
    # The cap's decision is stated on the paper the reader gets, after the last recompose:
    # a reason written before it would be dropped with the paper it described (D128).
    paper = _with_floor_findings(style, paper, shortened) if shortened else paper
    if cycled:
        paper = paper.model_copy(
            update={
                "findings": [
                    *paper.findings,
                    Reason(
                        kind="layout",
                        code="layout.settle_cycle",
                        params={"bodies": len(paper.printed_bodies)},
                    ),
                ]
            }
        )
    return _with_read_findings(plan, style, paper, capped) if capped else paper


#: The share of a page's working area a body must fill for the page to earn its place.
#: The art-direction loop's `main_fill` row measures the same number on the printed plan;
#: a page under it is a printed page the reader paid for and did not get (owner, 30 Nov 2026).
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


def _desk_page_cap(plan: EditorialPlan, style: Style, item_id: str) -> int | None:
    """The pages the item's desk allows one reading piece, or None for no cap.

    The desk owns how long its stories may run (`DeskRecord.page_cap`), so a new desk, or a
    reader who opens one, states a number and no compose line names it (rulings D128/D131).
    """
    reason = plan.desk_reasons.get(item_id)
    desk_id = str(reason.params.get("desk", "")) if reason is not None else ""
    row = style.desk_row(desk_id) if desk_id else None
    return row.page_cap if row is not None else None


def _body_pages(paper: PagePlan, item_id: str) -> int:
    """The pages one body's own paragraphs print on: a continuation is still that story."""
    return len(
        {
            page.n
            for page in paper.pages
            for primitive in page.primitives
            if primitive.item_id == item_id and (primitive.group_id or "").startswith("body:")
        }
    )


def _over_cap(plan: EditorialPlan, style: Style, paper: PagePlan) -> tuple[str, ...]:
    """Bodies printing more pages than their desk allows one story on this frame.

    The cap is counted on the printed plan, never estimated from words: the print frame is the
    one the edition counts its pages on (rulings D128/D134), and this is the only frame whose
    settle decides the words.
    """
    return tuple(
        item_id
        for item_id in paper.printed_bodies
        if (cap := _desk_page_cap(plan, style, item_id)) is not None
        and _body_pages(paper, item_id) > cap
    )


def _with_read_findings(
    plan: EditorialPlan, style: Style, paper: PagePlan, moved: Mapping[str, int]
) -> PagePlan:
    """State the reads' decisions on the plan: the cap's move, and the air a last page keeps."""
    stated: list[Reason] = []
    for item_id, before in moved.items():
        body = paper.printed_bodies.get(item_id)
        cap = _desk_page_cap(plan, style, item_id)
        if body is None or cap is None:
            continue
        reason = plan.desk_reasons.get(item_id)
        pages = _body_pages(paper, item_id)
        stated.append(
            Reason(
                kind="layout",
                code="layout.page_cap",
                params={
                    "item": item_id,
                    "desk": str(reason.params.get("desk", "")) if reason is not None else "",
                    "cap": cap,
                    "pages": pages,
                    "from_break": before,
                    "to_break": body.end_block,
                    # The reading floor outranks the cap: 1 is the stated conflict.
                    "over_cap": 1 if pages > cap else 0,
                },
            )
        )
    # A read's last page under the shape's fill target states its air, so a hole is a decision
    # the colophon can print and never an accident (owner, D138/D149; the target is data).
    target = style.pages.shape(_depth(plan)).reading_fill
    for item_id in paper.printed_bodies:
        if _desk_page_cap(plan, style, item_id) is None:
            continue
        share = _fill_share(paper, style, item_id)
        if share >= target:
            continue
        page = _last_body_page(paper, item_id)
        stated.append(
            Reason(
                kind="layout",
                code="layout.reading_air",
                params={
                    "item": item_id,
                    "page": page.n if page is not None else 0,
                    "fill": round(share, 3),
                    "target": target,
                },
            )
        )
    if not stated:
        return paper
    return paper.model_copy(update={"findings": [*paper.findings, *stated]})


#: The break reasons that close a section of the story rather than stop it mid-thought
#: (`contracts.breaks`: the author's divider, a change of subject, a subhead's first lines).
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


def _under_floor(plan: EditorialPlan, style: Style, paper: PagePlan) -> tuple[str, ...]:
    """Reads whose last page is emptier than design §13 allows (owner, D183).

    A page but the paper's last may not be emptier than `empty_floor`. A read with a page to
    spare re-cuts one shorter: the cap is a ceiling, not a target, and air on a page the reader
    paid for is a defect unless it is stated.
    """
    floor = 1.0 - style.pages.shape(_depth(plan)).empty_floor
    return tuple(
        item_id
        for item_id in paper.printed_bodies
        if _desk_page_cap(plan, style, item_id) is not None
        and _body_pages(paper, item_id) > 1
        and _fill_share(paper, style, item_id) < floor
    )


def _fill_share(paper: PagePlan, style: Style, item_id: str) -> float:
    """How much of its page a body's last page fills: the number the fill ladder measures."""
    body = paper.printed_bodies.get(item_id)
    page = _last_body_page(paper, item_id)
    frame = (
        next((one for one in style.frames if one.frame_id == body.frame_id), None) if body else None
    )
    if page is None or frame is None:
        return 0.0
    return _fill(page, frame, item_id)


def _lines_share(style: Style, frame_id: str, depth: str = "") -> float:
    """The shape's `section_end_lines`, as a share of this frame's working height (D149/D151)."""
    frame = next((one for one in style.frames if one.frame_id == frame_id), None)
    if frame is None:
        return 0.05
    working = max(1, frame.height_px - frame.margin_top_px - frame.margin_bottom_px)
    lines = style.pages.shape(depth).section_end_lines
    return lines * frame.line_px / working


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


def _over_patience(plan: EditorialPlan, style: Style, bodies: Mapping[str, Any]) -> tuple[str, ...]:
    """Bodies whose printed reading asks for more time than the house allows one story.

    The continuation allowance is the reader's patience, and patience is time (ruling D32,
    1 December 2026). It used to count pages, so the same allowance bought an A4 sheet and a
    third of one on the phone, and a main's own cut changed from frame to frame. Measured
    here in minutes of the words a body prints, so one story costs the same wherever it lands.
    """
    ceiling = style.body_cut.continuation_max_minutes * style.words_per_minute
    return tuple(
        feature.item_id
        for feature in plan.features
        if feature.item_id in bodies and bodies[feature.item_id].body_words > ceiling
    )


def _fill_settled(
    plan: EditorialPlan,
    style: Style,
    caps: dict[str, int],
    paper: PagePlan,
    again: Callable[[Mapping[str, int] | None], PagePlan],
    tried: set[str],
) -> tuple[dict[str, int], PagePlan]:
    """Move each underfilled main to the ending that prints the fullest last page.

    Every rung of a body is measured (one recomposition each), and the best page over the
    owner's floor is kept: the first rung that reaches `FILL_TARGET` ends the search, so a
    page that can be full is not left merely acceptable. One move per body, because a body
    this round measured is in `tried`: the round count is the number of printed bodies, and
    the settle never hunts.
    """
    for _ in range(len(paper.printed_bodies) + 1):
        moved = False
        for item_id, ends in _fill_openings(style, paper, tried).items():
            tried.add(item_id)
            best: tuple[float, dict[str, int], PagePlan] | None = None
            for end in ends:
                filled = again({**caps, item_id: end})
                share = _fill_kept(plan, paper, filled, {item_id: end}, style)
                if share is None:
                    continue
                if best is None or share > best[0]:
                    best = (share, {**caps, item_id: end}, filled)
                if share >= FILL_TARGET:
                    break
            if best is not None:
                _, caps, paper = best
                moved = True
                break
        if not moved:
            break
    return caps, paper


def _written_back(caps: Mapping[str, int], paper: PagePlan) -> dict[str, int]:
    """The caps with every printed body's end, so no pass prices a cut the page did not reach.

    A record states the block the pages printed, and the byline states the minutes of that
    prefix; when a pass asked for a later end than the frame could set, the next pass must
    state the printed end, not the request (ruling 11, 30 November 2026).
    """
    out = dict(caps)
    for item_id, body in paper.printed_bodies.items():
        if out.get(item_id, body.end_block) != body.end_block:
            out[item_id] = body.end_block
    return out


#: How many of the editor's endings one underfilled body may try on each side of the one
#: it printed. A cut lists nine or ten endings on the captured days, so a body whose every
#: nearest ending leaves the page short still reaches the one that ends at a page foot.
#: Each try is one settled recomposition of the same choice, never a search.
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


def _last_body_page(paper: PagePlan, item_id: str) -> Any:
    """The last page that prints one cut's body."""
    found = None
    for page in paper.pages:
        if any(
            primitive.item_id == item_id and (primitive.group_id or "").startswith("body:")
            for primitive in page.primitives
        ):
            found = page
    return found


def _fill(page: Any, frame: Any, item_id: str | None = None) -> float:
    """The share of the working area a page's bodies reach, measured as the loop measures it.

    `item_id` measures only that piece's own ink (`body:` and `pull:` primitives), which is
    the number the art-direction loop's `main_fill` row checks: a page that also carries
    another story's body would otherwise read as full while the main's own page stands short.
    """
    top = frame.margin_top_px
    foot = frame.height_px - frame.margin_bottom_px
    bottom = max(
        (
            primitive.y_px + primitive.h_px
            for primitive in page.primitives
            if (primitive.group_id or "").startswith(("body:", "pull:"))
            and (item_id is None or primitive.item_id == item_id)
        ),
        default=top,
    )
    return (bottom - top) / max(1, foot - top)


def _with_floor_findings(style: Style, paper: PagePlan, moved: Mapping[str, int]) -> PagePlan:
    """State every read the empty floor shortened: the page it kept and the share it fills."""
    shape = style.pages.default_shape
    stated = [
        Reason(
            kind="layout",
            code="page_end.floor_shortened",
            params={
                "item": item_id,
                "from_break": before,
                "to_break": paper.printed_bodies[item_id].end_block
                if item_id in paper.printed_bodies
                else before,
                "empty_floor": style.pages.shapes[shape].empty_floor
                if shape in style.pages.shapes
                else 0.25,
            },
        )
        for item_id, before in moved.items()
    ]
    return paper.model_copy(update={"findings": [*paper.findings, *stated]}) if stated else paper
