"""The records a pour carries: the session state, one page, one rollback mark, one take.

These are data, not decisions. Keeping them here lets `pour.py` and its mixins own the
placement rules alone and stay under the module ceiling (ADAGENTS structural rule 3).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..block_parts import Part
from ..columns import Item
from ..measure.fits import Growable
from ..plan_assemble import Edition
from ..section_types import Section


class _PourState:
    """The session state a pour carries between sections, declared once.

    `pour.py`'s `_Pour` initialises it; the page, section and fill mixins read and write
    it. The declaration lives here so each mixin type-checks against the same fields
    without importing the class that owns them.

    The stubs below are the lanes' cross contract: the calls a lane makes into another
    lane, declared once so each mixin type-checks (the type checker does not see across
    mixin boundaries). `_Pour` composes all three mixins, and each stub's real body is the
    owning lane's definition, which stands first in the method order. A stub left without a
    lane's definition would refuse at once: the contract is stated, not implied.
    """

    max_pages: int
    style: Style
    frame: Frame
    cuts: Mapping[str, Cut]
    edition: Edition
    offset: int
    reserve: int
    run: Section | None
    pool: dict[str, list[Item]]
    last_group: str
    rundown_started: bool
    top: int
    bottom: int
    column_widths: list[int]
    pages: list[_PageState]
    crowns: list[Reason]
    reached: list[Reason]
    page: _PageState

    # --- the lanes' cross contract -----------------------------------------------------
    # pour_page:
    def open_page(
        self,
        *,
        stock: bool = False,
        air: bool = False,
        section: str = "",
        stock_ground: str | None = None,
    ) -> None:
        raise NotImplementedError

    def close_page(self) -> None:
        raise NotImplementedError

    def _mark(self) -> _Mark:
        raise NotImplementedError

    def _roll_back(self, mark: _Mark) -> bool:
        raise NotImplementedError

    def _air_share(self) -> float:
        raise NotImplementedError

    def _record_grow(self, head: Sequence[Part], start: int, top_px: int) -> None:
        raise NotImplementedError

    # pour_section:
    def _columns_of(self, section: Section) -> list[int]:
        raise NotImplementedError

    def _group_head(self, label: str) -> Callable[[int], Item]:
        raise NotImplementedError

    # pour_fill:
    def _level(self, items: Sequence[Item], start: int, limit: int) -> _Taken | None:
        raise NotImplementedError

    def _take(self, items: Sequence[Item], start: int, height: int) -> _Taken:
        raise NotImplementedError

    def _write(self, taken: _Taken, *, room_px: int = 0) -> None:
        raise NotImplementedError

    def _fill(self, items: Sequence[Item], start: int, height: int, moves: list[str]) -> _Taken:
        raise NotImplementedError

    def _limit(self, parts: Sequence[Part]) -> None:
        raise NotImplementedError


@dataclass
class _PageState:
    """One page while it is being filled."""

    n: int
    y: int
    primitives: list[Primitive] = field(default_factory=list)
    feats: list[str] = field(default_factory=list)
    rids: list[str] = field(default_factory=list)
    notes: list[int] = field(default_factory=list)
    section: str = ""
    desk_id: str = ""
    """The desk whose content occupies this page, when the section states one."""
    label: str = ""
    stock: bool = False
    stock_ground: str | None = None
    """The ground a stock page prints on, when the section states one: a beat's dark room.
    Absent keeps the Look's stock the desk's ground resolves to."""
    air: bool = False
    slack: int = 0
    fit: list = field(default_factory=list)
    finding: Reason | None = None
    grow: Growable | None = None
    closed: bool = False
    own: str = ""
    """The item whose body lines this page prints: the page is that piece's own (§13).

    A page that carries a body's words takes no other item's text. The owner's fill order
    (docs/composition-engine-decisions.md) gives the main's last page to its own pull quote
    first, then to a story from the same thread, and to empty paper when nothing earns the
    room; an unrelated item from the same outlet never fills it. `_collect` sets this when
    a `body:` item prints, so the pour knows whose page it is holding.
    """


@dataclass(frozen=True)
class _Mark:
    """Where the pour stood before a section's head printed: page, foot, and what it named."""

    pages: int
    y: int
    primitives: int
    feats: int
    rids: int
    notes: int
    finding: Reason | None


@dataclass(frozen=True)
class _Taken:
    """What one page's columns took: the items, where the pour stands, and how many."""

    placed: list[list[Item]]
    end: int
    items_placed: int


#: Pages a pour may make for each item, beyond a fixed allowance. No real edition comes near
#: it: the bound exists so a rule that loops refuses at once instead of eating the host's memory.
PAGES_PER_ITEM = 4
PAGES_ALLOWANCE = 20

#: The most rundown rows a page that falls short may start (`flow.js`'s `filler()`).
FILLER_MAX_ROWS = 12

#: The least room a page must leave before the rundown rows are worth starting (§7.4 step 6).
FILLER_MIN_ROOM_PX = 60


def page_bound(*, items: int) -> int:
    """The most pages a pour of `items` column items may make before it refuses."""
    return PAGES_ALLOWANCE + PAGES_PER_ITEM * items
