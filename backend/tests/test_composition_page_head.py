"""The head above a page's body is that page's own, not the edition's.

`harness-local/answers.md` Q103 §2. `folding`'s key docstring said *"every page of the slice is cut
from the lead item, whose head is always these words"* and handed every page the lead's three
digests, deciding only whether to suppress them (`continued = role != "front"`). A page that
opens a **different piece** then states a head nobody prints: the fold either refuses it (`head`, a
lost verification) or matches a page it should not — and a paper whose page one is a `briefs` page
made it reachable on every build.

The rule now: the title is the piece the page opens, the deck and byline print only on the page
that introduces the story, and nothing keys on the page number. One statement of it
(`heads.head_words`), read by the contract (which states the page's head), the plan (which draws it)
and the fold (which keys a measured height by it).

The falsifier below is the reviewer's: a two-piece edition where page 1 opens piece A and
pages 2 and 3 belong to piece B. Folding 2+3 must bind **B's** head. Under the old rule the sheet
stated either nothing or A's title over a page that prints B's.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from app.composition.intent import build_intent, surface_plan
from app.composition.intent.folding import (
    MIN_PAGE_SHARE,
    PageIdentity,
    candidate_key,
    head_digests,
    stated_pages,
    text_digest,
)
from app.composition.intent.geometry import A4
from app.composition.intent.pages import PlannedPage, plan_sequence
from app.composition.intent.pagination import Fitted, PageFit
from app.composition.intent.profile import profile_material
from app.composition.intent.segments import own_title
from app.composition.intent.terms import Reason
from app.composition.stance import STANCE_DIR, load_stance

BROADSIDE = load_stance(STANCE_DIR / "broadside.toml")

SECOND = "The second story"
FIRST = "A story"
DECK = "A deck of the first story."
BYLINE = "A."


def paragraph(text: str) -> dict[str, Any]:
    return {"kind": "paragraph", "text": text}


def heading(text: str) -> dict[str, Any]:
    return {"kind": "heading", "text": text}


def two_piece_edition() -> Any:
    """One item, two pieces: page 1 opens the first, pages 2 onward print the second.

    The heights are stated rather than measured so the page breaks are this test's decision: page 1
    holds the first story's rows and the section mark, page 2 begins the second story, and the rest
    continue it.
    """
    body = [
        paragraph("Paragraph 0 of the first story, long enough to be a sentence of it. " * 3),
        paragraph("Paragraph 1, the tail of the first story."),
        heading("Following"),
        heading(SECOND),
        *[
            paragraph(f"Paragraph {n} of the second story, long enough to be a sentence.")
            for n in range(10)
        ],
    ]
    heights = {0: A4.capacity(1) - 200.0, 1: 60.0, 2: 40.0, 3: 40.0}
    heights.update(dict.fromkeys(range(4, len(body)), 500.0))
    material = {
        "schema": 1,
        "name": "two pieces",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": FIRST,
                "source": "The Harbour Gazette",
                "byline": BYLINE,
                "deck": DECK,
                "kind": "article",
                "url": "https://example.invalid/story",
                "body": body,
                "image": None,
            }
        ],
    }
    return build_intent(material, heights=heights)


def stated(contract: Any, number: int) -> PageIdentity:
    """One finished page as the fold states it — the contract's own record, one call."""
    fit = PageFit(
        tuple(
            Fitted(
                page.number,
                page.blocks,
                page.used_px,
                page.overflow_px,
                page.reason,
                repeats=page.repeats,
            )
            for page in contract.pages
        ),
        contract.findings,
    )
    lead = next(row for row in contract.source["items"] if row["id"] == contract.lead.item)
    return stated_pages(
        fit,
        body=lead["body"],
        starts=frozenset(row.start for row in contract.segmentation.segments),
        box=A4,
        heads={page.number: (page.opens, page.head) for page in contract.pages},
    )[number]


def test_a_page_states_the_head_of_the_piece_it_opens() -> None:
    """The premise: page 2 opens the second story, page 3 continues it, and the plan agrees.

    If this half failed, the fold test below would prove nothing — it would be folding two pages
    that print the same piece.
    """
    contract = two_piece_edition()
    plan = surface_plan(contract, shape="a4")
    first, second = plan["pages"][0], plan["pages"][1]

    assert contract.pages[1].opens and not contract.pages[2].opens
    assert contract.pages[2].identity[0].start == contract.pages[1].identity[0].start, (
        "pages 2 and 3 both belong to the second story"
    )
    assert first["regions"][0]["blocks"]["title"] == FIRST
    assert first["regions"][0]["blocks"]["deck"] == DECK, "the lead page prints the deck"
    assert second["regions"][0]["blocks"]["title"] == SECOND
    assert second["regions"][0]["blocks"]["deck"] == "", "the introduction is the lead page's"


