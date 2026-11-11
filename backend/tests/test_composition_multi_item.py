"""DK0291 phase 1: the invariants a multi-item edition must not break.

The edition prints one item today (`long-read` holds three of four). Before the sequence can place
more, the two rules that make one-item composition safe must be pinned, because they are the ones
an edition of several stories is most likely to break:

* a **fold never merges two stories** — the page would print one story under another's head, which
  is the reason the fold is restricted to one piece in the first place;
* a page's **identity is its own piece's**, so a height measured for one page cannot be filed under
  a page that prints two.

The last test records today's behaviour — one item printed, the rest held with a reason — so the
change that prints them is visible in the suite rather than assumed.
"""

from __future__ import annotations

from app.composition.intent import build_intent
from app.composition.intent.folding import candidate_key, earn_pages
from app.composition.intent.geometry import A4
from tests._fold_support import fit_with, folded, stated, thin


def two_stories() -> dict[int, tuple[str, str, str | None]]:
    """Page 1 holds story A's two blocks, page 2 the thin first block of story B."""
    return {
        0: ("A", "section", "Story A"),
        1: ("A", "section", "Story A"),
        2: ("B", "section", "Story B"),
    }


def test_a_fold_never_merges_two_stories():
    """The invariant: a fold across stories is refused, and the record says why."""
    earned = earn_pages(fit_with((30.0,)), owner=two_stories(), box=A4)

    assert [page.blocks for page in earned.pages] == [(0, 1), (2,)], "two stories stay two pages"
    assert folded(earned) == [], "no page may merge two stories"
    record = thin(earned)[0]
    assert record.params["why"] == (
        "its piece was opened on another page: a fold moves a break mid-story"
    )
    assert record.params["page"] == 2


def test_a_merged_page_of_two_stories_is_not_the_page_either_story_printed():
    """A height filed for one page cannot verify a page that prints two: the keys differ."""
    first = stated((0, 1), head=("A", "", ""))
    second = stated((2,), head=("B", "", ""))

    merged = candidate_key(first.merged_with(second))
    assert merged != candidate_key(first), "the merge is not the page story A printed"
    assert merged != candidate_key(second), "and it is not the page story B printed"



def item(ident: str, *, blocks: int) -> dict:
    return {
        "id": f"item-{ident}",
        "title": f"Story {ident}",
        "source": "The Harbour Gazette",
        "byline": "A. Correspondent",
        "deck": "",
        "kind": "article",
        "url": f"https://example.invalid/{ident}",
        "body": [
            {"kind": "paragraph", "text": f"Paragraph {n} of {ident}. " * 12} for n in range(blocks)
        ],
        "image": None,
    }


def test_today_the_edition_prints_one_item_and_holds_the_rest():
    """The baseline phase 1 changes: one item prints, the others are held with a reason.

    When the loop lands this test's assertion changes to "both print"; it is here so that change is
    visible in the suite. The loop cannot land in this round: a page's blocks are indices into the
    *lead's* body and `plan.py` resolves them there, so a second item's page would print the lead's
    blocks under its own head (measured: page headed "Story a" drawing item b's first paragraph).
    """
    material = {
        "schema": 1,
        "name": "multi",
        "blurb": "",
        "sections": [],
        "items": [item(ident, blocks=3) for ident in ("a", "b", "c")],
    }
    contract = build_intent(material)

    assert [held.reason.code for held in contract.held] == ["held.not-in-this-edition"] * 2
    assert all(held.reason.params["order"] != 0 for held in contract.held)
