"""What a page demands from the material: the role table, and why a refusal is legible.

`docs/paper-stance-build.md` §3, `docs/paper-pages.md` "The page archetypes", ADR-0071 §2. This
module answers one question — *could this day carry this page* — and answers it as data. It
decides no sequence and places no row; the pass that does is `pages.py`.

**The two verbs.** A page role is *earned* when the material meets what it asks for, and
*refused* when the material cannot, and the refusal says what it wanted and what it lacked:
`{kind: "page", code: "refused", params: {role, wanted, lacked}}`. `wanted` and `lacked` share
their keys, so the refusal reads as one sentence a critic can print — *wanted 16 blocks and a
plate, had 3 blocks and no picture* — instead of a quiet downgrade. A silent downgrade is how a
paper becomes a feed: the reader is told a page is a reading page when a feature was wanted and
nothing said so.

**The role table.** Seven archetypes from `registry.ARCHETYPES`, plus the two pages ADR-0071 §2
allows once an edition. Each row states the facts it reads.

| role | earns | refuses (in the role's words) |
|---|---|---|
| `front` | a lead with the contract's page-worth of blocks | a page with no lead |
| `feature` | two pages of blocks, and a plate or a quote | a short read; no second voice |
| `reading` | a story with a page's worth of text | text too thin to hold the measure |
| `catch-up` | two or more short stories in flight | one story; a page one |
| `briefs` | five short items in a run, or a digest | a story with a deck |
| `department` | a run of one media kind | no media; two kinds |
| `close` | the edition exists | — (the back page is always the back page) |
| `turn` | a page before the last, with a line to set at 112px | a page one; the last page |
| `photo_essay` | one story carrying three pictures | a single picture |

The bars are the tree's numbers, not invented ones: `MIN_PAGE_BLOCKS` is the contract's own page
floor, `docs/paper-pages.md` states five briefs and two stories, and the media kinds come from
`looks.DEFAULT_LOOKS` rather than a second list of kind names. Only one bar is this module's own:
a feature is worth **two** pages of material, because a read that deserves its own sheet needs
more than the sheet it takes.

**What this module does not answer.** Where a page may sit, how much gesture budget is left, and
whether a once-an-edition page has been spent are sequence questions: they live in `pages.py`,
which is why `ask` is about the material alone. A caller can ask this module about a paper it is
reading and get the same answer the search got when it planned it.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Final

from app.composition.intent import furniture
from app.composition.intent.contract import MIN_PAGE_BLOCKS
from app.composition.intent.geometry import A4, PageBox
from app.composition.intent.pagination import estimate_height
from app.composition.intent.profile import DIGEST, MaterialProfile
from app.composition.intent.terms import Reason
from app.composition.looks import DEFAULT_LOOKS
from app.composition.stance import ARCHETYPES, Stance

__all__ = [
    "CATCH_UP",
    "CLOSE",
    "CONTINUING",
    "DEFAULT_PAPER",
    "EARNED",
    "ESSAY",
    "FAILED",
    "FEATURE_ITEM_BLOCKS",
    "FRONT",
    "GESTURES",
    "KIND",
    "MAX_ITEMS_PER_PAGE",
    "MIN_ITEMS_PER_PAGE",
    "ONCE",
    "READING",
    "REFUSED",
    "ROLES",
    "ROLE_ORDER",
    "TAKES",
    "TURN",
    "Ask",
    "PageMaterial",
    "ask",
    "candidate_roles",
    "known",
    "page_blocks",
    "page_material",
    "revalidate",
    "signature",
]

#: The paper a `PageMaterial` states when its caller names none: `build_intent`'s own default
#: shape. A profile carries blocks and words and no geometry, so the box is the one fact a role
#: cannot read off its material, and the page a bar describes is the paper the page is drawn on.
DEFAULT_PAPER: Final[PageBox] = A4

#: The seven archetypes are the stance's closed registry (`registry.ARCHETYPES`); `turn` and the
#: `photo_essay` are the two pages ADR-0071 §2 allows once an edition, and neither is an
#: archetype there — a stance permits the essay as a *device* and rations the turn by its gesture
#: budget. One order, declared: it is the editorial order (a paper reaches for a reading page
#: before a briefs page) and, at equal points, the tie-break the search uses.
ROLE_ORDER: Final[tuple[str, ...]] = (*ARCHETYPES, "turn", "photo_essay")
ROLES: Final[frozenset[str]] = frozenset(ROLE_ORDER)
#: A gesture is a page that spends attention instead of carrying it (ADR-0071 §3).
GESTURES: Final[frozenset[str]] = frozenset({"feature", "turn", "photo_essay"})
#: Spent once an edition, whatever the budget.
ONCE: Final[frozenset[str]] = frozenset({"turn", "photo_essay"})
#: Roles that may sit beside themselves, because one story is continuing
#: (`docs/paper-stance-build.md` §3). Everything else twice in a row is the critic's `monotone`.
CONTINUING: Final[frozenset[str]] = frozenset({"reading", "catch-up"})

FRONT: Final[str] = "front"
READING: Final[str] = "reading"
CLOSE: Final[str] = "close"
TURN: Final[str] = "turn"
ESSAY: Final[str] = "photo_essay"
CATCH_UP: Final[str] = "catch-up"

#: The two verbs, and the kind they are spoken in. Never one word for both. The codes are spelled
#: with their kind, as `page.close` is, and they are the two the register does not hold yet: the
#: register task adds `page.earned`/`page.refused` with their witnesses, and until it does the
#: register test is red on exactly these two names (`harness-local/answers.md`, Q88 §1.4). A red
#: that names a missing row is the register working; a green that hid them would not be.
KIND: Final[str] = "page"
EARNED: Final[str] = "page.earned"
REFUSED: Final[str] = "page.refused"
#: The fact that says the ask below it is an alternative, not a requirement on its own.
FAILED: Final[str] = "lacked"

#: **The item scale's bar**: whether a read needs more than a sheet of material, asked before any
#: paper is chosen. The search that asks it is paper-blind by design (`pages.plan_sequence`
#: receives profiles and a stance, never a box), so the only sheet it can name is the contract's
#: own page floor — two of those is a read that cannot fit the sheet it would take. This is *not*
#: the page's bar: that one is computed from the box the page is drawn on (`page_blocks`), and the
#: two are allowed to disagree because they answer different questions (TASK-DK0337).
FEATURE_ITEM_BLOCKS: Final[int] = MIN_PAGE_BLOCKS * 2
#: `docs/paper-pages.md`: two stories earn a catch-up, three pictures a photo essay.
CATCH_UP_STORIES: Final[int] = 2
ESSAY_PICTURES: Final[int] = 3

MIN_ITEMS_PER_PAGE: Final[int] = 1
MAX_ITEMS_PER_PAGE: Final[int] = 3
#: How many items a page of each role takes: "the first 1-3 items that fit it"
#: (`docs/paper-stance-build.md` §3). A feature refuses a second story; a catch-up is a *run*.
TAKES: Final[Mapping[str, tuple[int, ...]]] = {
    FRONT: (1,),
    "feature": (1,),
    "reading": (1,),
    CATCH_UP: (2, 3),
    "briefs": (1, 2, 3),
    "department": (1, 2, 3),
    CLOSE: (0,),
    TURN: (1,),
    ESSAY: (1,),
}

#: The device that makes a role worth a sheet rather than a column. A page earns its device when
#: the stance permits it *and* the material supplies it; a feature with no picture and no
#: sentence to pull is a reading page wearing a display head.
SIGNATURE: Final[Mapping[str, tuple[str, ...]]] = {
    FRONT: ("band", "placard_index"),
    "feature": ("plate", "picture", "pull_quote"),
    "reading": ("pull_quote", "margin_note"),
    CATCH_UP: ("placard_index", "statistic"),
    "briefs": ("placard_index",),
    "department": ("picture", "plate"),
    TURN: ("band",),
    ESSAY: (ESSAY,),
    CLOSE: (),
}
#: The looks that print a media scope (`looks.DEFAULT_LOOKS`), so a department page is a question
#: about the tree's own catalogue of looks, and never about a second list of item kinds.
MEDIA_LOOKS: Final[frozenset[str]] = frozenset({"tile", "row"})
MEDIA_KINDS: Final[frozenset[str]] = frozenset(
    kind for kind, look in DEFAULT_LOOKS.items() if look in MEDIA_LOOKS
)


@dataclass(frozen=True)
class Ask:
    """What a role asked for, what the material offered, and which of the facts fell short.

    `wanted` and `have` share their keys, so `lacked` is `have` for the keys in `short`. A bar of
    `True` is a fact that must be present; two such bars in one row mean either will do, and both
    are named when neither is there, because a refusal that hides the alternative is a downgrade
    a reader cannot audit.
    """

    wanted: Mapping[str, Any]
    have: Mapping[str, Any]
    short: tuple[str, ...]

    @property
    def ok(self) -> bool:
        """True when the material meets every fact the role reads."""
        return not self.short

    def reason(self, role: str) -> Reason | None:
        """The refusal, or None when the role is earned."""
        if self.ok:
            return None
        return Reason(
            KIND,
            REFUSED,
            {
                "role": role,
                "wanted": dict(self.wanted),
                FAILED: {name: self.have[name] for name in self.short},
            },
        )


def _lead(rest: tuple[MaterialProfile, ...]) -> int:
    """The blocks of the story the page would open with: a page is named for its lead."""
    return rest[0].blocks if rest else 0


def _run(rest: tuple[MaterialProfile, ...], kind: str | None = None) -> int:
    """How many of the next items are short (or of `kind`): a page takes a run, not a skip.

    A page takes the next items in source order, so "two stories in flight" and "five short
    items" are about the run at hand. A long read in the middle of five briefs gets its own page
    first; the run that follows is what a briefs page can then reach.
    """
    count = 0
    for row in rest:
        if row.blocks >= MIN_PAGE_BLOCKS:
            break
        if kind is not None and row.kind != kind:
            break
        count += 1
    return count


def _page_worth(rest: tuple[MaterialProfile, ...], take: int, stance: Stance) -> Ask:
    """A lead, or a continuation: a page needs the contract's page-worth of blocks to hold."""
    blocks = _lead(rest)
    short = () if blocks >= MIN_PAGE_BLOCKS else ("blocks",)
    return Ask({"blocks": MIN_PAGE_BLOCKS}, {"blocks": blocks}, short)


