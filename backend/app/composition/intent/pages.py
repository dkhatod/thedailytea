"""Pass 3: what each page is *for*, decided before a single row is placed.

`docs/paper-stance-build.md` §3 and ADR-0071 §2-§3. The discovery that started this pass is that
**a packer cannot make a page**: judged by fill, a packer succeeds on a page that is full of
nothing. So the job is chosen first, from the material, and the paginator inherits it.

**What this module decides, and what it does not.** It reads the profile (`MaterialProfile` —
blocks, pictures, a quotable sentence, figures, the item's shape and kind) and the stance (the
voice: which archetypes it prints, which devices it owns, how many gestures it may spend), and it
returns a `PageSequence`: page numbers, roles, the items each page takes, and a `{kind, code,
params}` reason for every page and every refusal. It places no row, measures no height and reads
no pixel: the paginator measures what this pass planned, and nothing here may stand in for that.
The role table — what each page demands, and the refusal that names what it lacked — is
`archetypes.py`, so this module can be read as the search alone.

**The search.** A bounded beam search, k = 8 and depth = the pages available
(`docs/paper-stance-build.md` §3), over the four facts the specification names: items left, pages
left, gesture budget left, roles used. A move opens the next page with one role and the next one
to three items that fit it. Every move is checked for feasibility *before* it is made, so an
infeasible page is never scored into the plan and fixed up afterwards. The ordering between plans
is a declared total order (`_rank`): points, then the editorial order of the roles, then the item
split. Two plans cannot be "equally good and therefore arbitrary" — the order decides, and
`test_the_tie_break_decides_when_two_roles_score_the_same` holds it to that.

**Three rules the search enforces, not merely prefers.**
1. A role the stance refuses is never chosen, and it is *not* a material refusal: the stance's
   word is not a claim about the day.
2. A role whose requirement the material cannot meet is refused by name (`archetypes.ask`), never
   silently downgraded, and the refusal is about the whole edition: a role is refused only when
   *no position in the plan* could carry it, and the facts reported are the near miss.
3. The gesture budget is the stance's for the length of the edition; two gestures are never
   adjacent; the `turn` sits between page two and the second-to-last page; the `turn` and the
   `photo_essay` are spent at most once each.

**Scoring now, and the critic later.** `POINTS` weights four terms — the page's signature device,
its quietness, its variety against the page before, and how much of the day it covers — plus the
`hole` penalty for material left unplaced while a page was still free. A caller may pass its own
weights (the critic's terms, when the critic exists) but not a new term: the set is closed, so a
typo is refused by name instead of scoring zero in silence. Points are whole numbers on purpose:
a score built from floats can tie differently on two machines, and a deterministic paper may not.

**What would falsify this.** A sequence that carries a stance-refused role; two adjacent gestures;
a `turn` on page one or on the last page; a role that appears in both the pages and the refusals;
an item that is neither placed nor named as unplaced; the same material producing two different
sequences; or a plan that asks the paginator for more pages than it printed while a page still
overflows. Each of those is a test in `test_composition_pages.py`.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Final

from app.composition.intent.archetypes import (
    CATCH_UP,
    CLOSE,
    CONTINUING,
    EARNED,
    FRONT,
    GESTURES,
    KIND,
    MAX_ITEMS_PER_PAGE,
    MIN_ITEMS_PER_PAGE,
    ONCE,
    REFUSED,
    ROLE_ORDER,
    ROLES,
    TAKES,
    TURN,
    Ask,
    ask,
    candidate_roles,
    known,
    signature,
)
from app.composition.intent.contract import MIN_PAGE_BLOCKS
from app.composition.intent.profile import MaterialProfile, profile_material
from app.composition.intent.terms import Reason
from app.composition.page_bounds import EDITION_PAGES_MAX
from app.composition.stance import STANCE_DIR, Stance, load_stance

__all__ = [
    "BEAM",
    "EARNED",
    "GESTURES",
    "MAX_ITEMS_PER_PAGE",
    "MIN_ITEMS_PER_PAGE",
    "POINTS",
    "REFUSED",
    "ROLES",
    "ROLE_ORDER",
    "SEQUENCE_CODES",
    "PageSequence",
    "PlannedPage",
    "SequenceError",
    "earned",
    "pages_for",
    "plan_sequence",
    "plan_shapes",
]

#: The beam the build specification names: the best eight states survive each depth.
BEAM: Final[int] = 8

#: What each term is worth, in whole points. `hole` is read once at the end — it is about what the
#: edition left behind, not about a page — and the other four score a move.
POINTS: Final[Mapping[str, int]] = {
    "devices": 1,  # the page's signature device is permitted by the stance and supplied
    "quiet": 1,  # a page that carries attention rather than spending it
    "variety": 2,  # this page is not the same move as the one before it (the critic's `monotone`)
    "cover": 1,  # the page takes two or three items rather than one: the day is placed
    "hole": -2,  # an item left unplaced while a page was still free
}
MOVE_TERMS: Final[tuple[str, ...]] = ("devices", "quiet", "variety", "cover")
TERMS: Final[tuple[str, ...]] = (*MOVE_TERMS, "hole")

SEQUENCE_CODES: Final[frozenset[str]] = frozenset(
    {"beam", "no-page", "page-count", "unknown-role", "unknown-term"}
)


@dataclass(frozen=True)
class SequenceError(Exception):
    """A sequence pass that could not run, as data: `{kind, code, params}`, never a message."""

    code: str
    params: Mapping[str, Any]

    @property
    def reason(self) -> dict[str, Any]:
        """The refusal as the shape every other reason in the paper has."""
        return {"kind": "sequence", "code": self.code, "params": dict(self.params)}

    def __str__(self) -> str:
        return f"sequence/{self.code}: {dict(self.params)}"


def earned(role: str, rest: tuple[MaterialProfile, ...], stance: Stance) -> Reason | None:
    """The role's refusal when the material cannot meet it, or None when it can.

    The material question only — `archetypes.ask` is the one author of the rule — with the role
    name checked first, so a caller cannot ask about a page the paper does not have and get a
    shrug. Position, budget and the once-an-edition rules are sequence questions below.
    """
    if not known(role):
        raise SequenceError("unknown-role", {"role": role, "roles": list(ROLE_ORDER)})
    return ask(role, rest, stance).reason(role)


# --- The score ----------------------------------------------------------------------------
def _points_for(
    role: str, take: int, window: tuple[MaterialProfile, ...], previous: str | None, ctx: _Ctx
) -> int:
    """A move's points: each term is a fact about the page, weighted by the caller's weights."""
    terms = {
        "devices": int(signature(role, window, ctx.stance)),
        "quiet": int(role not in GESTURES),
        "variety": int(previous != role),
        "cover": int(take >= 2),
    }
    return sum(ctx.points[name] * terms[name] for name in MOVE_TERMS)


def _points(weights: Mapping[str, int] | None) -> Mapping[str, int]:
    """The weights, as a closed set: a misspelt term is refused, not scored as zero in silence."""
    if weights is None:
        return POINTS
    unknown = sorted(set(weights) - set(TERMS))
    missing = sorted(set(TERMS) - set(weights))
    if unknown or missing:
        raise SequenceError("unknown-term", {"unknown": unknown, "missing": missing})
    return dict(weights)


# --- The search ---------------------------------------------------------------------------
@dataclass(frozen=True)
class _Ctx:
    """Everything the search reads that does not change between moves."""

    rest: tuple[MaterialProfile, ...]
    stance: Stance
    pages: int
    beam: int
    points: Mapping[str, int]
    budget: int
    candidates: tuple[str, ...]


@dataclass(frozen=True)
class _State:
    """The state, in the four facts `docs/paper-stance-build.md` §3 names.

    `items left` is `len(rest) - at`, `pages left` is `pages - placed`, `budget left` is
    `budget`, and `roles used` is `roles`. Two paths that arrive at the same state can only
    differ in how they split items between pages, so a state is a fair thing to keep one of.
    """

    at: int
    placed: int
    budget: int
    roles: tuple[str, ...]

    def key(self) -> tuple[int, int, int, tuple[str, ...]]:
        return (self.at, self.placed, self.budget, self.roles)


@dataclass(frozen=True)
class _Plan:
    """A partial sequence: where it has got to, and what it has decided so far."""

    state: _State
    pages: tuple[PlannedPage, ...]
    score: int


def _admissible(role: str, state: _State, ctx: _Ctx) -> bool:
    """Is this role allowed at this position, given the budget and what has been spent?

    The material question is `archetypes.ask`; this is the sequence question — where a page may
    sit, how the gesture budget is spent, and what may sit beside what.
    """
    number = state.placed + 1
    if role in ONCE and role in state.roles:
        return False
    if role in GESTURES:
        if state.budget < 1:
            return False
        if state.roles and state.roles[-1] in GESTURES:
            return False
    if state.roles and role == state.roles[-1] and role not in CONTINUING:
        return False
    if role == CATCH_UP and number == 1:
        return False  # a page of continuations cannot be a page one: nothing has started
    # A turn on page one turns nothing; on the last page, there is nothing to turn into.
    return role != TURN or 2 <= number <= ctx.pages - 1


def _takes(role: str, state: _State, ctx: _Ctx) -> tuple[int, ...]:
    """The item counts this page could take: the role's own, and only where the material fits."""
    left = len(ctx.rest) - state.at
    window = ctx.rest[state.at :]
    return tuple(
        take for take in TAKES[role] if take <= left and ask(role, window, ctx.stance, take=take).ok
    )