def test_a_folded_sheet_binds_the_head_of_the_piece_it_opens() -> None:
    """Q103 §2's falsifier: folding pages 2+3 binds **the second story's** head.

    The sheet begins where page 2 began, so the words it prints are page 2's — and page 2 opens the
    second piece. Under the old rule the sheet's head was the lead item's or empty, which is a key
    for a page nobody drew: the words above the body are the rows that decide the rendered height.
    """
    contract = two_piece_edition()
    second, third = stated(contract, 2), stated(contract, 3)
    folded = second.merged_with(third)

    assert second.head[0] == text_digest(SECOND), "the page that opens the piece prints its title"
    assert third.head == head_digests("", "", ""), "a continuation prints no head"
    assert folded.head == second.head, "the sheet begins where the previous page began"
    assert folded.head[0] == text_digest(SECOND)
    assert folded.head != head_digests(FIRST, DECK, BYLINE), (
        "the sheet does not print the first story's head over the second story's rows"
    )
    assert folded.head != head_digests("", "", ""), (
        "nor does it state no head at all, which is what the rule that suppressed every page's "
        "by role did"
    )


# --- Q108: the head belongs to the finished page, not to a number -------------------------------
def piece_edition(
    heights: dict[int, float], *, lead: int, second: int, mark: str = "Following"
) -> Any:
    """One item whose body holds two pieces, with the page breaks the test chose.

    `mark` is the section heading between them: the deck-matching reproduction puts the deck's own
    sentence there, so a fold can bring it onto the front page.
    """
    body = [
        *[
            paragraph(f"Paragraph {n} of the first story, long enough to be a sentence.")
            for n in range(lead)
        ],
        heading(mark),
        heading(SECOND),
        *[
            paragraph(f"P{n} of the second story, long enough to be a sentence.")
            for n in range(lead + 2, lead + 2 + second)
        ],
    ]
    material = {
        "schema": 1,
        "name": "mixed",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": FIRST,
                "source": "The Harbour Gazette",
                "byline": BYLINE,
                "deck": DECK,
                "kind": "article",
                "url": "https://example.invalid/story",
                "body": body,
                "image": None,
            }
        ],
    }
    return build_intent(material, heights=heights)


#: The reviewer's reproduction 1: the fold removes page 3, and the pages after it renumber.
#: Block 3 is 660, not the 700 the reproduction first stated: at 700 page 2 is charged 700 of its
#: 750.66 box, the merge is 770.0px, and `earn_pages` refuses it for **fit** —
#: `page.thin.accidental`, "it does not fit into the page before it" — so no page is removed and
#: the fixture never reaches the rule it is about (TASK-DK0337 measured it). At 660 the merge is
#: 730.0px, inside the box, and the fold fires.
RENUMBERING = {
    0: 120.0,
    1: 120.0,
    2: 70.0,
    3: 660.0,
    4: 70.0,
    5: 600.0,
    6: 700.0,
    7: 70.0,
    8: 40.0,
    9: 380.0,
    10: 120.0,
    11: 380.0,
    12: 200.0,
    13: 120.0,
    14: 600.0,
}
#: The reviewer's reproduction 2: a heading equal to the deck folds onto the front page.
DECK_FOLD = {
    0: 120.0,
    1: 70.0,
    2: 70.0,
    3: 120.0,
    4: 600.0,
    5: 600.0,
    6: 120.0,
    7: 120.0,
    8: 40.0,
    9: 120.0,
    10: 600.0,
    11: 200.0,
    12: 380.0,
}


def test_a_renumbered_page_does_not_inherit_the_head_of_the_page_the_fold_removed() -> None:
    """Q108 §1: the head is computed from the blocks the finished page holds, never by number.

    A fold removes a page and later pages renumber. Looked up by number, the page that opens the
    second story would print the removed page's title ("Following") — and the page after it would
    open the second story a second time. The **plan's** title is asserted, not only the contract's:
    a `PageIdentity` is not the artifact a reader meets.
    """
    contract = piece_edition(RENUMBERING, lead=4, second=9)
    folded = [row for row in contract.findings if row.code == "page.folded"]
    assert folded, "the fixture must fold a page, or nothing renumbers"
    # The fold that makes the renumbering: the page it removes, the page it folds into, and how
    # full that page was. A fold whose record cannot name its pages is not a fold a reader can
    # audit, and a share at or above the candidate floor is a page this rule never asked about.
    assert (folded[0].params["page"], folded[0].params["into"]) == (3, 2), folded[0].params
    assert folded[0].params["share"] < MIN_PAGE_SHARE, (
        f"the fold moves a thin page, not a full one: {folded[0].params['share']}"
    )
    # The guard is not what refuses this shape. Stated with the reproduction's own 700, the same
    # edition keeps the page and says the merge does not fit — the *fit* rule, not the fold's
    # honesty rule — so the fixture was one number away from its subject.
    over = piece_edition({**RENUMBERING, 3: 700.0}, lead=4, second=9)
    kept = [row for row in over.findings if row.code.startswith("page.thin")]
    assert [row.code for row in kept] == ["page.thin.accidental"], kept
    assert kept[0].params["why"] == "it does not fit into the page before it", kept[0].params
    assert not [row for row in over.findings if row.code == "page.folded"]

    plan = surface_plan(contract, shape="a4")
    for row, page in zip(plan["pages"], contract.pages, strict=True):
        if not row.get("regions"):
            continue
        title = row["regions"][0]["blocks"]["title"]
        assert title == page.head[0], f"page {page.number}: the plan and the contract disagree"
        # What the page's own blocks imply: the title of the piece it opens, and nothing else.
        assert title == (own_title(page.segment) if page.opens else ""), (
            f"page {page.number} holds {page.blocks} and prints {title!r} above its body"
        )
    opens = [row["regions"][0]["blocks"]["title"] for row in plan["pages"] if row.get("regions")]
    assert opens.count(SECOND) == 1, f"the second story opens once, not twice: {opens}"


