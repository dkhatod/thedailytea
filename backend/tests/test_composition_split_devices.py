"""A device belongs to the page that holds the material it repeats, so a split cannot copy it.

The reviewer found this in a rendered edition: `split_at_boundaries` handed `page.repeats` to
every group it created, so one pull quote printed on two consecutive pages (A2 and A3 of
`long-read`), spent attention twice, and charged its height twice. Deduplicating the finished
list would fix the count and leave the quote on the wrong page, so these tests assert the
**association**: the page that ends up with the repeat is the page holding the block it repeats.
"""

from __future__ import annotations

from dataclasses import replace

from app.composition.intent.boundaries import split_at_boundaries
from app.composition.intent.geometry import A4
from app.composition.intent.pagination import Fitted
from app.composition.intent.terms import Reason


def fitted(number: int, blocks: tuple[int, ...], repeats: tuple[tuple[str, float], ...] = ()):
    return Fitted(number, blocks, 0.0, 0.0, Reason("break", "break.capacity", {}), repeats=repeats)


def stated(page: Fitted, *sources: int) -> Fitted:
    """The same page, saying which block each of its repeats repeats."""
    return replace(page, repeats_from=sources)


def owner_of(*stories: tuple[str, tuple[int, ...]]) -> dict[int, tuple[str, str, str | None]]:
    return {
        block: (key, "article", f"{key} story") for key, blocks in stories for block in blocks
    }


HEIGHTS = {0: 100.0, 1: 100.0, 2: 100.0, 3: 100.0}


def split(pages, owner, *names):
    return split_at_boundaries(
        pages,
        owner=owner,
        heights=HEIGHTS,
        box=A4,
        findings=(),
        roles=names,
    )


def test_a_split_does_not_print_the_quote_twice():
    """The defect as the reviewer reproduced it: one page, one repeat, two owners, two repeats."""
    pages = [fitted(1, (0, 1, 2, 3), (("pull_quote", 40.0),))]
    result = split(pages, owner_of(("a", (0, 1)), ("b", (2, 3))), "front", "reading")

    printed = [(page.number, page.repeats) for page in result.pages if page.repeats]
    assert len(printed) == 1, f"the quote printed on {len(printed)} pages: {printed}"


def test_the_quote_lands_on_the_page_that_holds_the_block_it_repeats():
    """The stronger half: the source block is in the *second* group, so the quote moves there."""
    # The pull quote repeats block 3, which belongs to the second story: a plain dedup leaves it
    # on page 1, under the wrong story's head.
    pages = [fitted(1, (0, 1, 2, 3), (("pull_quote", 40.0),))]
    pages = [stated(page, 3) for page in pages]

    result = split(pages, owner_of(("a", (0, 1)), ("b", (2, 3))), "front", "reading")

    assert result.pages[0].repeats == (), "page 1 holds no block the quote repeats"
    assert result.pages[1].repeats == (("pull_quote", 40.0),)


def test_the_height_charge_follows_the_quote():
    """A page pays for what it prints: the moved repeat is charged once, on its own page."""
    pages = [fitted(1, (0, 1, 2, 3), (("pull_quote", 40.0),))]
    pages = [stated(page, 3) for page in pages]

    result = split(pages, owner_of(("a", (0, 1)), ("b", (2, 3))), "front", "reading")

    assert result.pages[0].used_px == 200.0, "two blocks, no repeat"
    assert result.pages[1].used_px == 240.0, "two blocks and the quote it carries"


def test_a_page_that_cannot_say_what_its_repeat_repeats_keeps_it_on_the_first_piece():
    """A source the page does not state is not "every piece holds it": one copy, and a record."""
    pages = [fitted(1, (0, 1, 2, 3), (("pull_quote", 40.0),))]
    result = split(pages, owner_of(("a", (0, 1)), ("b", (2, 3))), "front", "reading")

    printed = [(page.number, page.repeats) for page in result.pages if page.repeats]
    assert printed == [(1, (("pull_quote", 40.0),))], f"the quote printed as {printed}"
    unstated = [row for row in result.findings if row.code == "device.source-unstated"]
    assert len(unstated) == 1, "silence is not the outcome of an unstated source"
    assert unstated[0].params["page"] == 1, "the record names the page that kept it"

    assert result.pages[0].used_px == 240.0, "the page that prints it pays for it"
    assert result.pages[1].used_px == 200.0, "the page that lost it does not"