def _rest_of(ctx: _Ctx) -> tuple[str, ...]:
    """The roles a middle page may take: everything the voice prints except its two ends."""
    return tuple(role for role in ctx.candidates if role not in {FRONT, CLOSE})


def _closing(ctx: _Ctx) -> tuple[tuple[str, int], ...]:
    """The back page ends the edition, when this voice prints one.

    A stance's `refuses` applies to every role, the two the search inserts included (Q90 §2,
    defect 4): a page written in directly is still a page the stance has to own.
    """
    return ((CLOSE, 0),) if CLOSE in ctx.candidates else ()


def _moves(state: _State, ctx: _Ctx) -> tuple[tuple[str, int], ...]:
    """Every legal move, in the declared order: a role and the items it takes."""
    if state.placed >= ctx.pages or CLOSE in state.roles:
        # The back page is terminal: once it is placed the edition has ended, whatever the
        # allowance still holds (Q90 §2, defect 2).
        return ()
    if state.placed == 0:
        # Page one is the front — unless the day has no lead, and then page one earns what the
        # day has. The front's refusal is recorded either way, so the downgrade is legible. A day
        # that earns no page at all plans none, and the refusals are the answer.
        front = FRONT in ctx.candidates and bool(_takes(FRONT, state, ctx))
        roles = (FRONT,) if front else _rest_of(ctx)
        return tuple(
            (role, take)
            for role in roles
            if _admissible(role, state, ctx)
            for take in _takes(role, state, ctx)
        )
    if state.at >= len(ctx.rest):
        return _closing(ctx)  # the material is spent; the edition ends on its back page
    if state.placed + 1 == ctx.pages:
        return _closing(ctx)  # the last page is the back page
    moves = tuple(
        (role, take)
        for role in _rest_of(ctx)
        if _admissible(role, state, ctx)
        for take in _takes(role, state, ctx)
    )
    # A page the position forbids (a second briefs page in a row, a gesture next to a gesture)
    # ends the edition rather than printing a repeat of the page before: a shorter paper, not a
    # duller one.
    return moves or _closing(ctx)


