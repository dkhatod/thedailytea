"""The front page must fill: a paginator bug, not a budget problem.

The repro was a front page with 388px used of an 885px box holding only the plate and two notes,
while the story's first paragraph started on page 2. Nothing was over budget; the page stopped.
A front page keeps filling after its furniture, and the plate yields before the text does.
"""

from __future__ import annotations

from app.composition.intent import build_intent, emission_ledger, reconcile, surface_plan
from app.composition.intent.geometry import A4, PHONE
from app.composition.intent.pagination import Item, paginate

OPENING = (
    "A year ago, when the first controls arrived following months of controversy, the pattern "
    "was already visible to everyone who had watched the same argument in another industry."
)
DISCLOSURE = (
    "This is a column about AI. My fiancé works at Anthropic. See my full ethics disclosure here."
)


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def picture(url: str = "https://cdn.example/images/hero.jpg") -> dict:
    return {"kind": "image", "url": url}


def material(body: list[dict]) -> dict:
    return {
        "schema": 1,
        "name": "front-fill",
        "blurb": "",
        "sections": [],
        "items": [
            {
                "id": "item-00",
                "title": "A story",
                "source": "The Harbour Gazette",
                "byline": "A.",
                "deck": "A deck that says what the piece is about, in one line.",
                "kind": "article",
                "url": "https://example.invalid/story",
                "body": body,
                "image": None,
            }
        ],
    }


def story_body() -> list[dict]:
    return [
        picture(),
        paragraph(DISCLOSURE),
        paragraph("I."),
        paragraph(OPENING),
        *[
            paragraph(f"Paragraph {n} of the story, long enough to be a sentence of the piece.")
            for n in range(14)
        ],
    ]


def front(contract):
    return next(page for page in contract.pages if page.number == 1)


def decked(body: list[dict], deck: str) -> dict:
    payload = material(body)
    payload["items"][0]["deck"] = deck
    return payload


def test_a_deck_the_front_already_prints_as_a_note_prints_once():
    """`image-heavy` printed one sentence twice on its front: as the deck and as note[0].

    The sentence is a disclosure, so it is a credit line, not a subtitle. The note keeps its
    place in the reading flow and the deck gives way, once, with the collapse recorded.
    """
    from app.composition.intent import surface_plan

    payload = decked(story_body(), DISCLOSURE)
    contract = build_intent(payload)
    finding = next(f for f in contract.findings if f.code == "deck.repeated-in-note")
    assert finding.params["page"] == 1
    assert finding.params["block"] == 1, "the row that already prints it"
    region = surface_plan(contract)["pages"][0]["regions"][0]
    printed = [region["blocks"]["deck"]] + [
        row.get("text") or "" for row in region["blocks"]["body"]
    ]
    assert sum(1 for text in printed if text.strip() == DISCLOSURE) == 1, (
        "the sentence appears once in the front page's printed material"
    )
    assert region["blocks"]["deck"] == "", "the credit line prints as a note, not as a subtitle"
    assert any(row.get("note") for row in region["blocks"]["body"] if row["block"] == 1)


def test_a_deck_the_body_does_not_print_still_prints():
    from app.composition.intent import surface_plan

    payload = decked(story_body(), "A deck that says what the piece is about, in one line.")
    contract = build_intent(payload)
    assert not [f for f in contract.findings if f.code == "deck.repeated-in-note"]
    region = surface_plan(contract)["pages"][0]["regions"][0]
    assert region["blocks"]["deck"].startswith("A deck that says")


def test_a_front_picture_that_would_leave_no_paragraph_defers_to_the_next_page():
    """The plate follows the picture rule: it defers rather than take the reader's start.

    A sentence the front cannot hold becomes a finding (`pagination.front-short`) — but only
    when deferring the picture would not help. Here the text alone fits the front, so the
    picture gives up the page and says which page took it.
    """
    capacity = PHONE.capacity(1)
    fit = paginate(
        [
            Item(0, "image", 300.0, picture_px=300.0),
            # The start alone needs 400 of the 462px front: the plate's floor cannot join it.
            Item(1, "paragraph", 400.0, lines=16, text=OPENING),
            # Eight lines (191.7px) so the paragraph behind the start can be cut at all: the Q10
            # floor refuses to split one a reader reads as short, and five lines is short.
            Item(2, "paragraph", 191.7, lines=8, text=OPENING),
        ],
        PHONE,
    )
    # Both fit separately on this front, and not together: that is the deferral's condition.
    assert capacity > 400
    assert capacity < 400 + PHONE.picture_floor_px
    deferred = [f for f in fit.findings if f.code == "pagination.picture-deferred"]
    assert deferred, "the picture cannot print at its floor beside the start, so it moves"
    assert deferred[0].params["block"] == 0
    assert (deferred[0].params["from_page"], deferred[0].params["to_page"]) == (1, 2)
    assert deferred[0].params["reserved_px"] > 0
    # The start takes the front. The paragraph behind it does not fit beside the start, so it
    # *continues* onto the next page under the owner's item-4 rule instead of moving whole as it
    # did before that rule existed: two lines here and six there, because the fixture's paragraph
    # is eight lines — the shortest it may be and still be cut at all (TASK-DK0326).
    assert fit.pages[0].blocks == (1, 2), "the start takes the front, and the next paragraph starts"
    continued = [f for f in fit.findings if f.code == "paragraph.continued"]
    assert [f.params["block"] for f in continued] == [2]
    before, after = continued[0].params["lines_before"], continued[0].params["lines_after"]
    assert before + after == 8, "the whole paragraph prints, in two pieces"
    assert min(before, after) >= 2, "a split never strands one line on either side"
    # The picture pays, not the sentence (Q20): the tail of block 2 prints first on the page it
    # continues on, and the plate follows it. Printed above the tail it would sit *inside* the
    # paragraph — `long-read`'s phone front did exactly that, and no check refused it.
    assert fit.pages[1].blocks == (2, 0), "the tail, then the picture that waited for it"


