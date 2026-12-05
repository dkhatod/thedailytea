"""The records a pour carries: one page, one rollback mark, one column take.

These are data, not decisions. Keeping them here lets `pour.py` own the placement rules
alone and stay under the module ceiling (ADAGENTS structural rule 3).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Primitive

from .columns import Item
from .fits import Growable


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
    (curated-edition-design §13) gives the main's last page to its own pull quote first, then
    to a story from the same thread, and to empty paper when nothing earns the room; an
    unrelated item from the same outlet never fills it. `_collect` sets this when a `body:`
    item prints, so the pour knows whose page it is holding.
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