def _advance(plan: _Plan, role: str, take: int, ctx: _Ctx) -> _Plan:
    """One move: state the page, its reason, and the state it leaves behind."""
    state = plan.state
    met = ask(role, ctx.rest[state.at :], ctx.stance, take=take).have
    window = ctx.rest[state.at : state.at + take]
    gesture = role in GESTURES
    page = PlannedPage(
        number=state.placed + 1,
        role=role,
        items=tuple(row.id for row in window),
        gesture=gesture,
        score=_points_for(role, take, window, state.roles[-1] if state.roles else None, ctx),
        reason=Reason(
            KIND,
            EARNED,
            {
                "role": role,
                "items": [row.id for row in window],
                "met": dict(met),
                "gesture": gesture,
            },
        ),
    )
    return _Plan(
        state=_State(
            at=state.at + take,
            placed=state.placed + 1,
            budget=state.budget - int(gesture),
            roles=(*state.roles, role),
        ),
        pages=(*plan.pages, page),
        score=plan.score + page.score,
    )


def _rank(plan: _Plan, ctx: _Ctx) -> tuple[Any, ...]:
    """The declared total order between two plans: points, then the editorial order, then split.

    The tie-break is not decoration. Two roles the material earns equally must be separated by a
    rule a reader could have written down — the earlier page in `ROLE_ORDER` — and not by which
    branch the loop happened to reach first. Two plans that agree on all four keys are the same
    plan, so the order is total and the search is deterministic.
    """
    unplaced = len(ctx.rest) - plan.state.at
    points = plan.score + ctx.points["hole"] * unplaced
    order = tuple(ROLE_ORDER.index(role) for role in plan.state.roles)
    taken = tuple(len(page.items) for page in plan.pages)
    return (-points, order, plan.state.roles, taken)


