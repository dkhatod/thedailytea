"""A main's last page carries the main's own words only (curated-edition-design §13).

The owner's order (30 November 2026): "When the main article's last page has room, an earned
pull quote fills it first (one per page at most), then a story from the same thread or topic;
an unrelated item from the same outlet never fills it, and empty paper is allowed when nothing
earns the room."

Two rules carry that order, and both are pinned here:

* the pour never writes another item's text on a page that carries a body's own lines, and it
  never fills such a page with rundown rows (`test_curated_pour.py` owns the rest of §7);
* the stream a main is built from does not append a pairing block at all: the pairing's items
  return to the rundown they left, so the desk or the back of the paper prints them as rows and
  no item is lost (`flow/returned_pairings.py` is the same door a video lead's cover uses).
"""

from __future__ import annotations

from app.curated.flow import compose
from app.curated.flow.section_types import Section, SectionGroup
from app.curated.styles import load_style
from tests.curated_fixture import EDITIONS, load_editions, load_facts
from tests.test_curated_pour import at, box, section

STYLE = load_style()

#: The fixture day whose lead prints a full body AND an editor's pairing on that lead.
PAIRED = "heavy"


def body_owner(page) -> set[str]:
    """The items whose `body:` lines the page prints."""
    return {p.item_id for p in page.primitives if (p.group_id or "").startswith("body:")}


def test_a_short_page_that_prints_a_body_takes_no_other_item() -> None:
    """§13: the page the main's words end on prints the main's words, and nothing else.

    The stream ends with another item's block (a pairing line, a member's row). The page is
    levelled to what the body needs, and the block that belongs to another piece starts the
    next page — it is not squeezed in beside the last of the main's lines.
    """
    own = [box(30, item_id="x", group_id="body:0") for _ in range(20)]
    stranger = box(30, item_id="y", group_id="pairing:x")
    poured = at(section(*own, stranger))
    assert len(poured.pages) == 2, "the other item starts a page of its own"
    assert "y" not in printed_items(poured.pages[0])
    assert "y" in printed_items(poured.pages[1])


def test_a_page_that_prints_a_body_is_not_filled_with_rundown_rows() -> None:
    """§13: a body's page is never topped up from the rundown (`flow.js`'s `filler()`).

    The short page's own filler exists so the last line of a page is not white space (§7.4
    step 6). On a page that carries a main's last words that move is refused: the owner's
    first fill is the article's own pull quote, and an unrelated row is not a stand-in.
    """
    own = [box(30, item_id="x", group_id="body:0") for _ in range(4)]
    rundown = Section(
        name="rundown",
        section_id="rundown",
        items=(),
        groups=(
            SectionGroup(
                label="To read",
                rows=tuple(box(60, item_id=f"a{i}", group_id="rundown:read") for i in range(6)),
                head=lambda n: box(36, group_id="rundown:read"),
            ),
        ),
        head_of=lambda n: (),
    )
    poured = at(section(*own), rundown)
    first = poured.pages[0]
    assert body_owner(first) == {"x"}
    assert "a0" not in printed_items(first), "no rundown row tops up the body's page"


def test_a_main_s_pairing_returns_to_the_rundown_it_left() -> None:
    """§13: the pairing block never prints beside the main; its items print as rows.

    The paired items left the rundown to travel with the feature (the editor's decision), so
    when flow refuses them the main's page they return through `returned.with_returned`, which
    the desk or the rundown prints as ordinary rows: no item is lost and none prints twice.
    The positive control is the count: every paired item is on the paper exactly once.
    """
    plan = next(one for one in load_editions() if one.edition_id == EDITIONS[PAIRED])
    facts = load_facts()
    pairing = next(one for one in plan.pairings if one.feature_id == plan.lead)
    composed = compose(style=STYLE, plan=plan, facts=facts)
    lead_pages = [page for page in composed.pages if plan.lead in body_owner(page)]
    assert lead_pages, "the fixture's lead prints a body"
    for page in lead_pages:
        for item_id in pairing.item_ids:
            assert not [p for p in page.primitives if p.item_id == item_id], (
                f"{item_id} prints on the main's page {page.n}"
            )
    for item_id in pairing.item_ids:
        pages = [
            page.n for page in composed.pages if any(p.item_id == item_id for p in page.primitives)
        ]
        assert len(pages) == 1, f"{item_id} prints on {pages}, not once"


def printed_items(page) -> set[str]:
    """The item ids whose words a page prints."""
    return {p.item_id for p in page.primitives if p.item_id}
