"""One owner for what a page does to a story's run: open it, carry it, or end it.

A story's own ink is more than its body: a feature page opens it with a title
(open_item_id) and an exhibit plate, and the body follows on the next page. The hole
and band ladder, and the continuation marker, both need that same answer, so this module
is the one table of story-bearing group families and the one walk over the pages.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from app.curated.contracts.page_plan import Page, PagePlan

# why: story-bearing families exclude reuse families that do not continue a run · ADR-0121
STORY_FAMILIES = frozenset({"body", "tail", "pull", "card", "exhibit", "feature"})

# why: only body and tail flow continuous story text across a page · ADR-0121
FLOW_FAMILIES = frozenset({"body", "tail"})


def family(group_id: str | None) -> str:
    """The group's family: its prefix before the first colon."""
    return (group_id or "").split(":")[0]


def story_ids(parts: Iterable[object]) -> set[str]:
    """Every story the parts open or carry in one of the story-bearing families."""
    out: set[str] = set()
    for part in parts:
        opened = getattr(part, "open_item_id", None)
        if isinstance(opened, str) and opened:
            out.add(opened)
        item_id = getattr(part, "item_id", None)
        if (
            isinstance(item_id, str)
            and item_id
            and family(getattr(part, "group_id", None)) in STORY_FAMILIES
        ):
            out.add(item_id)
    return out


def page_stories(page: Page) -> set[str]:
    """The stories a page opens or carries."""
    return story_ids(page.primitives)


def story_continues(previous: Sequence[object] | None, item: object) -> bool:
    """Whether item continues a story one of previous's primitives opened or carried.

    A body or tail item flows a story onto a new page; the previous page may have opened
    it with its title or plate, or carried its earlier body. A card that starts a new page
    for a story whose previous page only opened it (no body/tail yet) is that story's first
    body page too; a card after the story's body already printed is a re-use, not a flow.
    """
    item_id = getattr(item, "item_id", None)
    if not isinstance(item_id, str) or not item_id:
        return False
    if not previous:
        return False
    carried = story_ids(previous)
    if item_id not in carried:
        return False
    family_name = family(getattr(item, "group_id", None))
    if family_name in FLOW_FAMILIES:
        return True
    if family_name != "card":
        return False
    return not any(
        part_id == item_id and family(getattr(part, "group_id", None)) in FLOW_FAMILIES
        for part in previous
        for part_id in (getattr(part, "item_id", None),)
    )


def continues(paper: PagePlan) -> dict[int, int]:
    """Pages whose story run goes on, mapped to the nearest later page that carries it.

    One backward pass over the pages in reading order: a page's run goes on when a later
    page carries one of the stories this page opens or carries, and the page a reader
    turns to is the first of those.
    """
    nearest: dict[str, int] = {}
    found: dict[int, int] = {}
    for page in reversed(paper.pages):
        mine = page_stories(page)
        later = [nearest[story] for story in mine if story in nearest]
        if later:
            found[page.n] = min(later)
        for story in mine:
            nearest[story] = page.n
    return found


def run_ended(paper: PagePlan) -> set[int]:
    """The pages no later page continues: a run ends where its own flow stops."""
    carried = continues(paper)
    return {page.n for page in paper.pages if page.n not in carried}