def _search(ctx: _Ctx) -> _Plan | None:
    """Keep the best `beam` states at each depth for `pages` depths, then take the best.

    A seat is a state. Two paths into the same seat are the same future with different histories,
    so only the better-ranked one is kept: that is the beam's dominance rule, and it is what makes
    the answer independent of the order the moves were generated in.
    """
    frontier = [_Plan(_State(0, 0, ctx.budget, ()), (), 0)]
    for _depth in range(ctx.pages):
        seats: dict[tuple[int, int, int, tuple[str, ...]], _Plan] = {}
        for plan in frontier:
            for role, take in _moves(plan.state, ctx):
                child = _advance(plan, role, take, ctx)
                seat = seats.get(child.state.key())
                if seat is None or _rank(child, ctx) < _rank(seat, ctx):
                    seats[child.state.key()] = child
        if not seats:
            break
        frontier = sorted(seats.values(), key=lambda plan: _rank(plan, ctx))[: ctx.beam]
    return frontier[0] if frontier else None


# --- The refusals -------------------------------------------------------------------------
def _positions(winner: _Plan | None) -> tuple[tuple[int, int], ...]:
    """Where each page of the plan opened, as (page number, item offset), and page one at the root.

    The positions are the pages the plan *printed*, because those are the places a role could
    have been chosen instead. An empty plan has one position — page one — so the refusals of a day
    that earned nothing still have somewhere to stand.
    """
    seen: list[tuple[int, int]] = []
    at = 0
    for page in winner.pages if winner is not None else ():
        seen.append((page.number, at))
        at += len(page.items)
    return tuple(seen) or ((1, 0),)


def _closeness(offer: Ask) -> tuple[int, int]:
    """How close an ask came: fewest facts short first, then the longest lead it was offered."""
    blocks = offer.have.get("blocks")
    return (len(offer.short), -(blocks if isinstance(blocks, int) else 0))


def _refusals(winner: _Plan | None, ctx: _Ctx) -> tuple[Reason, ...]:
    """Every role this voice prints and the day could not carry, from its closest position.

    A refusal is a claim about the whole edition, not about page one. The front may take a short
    lead and uncover a long read behind it, so a role refused at the root can still be earned on
    page four — asking once, before the search, would print a refusal of a page the paper then
    prints. The claim is therefore *no position in this plan could carry it*, and the facts
    reported are the near miss: the position that fell short on the fewest facts, then the one
    with the longest lead. A role the day could carry is never a refusal, even when the plan did
    not need it.
    """
    placed = {page.role for page in winner.pages} if winner is not None else set()
    found: list[Reason] = []
    for role in ctx.candidates:
        if role in placed:
            continue
        best: Ask | None = None
        for number, at in _positions(winner):
            if role == FRONT and number > 1:
                continue  # a front is page one or it is not a front: later pages cannot earn it
            offer = ask(role, ctx.rest[at:], ctx.stance, take=min(TAKES[role]))
            if offer.ok:
                best = None
                break
            if best is None or _closeness(offer) < _closeness(best):
                best = offer
        if best is not None:
            reason = best.reason(role)
            if reason is not None:
                found.append(reason)
    return tuple(found)


