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

from typing import Any

from app.composition.intent import build_intent, surface_plan
from app.composition.intent.folding import PageIdentity, head_digests, stated_pages, text_digest
from app.composition.intent.geometry import A4
from app.composition.intent.pagination import Fitted, PageFit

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
        heads={page.number: page.head for page in contract.pages},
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
