"""Define section data and the state used to assemble it."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .block_parts import Part
from .column_items import src_key
from .columns import Item
from .notices import Notices

#: What a feature prints as. The style's section rules decide; these are the cases.
SECTION_LEAD = "lead"


SECTION_ARTICLE = "article"


SECTION_MIXED = "mixed"


SECTION_RUNDOWN = "rundown"


SECTION_DESK = "desk"


@dataclass(frozen=True)
class SectionGroup:
    """One named group of the rundown, kept whole until the pour reaches the rundown.

    A page that falls short starts up to twelve of its own group's rows on itself
    (page kit §7.4 step 6), so which rows the rundown prints, and the number its group head
    shows, are only known after the pages before it are filled. `head(n)` prints the group's
    head for the `n` rows still to come; every row carries the same `group_id`.
    """

    label: str
    rows: tuple[Item, ...]
    head: Callable[[int], Item]


@dataclass(frozen=True)
class Offers:
    """The days a listing may still reach: material the page may ask for, never rows it owes.

    `days` holds one tuple of items per day, each led by its gap, in time order. The pour
    prints whole days into the room the section's last page leaves, opens no page for them,
    and stops at the first day that does not fit (`pour._reach`). `window_days` and
    `reach_days` are the format's two rows, carried so the reason can name its parameters.
    """

    days: tuple[tuple[Item, ...], ...]
    window_days: int
    reach_days: int


@dataclass(frozen=True)
class Section:
    """One section of the edition: its head (if any) and the items poured after it.

    A section that is materialised when it is poured states `groups` instead of `items`: the
    rundown is the one, because a short page before it may take rows out of it (§7.4 step 6).
    `head_of(n)` then prints its head for the `n` rows it still holds, and `feature_groups`
    says which group each of the edition's features belongs to, which is the key the filler
    matches on.
    """

    name: str
    section_id: str
    items: tuple[Item, ...]
    head: tuple[Part, ...] = ()
    role: str | None = None
    features: tuple[str, ...] = ()
    rids: tuple[str, ...] = ()
    label: str = ""
    starts_page: bool = False
    air: bool = False
    """Whether the page this section opens is deliberately air (§2c): the rest and the feature
    opener are the whole of their page, so no filler row runs under them."""
    stock: bool = False
    stock_ground: str | None = None
    """The ground the section's stock page prints on (ADR-0121): a beat's dark room takes the
    still's own night tone. Absent keeps the Look's stock the desk row states."""
    stream: bool = True
    head_below_px: int = 0
    """The space a section's head leaves under itself before its first item (§7.2): the lead
    and an article state 24 px (`flow.js`'s `leadHead.below` / `longHead.below`), a notice 0."""
    groups: tuple[SectionGroup, ...] = ()
    head_of: Callable[[int], tuple[Part, ...]] | None = None
    feature_groups: Mapping[str, str] = field(default_factory=dict)
    width_px: int | None = None
    """The width of the one column this section pours into, where it is one block and not the
    frame's columns: the rundown's 520 px `groups` block (§5). None pours the frame's columns."""
    desk_id: str | None = None
    """The owning desk, or None for legacy sections; tempo never crosses its boundary."""
    pages: object | None = None
    """The page compositor filling this section (`flow/compose_page.py`), or None.

    A department that prints in a page format is composed, not poured: the filler hands the
    pour one item a page, already filled to the foot (`flow/compose_page.place`). The type is
    `PageFiller`, which is written here as `object` because `sections` builds sections and
    does not compose pages; `pour` is the one caller and it imports the compositor.
    """
    offers: Offers | None = None
    """The listing days the page may ask for after this section's own rows (`Offers`)."""
    finding: Reason | None = None
    """What this section had to choose rather than refuse, as a structured reason. A composed
    department states the page template it printed in here (`layout`/`page.template`), and the
    edition collects it beside its glyph and arrangement reasons (`book._layout_findings`).
    """

    def item_count(self) -> int:
        """Every item this section can print, whether it holds them or builds them later."""
        return len(self.items) + sum(len(group.rows) for group in self.groups)


@dataclass
class Built:
    """The working state while the sections are built: notes, pairings, the notice run."""

    style: Style
    plan: EditorialPlan
    facts: Mapping[str, ItemFacts]
    cuts: Mapping[str, Cut]
    frame_width: int
    column_width: int
    gutter_px: int
    scale: float
    notes: int = 0
    paired: set[str] = field(default_factory=set)
    sections: list[Section] = field(default_factory=list)
    notices: Notices | None = None
    lead_picture: Picture | None = None
    lead_picture_stated: bool = False
    type_scale: TypeScale = field(default_factory=TypeScale)
    pairing_on_cover: bool = False
    #: Paired items the cover did not hold: the rundown prints them as ordinary rows.
    returned: list[str] = field(default_factory=list)
    #: One reason per pairing line the paper does not print, so the plan says where its items go.
    pairing_returns: list[Reason] = field(default_factory=list)
    #: The frame's column widths, in order: a row spans them (DK0404).
    column_widths: tuple[int, ...] = ()
    #: The frame this cut label's numbers are keyed to.
    frame_id: str = "a4"
    #: The frame's current cap for each edited cut, when fit has lowered one (`book.py`).
    cut_ends: dict[str, int] = field(default_factory=dict)
    #: Stories printed as briefs because the paper's page budget allowed only so many reads
    #: (owner, D150): one structured reason each, named on the plan.
    read_demoted: list[Reason] = field(default_factory=list)
    openers_used: list[str] = field(default_factory=list)
    opener_refused: dict[str, str] = field(default_factory=dict)
    """Rows refused for a measured reason, by item: `room` today."""
    """The opener directions this paper has already used, in order (AMENDMENT 2)."""
    #: The arrangement each department prints in, by desk id (`arrange.py` chooses it).
    arrangements: Mapping[str, str] = field(default_factory=dict)
    #: The page template each department prints in, by desk id (`arrange.py` searches them).
    #: A desk the map does not name keeps `deskflow.TEMPLATE_ORDER`'s first that fits.
    templates: Mapping[str, str] = field(default_factory=dict)
    #: The judged cast pages each crowned department crowns, by page number and item id
    #: (`arrange.py` names them from the equal-form paper; `crown.CrownedFiller` prints them).
    crowns: Mapping[int, str] = field(default_factory=dict)
    #: The desk being printed, or None on the legacy path: every section it makes carries it,
    #: so tempo never yields across a desk boundary (the owner's decision, 16 November).
    desk_id: str | None = None
    #: The picture addresses the paper has already drawn, by host and path (`pieces.src_key`):
    #: a picture appears once in an edition, and a continuation draws the item's second
    #: picture or none (the owner's rule, 17 November). Everything that prints a picture
    #: records it here, so the lead's head and its body cannot draw one file twice.
    drawn: set[str] = field(default_factory=set)


def make_section(state: Built, **fields: object) -> Section:
    """One section of the edition, owned by the desk the builder is printing for.

    The desk is stamped here and nowhere else: a section without it would let tempo yield
    across a desk boundary, which the owner's decision of 16 November forbids.
    """
    return Section(**{**fields, "desk_id": state.desk_id})  # type: ignore[arg-type]


def record_drawn(state: Built, parts: Sequence[Part]) -> None:
    """Note the pictures a rendered block prints, so no page draws one file twice."""
    for part in parts:
        if part.type == "picture" and part.src:
            state.drawn.add(src_key(part.src))


class Sections(list[Section]):
    """The edition's sections, and the reasons its build learned that belong to no one page.

    A list, because every caller (the pour, the glyph and layout readings, the tests) walks it
    as one. The reasons ride beside it so the edition can state them on the plan: a pairing line
    the paper does not print is a fact about the paper, not about the page it left (§8.0).
    """

    def __init__(self, sections: Sequence[Section], returns: Sequence[Reason] = ()) -> None:
        super().__init__(sections)
        self.pairing_returns: tuple[Reason, ...] = tuple(returns)