def test_a_deck_the_fold_brings_onto_the_front_prints_once_and_the_key_says_so() -> None:
    """Q108 §2: the deck is suppressed on the **merged** material, so three statements agree.

    The finding says the deck gave way, the plan must print the sentence once (as the row that
    took its place), and the candidate the fold looked up must be the key of the page it prints —
    a retained head would name a page nobody drew.
    """
    contract = piece_edition(DECK_FOLD, lead=3, second=8, mark=DECK)
    folded = [row for row in contract.findings if row.code == "page.folded"]
    assert folded and folded[0].params["into"] == 1, "the fixture must fold onto the front page"

    plan = surface_plan(contract, shape="a4")
    blocks = plan["pages"][0]["regions"][0]["blocks"]
    printed = [blocks["title"], blocks["deck"], *[row.get("text") for row in blocks["body"]]]
    assert blocks["deck"] == "", "the page prints its deck once, and here the row already says it"
    assert sum(1 for text in printed if text and text.strip() == DECK) == 1, printed
    assert [row.code for row in contract.findings].count("deck.repeated-in-note") == 1

    assert folded[0].params["candidate"] == candidate_key(stated(contract, 1)), (
        "the fold looked up a candidate; it must be the page the fold prints"
    )


def test_a_page_of_a_second_item_states_that_items_head() -> None:
    """Q108 §3: two independently ingested items, not two pieces of one item.

    A contract composes one item and holds the others, so a fold across an item boundary cannot be
    expressed here yet (`_story_key` reads one body, and a foreign item is `held`). What a
    multi-item edition does depend on is asserted: when the sequence leads with the second item,
    the page that prints it states **that** item's head, in the contract and in the plan.
    """
    first, second = story_item("first", blocks=6), story_item("second", blocks=9)
    day = {"schema": 1, "name": "two items", "blurb": "", "sections": [], "items": [first, second]}
    sequence = replace(
        plan_sequence(profile_material(day), BROADSIDE, pages=2),
        pages=(opening("front", "second"),),
    )
    contract = build_intent(day, sequence=sequence)
    plan = surface_plan(contract, shape="a4")

    assert contract.lead.item == "second"
    assert contract.pages[0].head[0] == "Story second"
    assert plan["pages"][0]["regions"][0]["blocks"]["title"] == "Story second"
    # **The other item is held, not printed, and this assertion is where that promise moved**
    # (`4379aa65`). It read `"Story first" in {page.head[0] for page in contract.pages}` —
    # TASK-DK0291's claim that "nothing is dropped in silence". The sequence's placement is the
    # edition's contents now: a story the sequence placed on no page does not print, and the
    # edition records it as held with a product code and the sheets it was measured against. The
    # promise is kept by the record instead of by a page, and both halves are asserted here so an
    # item may not vanish between them.
    assert "Story first" not in {page.head[0] for page in contract.pages}, (
        "a story the sequence placed on no page prints no head"
    )
    (held,) = [row for row in plan["held"] if row["title"] == "Story first"]
    assert held["reason"]["code"] == "held.not-in-this-edition", held
    assert held["reason"]["params"]["why"] == "placed on no page", held


def story_item(ident: str, *, blocks: int) -> dict[str, Any]:
    """A frozen item, ingested on its own: two of these are two items, not two pieces."""
    return {
        "id": ident,
        "title": f"Story {ident}",
        "source": "A Source",
        "byline": "A Source",
        "deck": "",
        "kind": "article",
        "url": f"https://example.invalid/{ident}",
        "body": [
            paragraph(f"Block {n} of {ident}, long enough to be a paragraph of prose.")
            for n in range(blocks)
        ],
    }


def opening(role: str, item: str) -> PlannedPage:
    """A planned page that opens `item`, so the test states the sequence instead of guessing it."""
    return PlannedPage(
        number=1,
        role=role,
        items=(item,),
        gesture=False,
        score=0,
        reason=Reason("page", "page.close", {"why": "stated by the test"}),
    )