def test_a_phone_front_whose_plate_takes_every_line_records_the_numbers():
    """The cheapest fix first: the plate shrinks to leave the reader a paragraph.

    Measured on `long-read`'s phone front before the fix: 311 of 493.3px used, body =
    [image 237.3, note 45.9, note 27.8], and the story's first paragraph (242.8px) began on
    page 2 — 0 readable lines. The plate's reserve was eight lines, and the notes spent it.
    """
    fit = paginate(
        [
            Item(0, "image", 237.3, picture_px=238.6),
            Item(1, "paragraph", 45.9, lines=2, text=DISCLOSURE),
            Item(2, "paragraph", 27.8, lines=1, text="I."),
            Item(3, "paragraph", 235.0, lines=9, text=OPENING),
            Item(4, "paragraph", 120.0, lines=5, text=OPENING),
        ],
        PHONE,
    )
    front = fit.pages[0]
    assert front.blocks == (0, 1, 2, 3), "the front holds the plate, its notes and the start"
    assert front.used_px <= PHONE.capacity(1) + 0.5
    assert front.pictures and front.pictures[0][1] >= PHONE.picture_floor_px - 0.5
    assert 3 in [block for block in front.blocks if block > 2], (
        "the reader gets a paragraph, not only a credit line"
    )
    assert not [f for f in fit.findings if f.code == "pagination.picture-deferred"], (
        "nothing had to move: the plate yields instead"
    )


def test_the_front_page_fills_its_content_box_when_material_remains():
    contract = build_intent(material(story_body()))
    page = front(contract)

    # The page is full to within one block, and that is ≥ 70% of the content box in practice.
    # Both numbers are asserted so a regression to "stops at 44%" cannot pass either way.
    # A front page is full when no further block fits, or when it reaches 70% of the content
    # box. Both are asserted: the first catches "stopped with room", the second catches a page
    # that is technically full but so short of its box that the reader gets a stub.
    capacity = A4.capacity(1)
    assert page.used_px >= capacity * 0.92 or page.used_px >= A4.content_h * 0.7, (
        f"front page used {page.used_px:.0f}px of {capacity:.0f}px capacity "
        f"({page.used_px / A4.content_h:.0%} of the content box)"
    )
    assert page.used_px >= A4.content_h * 0.6, (
        f"front page used only {page.used_px:.0f}px of {A4.content_h:.0f}px"
    )
    paragraphs = [
        block for span in page.ranges for block in range(span.start, span.end) if block >= 3
    ]
    assert paragraphs, "the front page carries the story's first substantive paragraph"
    assert page.overflow_px == 0


def test_the_front_page_stops_only_when_the_next_paragraph_does_not_fit():
    contract = build_intent(material(story_body()))
    front_page = contract.pages[0]
    span = front_page.ranges[0]
    next_block = span.end
    block = material(story_body())["items"][0]["body"]
    if next_block < len(block):
        from app.composition.intent.pagination import estimate_height

        needed = estimate_height("paragraph", block[next_block].get("text"), contract.box)
        assert front_page.used_px + needed > contract.box.capacity(1), (
            "the front page left room it could have filled"
        )


