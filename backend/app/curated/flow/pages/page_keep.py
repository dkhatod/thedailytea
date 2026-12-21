"""What a page move keeps: the words on the pages the reader still gets.

The empty floor and the fill ladder may end a read one page earlier (owner, D183/D198). A
shortening that also changes the ink of a page both papers print loses words to a layout, which
ADR-0121 forbids. A move that keeps or adds a page is the other direction (the ladder filling a
short last page): it may reflow a kept page, but the read must never print fewer words than
before. Both measurements read the composed pages, never a paragraph count.
"""

from __future__ import annotations

from app.curated.contracts.page_plan import PagePlan


def body_page_words(paper: PagePlan, item_id: str) -> dict[int, int]:
    """The words of one body's own ink on each page that prints it."""
    found: dict[int, int] = {}
    for page in paper.pages:
        words = sum(
            len(line.text.split())
            for primitive in page.primitives
            if primitive.item_id == item_id
            and (primitive.group_id or "").startswith(("body:", "pull:"))
            for line in primitive.lines
        )
        if words:
            found[page.n] = words
    return found


def keeps_pages(before: PagePlan, after: PagePlan, item_id: str) -> bool:
    """Whether a move leaves the reader at least the words it kept."""
    old = body_page_words(before, item_id)
    new = body_page_words(after, item_id)
    if len(new) < len(old):
        return all(new.get(page) == words for page, words in old.items() if page in new)
    return sum(new.values()) >= sum(old.values())