def _feature(
    rest: tuple[MaterialProfile, ...],
    take: int,
    stance: Stance,
    *,
    bar: int | None = None,
) -> Ask:
    """A read that deserves a page, with a plate or a sentence to pull: the page's second voice.

    `bar` is the caller's scale. The search passes none and reads the item scale
    (`FEATURE_ITEM_BLOCKS`); `revalidate` passes the blocks the page it measured holds
    (`page_blocks`), because a fitted page is judged on the paper it is drawn on.
    """
    blocks = _lead(rest)
    window = rest[:take]
    needed = FEATURE_ITEM_BLOCKS if bar is None else bar
    plate = (stance.permits("plate") or stance.permits("picture")) and any(
        row.printable_pictures for row in window
    )
    quote = stance.permits("pull_quote") and any(row.quotation for row in window)
    short = (() if blocks >= needed else ("blocks",)) + (
        () if (plate or quote) else ("plate_or_quote",)
    )
    return Ask(
        {"blocks": needed, "plate_or_quote": True},
        {"blocks": blocks, "plate_or_quote": plate or quote},
        short,
    )


def _catch_up(rest: tuple[MaterialProfile, ...], take: int, stance: Stance) -> Ask:
    """Two or more short stories in flight: continuations of pieces the paper already carries.

    Judged on the items the page **takes**: a rule that counts the rest of the day and then takes
    three of it is a reason for material the page does not print (Q90 §2, defect 3).
    """
    window = rest[:take]
    stories = _run(window)
    short = () if stories >= max(CATCH_UP_STORIES, len(window)) else ("stories",)
    return Ask({"stories": CATCH_UP_STORIES}, {"stories": stories}, short)