def test_the_picture_yields_before_the_text_does():
    """The picture gives way; the text never does — and it gives way *once*, at placement.

    The previous rule shrank a picture already placed on the page, after the fact. That let the
    drawn height disagree with the planned one, which is how the plate came to be planned at
    90px and drawn at 416px. Now the front page reserves the reader's start before the picture
    takes any room, so the box the plan declares is the box the page gets.
    """
    from app.composition.intent.geometry import A4 as box
    from app.composition.intent.pagination import Item, paginate

    capacity = box.capacity(1)
    fit = paginate(
        [
            Item(0, "image", 600.0, picture_px=600.0),
            Item(1, "paragraph", 250.0, lines=9),
            Item(2, "paragraph", 40.0, lines=3),
        ],
        box,
    )

    assert fit.pages[0].blocks == (0, 1), "the text is placed, not pushed to page 2"
    assert fit.pages[1].blocks == (2,)
    shrinks = [f for f in fit.findings if f.code == "pagination.picture-shrunk"]
    assert shrinks and shrinks[0].params["block"] == 0
    assert fit.pages[0].pictures[0][1] >= box.picture_floor_px
    assert fit.pages[0].used_px <= capacity + 0.5


def test_the_phone_front_records_the_numbers_when_it_cannot_take_a_paragraph():
    body = [picture(), paragraph(DISCLOSURE), paragraph("I."), paragraph(OPENING)]
    contract = build_intent(material(body), shape="phone")
    page = front(contract)
    carries_paragraph = any(
        block >= 3 for span in page.ranges for block in range(span.start, span.end)
    )
    finding = next((f for f in contract.findings if f.code == "pagination.front-short"), None)
    assert carries_paragraph or finding is not None, (
        "the phone either takes the paragraph or says why it cannot"
    )
    if finding is not None:
        assert (
            finding.params["readable_lines"] < PHONE.line_px
            or finding.params.get("stub") is not None
        )
        assert finding.params["target"] >= 8


# 3b. The phone front's photograph/lead trade (Q20, item 2) -------------------------
#
# The owner's decision: text first, picture after the paragraph. The front prints the
# disclosure, the marker and the whole lead paragraph; the photograph follows the completed
# paragraph, and where a paragraph behind it is cut legally the plate follows *its tail* —
# nothing prints between two halves of one sentence. Measured on the frozen snapshots: on the
# phone the plate never fits beside the reader's start (`long-read` needs 348.0 + 140.0 = 488.0
# in a 461.7px front, short by 26.3 — one line of type), so it always travels.


def photographic_front(heights: dict[int, float], *, long_tail: bool = False):
    """The phone front as the browser measured it. `long_tail` makes block 4 a full paragraph.

    Block 4's measured height is 344.8px, which is fifteen lines of the drawn 15px body; the
    fixture's `OPENING` is four, so a plan over it could never continue the paragraph the test
    is about (TASK-DK0326).
    """
    body = [
        picture(),
        paragraph(DISCLOSURE),
        paragraph("I."),
        paragraph(OPENING),
        paragraph(OPENING * 5 if long_tail else OPENING),
        paragraph(OPENING),
    ]
    return build_intent(
        material(body), shape="phone", heights=heights, image_shapes={0: (2000, 1333)}
    )


def front_rows(plan, number: int) -> list[dict]:
    page = plan["pages"][number - 1]
    return [row for region in page.get("regions") or () for row in region["blocks"]["body"]]


def test_the_phone_front_prints_the_lead_paragraph_and_the_plate_follows_the_tail():
    contract = photographic_front(
        {0: 238.6, 1: 45.9, 2: 27.8, 3: 255.0, 4: 344.8, 5: 120.0}, long_tail=True
    )
    plan = surface_plan(contract, shape="phone")
    front = front_rows(plan, 1)
    assert [row["block"] for row in front] == [1, 2, 3, 4], (
        "disclosure, marker, the whole lead paragraph, then the paragraph behind it"
    )
    assert front[2]["block"] == 3 and front[2].get("part") is None, (
        "the lead paragraph prints whole — the photograph never takes its lines"
    )
    assert front[3]["part"] == {"index": 1, "of": 2, "split_after_lines": 5, "lines": 5}

    second = front_rows(plan, 2)
    assert [row["block"] for row in second][:2] == [4, 0], (
        "the tail opens the page it continues on, and the plate follows it"
    )
    codes = [f.code for f in reconcile(emission_ledger(contract), plan=plan)]
    assert "continued-interrupted" not in codes


def test_a_phone_front_paragraph_that_cannot_continue_leaves_the_plate_the_break():
    """The other branch of Q20: nothing is interrupted, so the plate takes the break."""
    contract = photographic_front({0: 238.6, 1: 45.9, 2: 27.8, 3: 336.0, 4: 102.0})
    plan = surface_plan(contract, shape="phone")
    assert not [f for f in contract.findings if f.code == "paragraph.continued"], (
        "a four-line paragraph is never split (owner's Q10)"
    )
    assert [row["block"] for row in front_rows(plan, 1)] == [1, 2, 3]
    second = front_rows(plan, 2)
    assert [row["block"] for row in second][:2] == [0, 4], (
        "the plate leads the page, and the paragraph prints whole behind it"
    )