# --- The answer ---------------------------------------------------------------------------
@dataclass(frozen=True)
class PlannedPage:
    """One page and what it is for: the role it earned, the items it takes, and why."""

    number: int
    role: str
    items: tuple[str, ...]
    gesture: bool
    score: int
    reason: Reason


@dataclass(frozen=True)
class PageSequence:
    """The plan: ordered pages, the refusals the material earned, and what it could not place.

    `unplaced` is not a bin. It is what the paginator will still print, or what the edition's back
    page will account for, and it is named here so that no item can leave the plan without a
    trace — the same rule the plan artifact keeps for every block.
    """

    pages: tuple[PlannedPage, ...]
    refusals: tuple[Reason, ...]
    unplaced: tuple[str, ...]
    #: The items the material itself refused before any page could be planned: nothing to print.
    #: Beside `unplaced`, so a consumer can account for the whole input — placed, unplaced or
    #: refused — and no item leaves the plan without a trace (Q90 §2, defect 5).
    refused_items: tuple[Reason, ...]
    budget: int
    #: The voice's name, which the edition records and an archive reprints. The object rides
    #: alongside it because the paginator re-asks the material question of a page it has fitted
    #: (`archetypes.revalidate`), and that question reads the stance's devices.
    stance: str
    voice: Stance | None = None

    @property
    def opening_item(self) -> str | None:
        """The item the first page opens: the pass's answer to "which item leads the paper".

        One author for that question (`harness-local/answers.md`, Q103 §1): the sequence decides
        what each page is for, so its page one decides what a reader meets first, and
        `contract._choose_lead` is what remains for the callers that compose with no sequence.
        """
        items = self.pages[0].items if self.pages else ()
        return str(items[0]) if items else None

    @property
    def gestures(self) -> int:
        """How many loud pages the plan spent."""
        return sum(1 for page in self.pages if page.gesture)

    def rows(self) -> list[dict[str, Any]]:
        """The sequence as the plan prints it: what each page is for, its material, and why.

        `as_dict` above is the artifact a critic reads whole (budget, gestures, refusals). This is
        the four facts a reviewer diffs against the pages that were drawn, so the record and the
        page rows name the same things: `role`, the material, and the reason.
        """
        return [
            {
                "number": page.number,
                "role": page.role,
                "items": list(page.items),
                "reason": page.reason.as_dict(),
            }
            for page in self.pages
        ]

    def as_dict(self) -> dict[str, Any]:
        """The sequence as the artifact a critic reads and a test can diff."""
        return {
            "stance": self.stance,
            "budget": self.budget,
            "gestures": self.gestures,
            "pages": [
                {
                    "number": page.number,
                    "role": page.role,
                    "items": list(page.items),
                    "gesture": page.gesture,
                    "score": page.score,
                    "reason": page.reason.as_dict(),
                }
                for page in self.pages
            ],
            "refusals": [reason.as_dict() for reason in self.refusals],
            "refused_items": [reason.as_dict() for reason in self.refused_items],
            "unplaced": list(self.unplaced),
        }