def _briefs(rest: tuple[MaterialProfile, ...], take: int, stance: Stance) -> Ask:
    """An index of the day: the page takes a run of short items, or the digest it prints.

    Judged on the page's own window (Q90 §2, defect 3). A briefs page takes at most three items,
    so a five-item bar would be a promise about material on other pages; `docs/paper-pages.md`'s
    five is what makes a *day* brief-heavy, and a page that cannot hold five is a design change
    to the page, not a looser reason. The digest must be in the window, not merely behind it.
    """
    window = rest[:take]
    items = _run(window)
    digest = any(row.shape.kind == DIGEST for row in window)
    short = () if (items >= len(window) or digest) else ("short_items", "digest")
    return Ask(
        {"short_items": len(window), "digest": True},
        {"short_items": items, "digest": digest},
        short,
    )


def _department(rest: tuple[MaterialProfile, ...], take: int, stance: Stance) -> Ask:
    """A media scope: a run of one kind — tiles, a count, one line of context. Two kinds argue."""
    wanted = {"media_items": 1, "one_kind": True}
    if not rest or rest[0].kind not in MEDIA_KINDS:
        return Ask(wanted, {"media_items": 0, "one_kind": False}, ("media_items", "one_kind"))
    run = _run(rest, rest[0].kind)
    short = () if run >= take else ("one_kind",)
    return Ask(wanted, {"media_items": run, "one_kind": run >= take}, short)


def _turn(rest: tuple[MaterialProfile, ...], take: int, stance: Stance) -> Ask:
    """The page that turns the paper: a story with a line to set at 112px."""
    blocks = _lead(rest)
    first = rest[0] if rest else None
    voice = first is not None and bool(first.deck or first.quotation)
    short = (() if blocks >= MIN_PAGE_BLOCKS else ("blocks",)) + (
        () if voice else ("deck_or_quote",)
    )
    return Ask(
        {"blocks": MIN_PAGE_BLOCKS, "deck_or_quote": True},
        {"blocks": blocks, "deck_or_quote": voice},
        short,
    )


def _essay(rest: tuple[MaterialProfile, ...], take: int, stance: Stance) -> Ask:
    """A page whose reading is its pictures: one story that carries a set, not a picture."""
    pictures = len(rest[0].printable_pictures) if rest else 0
    short = () if pictures >= ESSAY_PICTURES else ("pictures",)
    return Ask({"pictures": ESSAY_PICTURES}, {"pictures": pictures}, short)


def _close(rest: tuple[MaterialProfile, ...], take: int, stance: Stance) -> Ask:
    """The back page is earned by the edition existing: it is the last page, or it is not."""
    return Ask({"page": "last"}, {"page": "last"}, ())


#: One author for each earn rule. The search asks this table, the refusal list asks it, and a
#: critic can ask it about a paper it is reading: the same answer, three readers.
_CHECKS: Final[Mapping[str, Callable[[tuple[MaterialProfile, ...], int, Stance], Ask]]] = {
    FRONT: _page_worth,
    "feature": _feature,
    "reading": _page_worth,
    CATCH_UP: _catch_up,
    "briefs": _briefs,
    "department": _department,
    CLOSE: _close,
    TURN: _turn,
    ESSAY: _essay,
}