def pages_for(profiles: Mapping[str, MaterialProfile]) -> int:
    """How many pages the day can fill, when the caller does not state the allowance.

    A page needs a page's worth of blocks, and it needs a story to be named for: this plan cannot
    print more pages than there are items, because a page takes a whole item and never half of
    one. The edition's own ceiling (`page_bounds.EDITION_PAGES_MAX`) is the hard bound above both.
    An empty day still asks for one page, so that the refusals have somewhere to speak.
    """
    printable = [row for row in profiles.values() if row.refusal is None]
    blocks = sum(row.blocks for row in printable)
    by_length = -(-blocks // MIN_PAGE_BLOCKS)
    return max(1, min(len(printable), by_length, EDITION_PAGES_MAX))


def plan_shapes(
    material: Mapping[str, Any],
    shapes: Sequence[str],
    *,
    stance: str = "broadside",
) -> dict[str, PageSequence]:
    """One sequence per shape, or a failure that names the shape (Q94).

    **Per shape, never one reused.** Each format is cut in its own box, so each format gets its own
    call; a sequence planned once and handed to both is the index-handoff defect wearing a second
    coat. Two shapes whose material is the same plan the same sequence today, and the record says
    so by naming which call produced it (`geometry.reserve_from`) rather than by pretending the
    formats differ.

    `material` is read here rather than threaded in, because the profile is a reading of this
    material and a caller that passed one could pass a different one (Q85). The stance is a name
    so the plan can print whose economy its reserve came from.

    **A sequence that cannot be planned fails by name.** The `sequence=None` fallback in
    `build_intent` is for callers that have no sequence; it is not where a failure hides. So a
    day whose material cannot earn a page raises, with the shape, the stance and the roles the
    material refused in `params`.
    """
    voice = load_stance(STANCE_DIR / (stance + ".toml"))
    # Not an f-string on purpose: `f"{stance}.toml"` reads to the vocabulary scan as a composed
    # code (`{scope}.toml`), and a path that looks like a spelling is a false emitter.
    profiles = profile_material(material)
    planned: dict[str, PageSequence] = {}
    for shape in shapes:
        try:
            sequence = plan_sequence(profiles, voice)
        except SequenceError as refused:
            raise SequenceError(
                refused.code, {**dict(refused.params), "shape": shape, "stance": stance}
            ) from refused
        if not sequence.pages:
            raise SequenceError(
                "no-page",
                {
                    "shape": shape,
                    "stance": stance,
                    "refused": [row.as_dict() for row in sequence.refusals],
                    "refused_items": [row.as_dict() for row in sequence.refused_items],
                },
            )
        planned[shape] = sequence
    return planned


def plan_sequence(
    profiles: Mapping[str, MaterialProfile],
    stance: Stance,
    *,
    pages: int | None = None,
    beam: int = BEAM,
    weights: Mapping[str, int] | None = None,
) -> PageSequence:
    """Decide what each page is for, before a single row is placed.

    `pages` is the pages available: the reader's allowance when there is one, and otherwise what
    the material can fill (`pages_for`). It is also the search's depth and the length the gesture
    budget is rationed against, so an edition that ends short of its allowance never spends more
    gestures than that allowance would allow.
    """
    points = _points(weights)
    available = pages_for(profiles) if pages is None else pages
    if not 1 <= available <= EDITION_PAGES_MAX:
        raise SequenceError("page-count", {"pages": available, "ceiling": EDITION_PAGES_MAX})
    if beam < 1:
        raise SequenceError("beam", {"beam": beam})
    # An item the profile refused is not unplaced material: it was never material (Q90 §2, 5).
    # It is carried beside `unplaced` so the input is accounted for from end to end.
    refused_items = tuple(
        Reason(row.refusal.kind, row.refusal.code, {**dict(row.refusal.params), "item": row.id})
        for row in profiles.values()
        if row.refusal is not None
    )
    rest = tuple(row for row in profiles.values() if row.refusal is None)
    ctx = _Ctx(
        rest=rest,
        stance=stance,
        pages=available,
        beam=beam,
        points=points,
        budget=stance.air.gestures(available),
        candidates=candidate_roles(stance),
    )
    # The gesture budget and the turn's bound are the **edition's**, and its length is only known
    # once the material is exhausted (Q90 §4). Plan for the allowance; if the paper ends short and
    # its own length buys fewer gestures, plan again for that length. Each pass is strictly
    # shorter than the last, so the loop terminates and the answer stays deterministic.
    while True:
        winner = _search(ctx)
        if winner is None:
            return PageSequence(
                pages=(),
                refusals=_refusals(None, ctx),
                unplaced=tuple(row.id for row in rest),
                refused_items=refused_items,
                budget=ctx.budget,
                stance=stance.name,
                voice=stance,
            )
        length = len(winner.pages)
        spent = sum(1 for page in winner.pages if page.gesture)
        if length >= ctx.pages or spent <= stance.air.gestures(length):
            break
        ctx = replace(ctx, pages=length, budget=stance.air.gestures(length))
    return PageSequence(
        pages=winner.pages,
        refusals=_refusals(winner, ctx),
        unplaced=tuple(row.id for row in ctx.rest[winner.state.at :]),
        refused_items=refused_items,
        budget=ctx.budget,
        stance=stance.name,
        voice=stance,
    )