def ask(
    role: str,
    rest: tuple[MaterialProfile, ...],
    stance: Stance,
    *,
    take: int = MIN_ITEMS_PER_PAGE,
    bar: int | None = None,
) -> Ask:
    """What this role asks of the material from `rest`, at `take` items. The material question.

    Where a page may sit, how much gesture budget is left and whether a once-an-edition page has
    been spent are sequence questions and live in `pages.py`: a caller asking this function is
    asking *could this day carry this page at all*.

    `bar` is the page scale's bar and only the feature reads it: a caller holding a fitted page
    passes the blocks that page holds on its own box (`page_blocks`); a caller holding only
    material passes none and gets the item scale (`FEATURE_ITEM_BLOCKS`).
    """
    if role == "feature":
        return _feature(rest, take, stance, bar=bar)
    return _CHECKS[role](rest, take, stance)


def page_blocks(box: PageBox, profile: MaterialProfile) -> int:
    """**The page scale's bar**: how many of this material's blocks one reading page holds here.

    The two scales are two questions. `FEATURE_ITEM_BLOCKS` asks whether a read needs more than a
    sheet, before a paper exists. This asks whether *this page* holds a sheet's worth of *this*
    material on *this* box, and it is the bar `revalidate` reads, because a page is measured on the
    paper it is drawn on. `FEATURE_BLOCKS` was one constant for both, which is the defect in its
    plainest form: written when a page held nine blocks, it refused nothing a page can hold on a
    drawn A4 page, and on a phone its number was wrong by half (TASK-DK0337).

    One author for a block's height: `pagination.estimate_height`, asked of the profile's own
    prose at the length of its mean block, so a paragraph of thirteen words is charged its line
    and gap rather than a number chosen here. `capacity_for` is the page's room after its own
    furniture and columns. The bar moves with the box and the material; the band the page test
    allows is a consequence of that arithmetic, not a number anyone wrote.
    """
    if profile.blocks <= 0:
        return 1
    mean_words = max(1, round(profile.words / profile.blocks))
    sample = " ".join(profile.prose.split()[:mean_words]) or profile.title
    height = estimate_height("paragraph", sample, box)
    if height <= 0:  # a box with no height: nothing fits, so ask for a page of material
        return 1
    return max(1, math.ceil(furniture.capacity_for(box, READING, 2) / height))


@dataclass(frozen=True)
class PageMaterial:
    """What one fitted page prints, as the facts a role reads.

    Not the item: the **page**. Its item identities, its block ranges, and a profile scoped to its
    own blocks — a paragraph may state the quotation on page four while the picture sits on page
    two, and a role judged on the item answers a question about a page nobody is printing (Q90).
    """

    items: tuple[str, ...]
    ranges: tuple[tuple[int, int], ...]
    profile: MaterialProfile
    #: The box this page is drawn on. A role's page-scale bar is read from it (`page_blocks`): the
    #: same page of the same material is a different question on the phone, and the answer moves
    #: with the paper rather than with a constant.
    box: PageBox = DEFAULT_PAPER

    @property
    def blocks(self) -> int:
        """How many blocks this page prints."""
        return self.profile.blocks

    def as_dict(self) -> dict[str, Any]:
        return {
            "items": list(self.items),
            "ranges": [list(row) for row in self.ranges],
            "blocks": self.blocks,
            "page_blocks": page_blocks(self.box, self.profile),
            "pictures": len(self.profile.printable_pictures),
            "quotation": self.profile.quotation is not None,
            "figures": len(self.profile.figures),
            "kind": self.profile.kind,
        }


def page_material(
    profile: MaterialProfile,
    body: Sequence[Mapping[str, Any]],
    ranges: Sequence[tuple[int, int]],
    box: PageBox | None = None,
    *,
    items: Sequence[str] = (),
) -> PageMaterial:
    """Scope an item's profile to what one page prints: its blocks, quotation, pictures, figures.

    The profile is *re-scoped*, never copied into a second set of rules: `ask` still reads one
    shape of facts, so the earn rule has one author and the page and the sequence cannot disagree
    about what "a picture" means.

    `box` is the paper this page is drawn on, and it is the caller's because only the caller knows
    it: `build_intent` is told a shape, `pages.plan_sequence` is told nothing. That is why the
    page's bar is read from it and the item's bar is not.
    """
    blocks = [index for start, end in ranges for index in range(start, end)]
    inside = frozenset(blocks)
    scoped = replace(
        profile,
        blocks=len(blocks),
        words=sum(
            len(str(body[index].get("text") or "").split())
            for index in blocks
            if 0 <= index < len(body)
        ),
        headings=tuple(index for index in profile.headings if index in inside),
        printable_pictures=tuple(
            row for row in profile.printable_pictures if row.block in inside
        ),
        quotation=(
            profile.quotation
            if profile.quotation is not None and profile.quotation.block in inside
            else None
        ),
        figures=tuple(row for row in profile.figures if row.block in inside),
    )
    return PageMaterial(
        items=tuple(items) or (profile.id,),
        ranges=tuple((start, end) for start, end in ranges),
        profile=scoped,
        box=DEFAULT_PAPER if box is None else box,
    )


def revalidate(role: str, material: PageMaterial, stance: Stance) -> tuple[str, Reason | None]:
    """The role a fitted page carries, and the refusal when its own material cannot carry it.

    The sequence proposes a role for a unit of material; the paginator decides what a page prints.
    This is where the two meet, and it is one-directional on purpose: a proposal this page's
    material cannot carry becomes `reading` — the page that always prints — and the refusal names
    what the proposal wanted and what this page had. Never the item's material on another page
    (Q90 §1): a `feature` earned by a picture on page five is a label for material nobody prints.
    """
    if role in (FRONT, READING, CLOSE):
        # `front` is a positional claim — *this page opens the item* — and the contract has
        # already decided it by choosing a page that holds the item's first block; a front page
        # that happens to hold seven blocks instead of eight is still page one. `reading` and
        # `close` are the fallbacks: one always prints, the other needs nothing.
        return role, None
    # The page's question, at the page's scale: does this page hold a sheet's worth of this
    # material *on the box it is drawn on*? A phone page holds half the blocks an A4 page does, so
    # the bar is the box's, never a number written for the paper the search imagined.
    bar = page_blocks(material.box, material.profile) if role == "feature" else None
    offer = ask(role, (material.profile,), stance, bar=bar)
    if offer.ok:
        return role, None
    return READING, offer.reason(role)


def known(role: str) -> bool:
    """Is this a role the paper has? A caller validates a name before it asks about a material."""
    return role in _CHECKS


def candidate_roles(stance: Stance) -> tuple[str, ...]:
    """The roles this voice prints, in the declared order.

    `[pages] allowed` is the stance's list of archetypes, and `refuses` its word against a page or
    a device it will not draw. The two gesture pages answer to their own registry: a stance
    permits the `photo_essay` as a device, and the `turn` is rationed by the gesture budget
    instead, because the loader's archetype registry has no entry for it.
    """
    found: list[str] = []
    for role in ROLE_ORDER:
        if role in stance.refuses:
            continue
        if role in ONCE:
            if role == ESSAY and not stance.permits(ESSAY):
                continue
            found.append(role)
        elif role in stance.pages:
            found.append(role)
    return tuple(found)


def _supplies(device: str, window: tuple[MaterialProfile, ...]) -> bool:
    """Does the material give the page this device? A device the story cannot supply is air."""
    if device in {"plate", "picture"}:
        return any(row.printable_pictures for row in window)
    if device in {"pull_quote", "margin_note"}:
        return any(row.quotation for row in window)
    if device == "statistic":
        return any(row.figures for row in window)
    return True  # a band, a placard index, a photo essay: furniture the page can always draw


def signature(role: str, window: tuple[MaterialProfile, ...], stance: Stance) -> bool:
    """The page's signature device: permitted by the stance, and supplied by its own material."""
    return any(
        stance.permits(device) and _supplies(device, window)
        for device in SIGNATURE.get(role, ())
    )
