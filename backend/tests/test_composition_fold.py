"""The fold pass: fit is measured, an empty sheet is not a page, and a boundary is not a fold.

Classes at risk, named before the tests were written (`evidence-discipline`):

* **2, unbound claim** — a fold decided by adding two planned page heights can disagree with the
  page the browser drew, and nothing compared them. The falsifier is a measurement that says the
  merge is taller than its box while the plan says it fits.
* **3, plan not output** — a page was judged by its block list rather than by what it prints, so a
  close page holding a held list read as "no rows". The falsifier is a page with no body row that
  still prints entries.
* **9, silent omission** — a sheet removed without a record. The falsifier is a page that prints
  nothing and does not appear in the findings.
* **6, boundary off-by-one** — the fold's record names the page the reader will find the material
  on, before and after a renumbering.

* **8, stale record** — section 1. A measured height was filed under the blocks a page held, so a
  paragraph edited in place, a paragraph continued at another line, or a page that prints an
  opener instead of a cue kept the key and inherited the number. The falsifier is a measurement of
  one page that must not apply to another page with the same indices and box: it may neither veto
  nor permit. The page's **head** is the same class one field further (Q61 #3): the words above the
  body cost lines, so a key that omits them can vouch for a page it never measured — and a fold
  whose previous page puts no body row on the sheet cannot say whose head prints, so it names the
  field instead of guessing it.
"""

from __future__ import annotations

from typing import Any

from app.composition.intent import build_intent, surface_plan
from app.composition.intent.folding import (
    PageIdentity,
    candidate_key,
    earn_pages,
    head_digests,
    stated_pages,
    text_digest,
)
from app.composition.intent.geometry import A4, PHONE
from app.composition.intent.pagination import Fitted, PageFit
from app.composition.intent.terms import Finding, Reason


def paragraph(text: str) -> dict[str, Any]:
    return {"kind": "paragraph", "text": text}


def item(index: int, body: list[dict[str, Any]], title: str) -> dict[str, Any]:
    return {
        "id": f"item-{index:02d}",
        "title": title,
        "source": "The Harbour Gazette",
        "byline": "A. Correspondent",
        "deck": "",
        "kind": "article",
        "url": f"https://example.invalid/fold-{index}",
        "body": body,
        "image": None,
    }


def material(items: list[dict[str, Any]]) -> dict[str, Any]:
    return {"schema": 1, "name": "fold", "blurb": "", "sections": [], "items": items}


def closing_edition(paragraphs: int = 12) -> dict[str, Any]:
    """A story whose closing matter the paginator cuts onto a page of its own, plus one held story.

    The shape `long-read` A4 has: the last content page is a `break.segment-start` cut holding the
    closing matter, it is well under `MIN_PAGE_SHARE`, and it fits on the page before it.

    The run carries three blocks because of TASK-DK0270: the two prompts leave the paper and the
    third prints as `exclusion.unresolved`, so the thin page that folds here still prints.
    """
    body = [
        paragraph(
            f"Paragraph {n} of the piece, long enough to need a second line here, and it says "
            "one thing at a time."
        )
        for n in range(paragraphs)
    ]
    body += [
        paragraph("Subscribe to the newsletter"),
        paragraph("Read more from the archive"),
        paragraph("The tail the platform carried, which is no prompt of its own and still prints."),
    ]
    held = [paragraph(f"Held story paragraph {n}, a sentence of its own piece.") for n in range(3)]
    return material([item(0, body, "Lead story"), item(1, held, "The held story")])


def owners(*kinds: str, story: str = "lead") -> dict[int, tuple[str, str, str | None]]:
    """The owner map `contract._story_key` builds: one story, one kind per block."""
    return {block: (story, kind, None) for block, kind in enumerate(kinds)}


def stated(
    blocks: tuple[int, ...],
    *,
    box: Any = A4,
    words: str = "the printed words",
    fragments: tuple[tuple[int, int, int], ...] = (),
    devices: tuple[str, ...] = (),
    role: str = "reading",
    furniture: tuple[str, ...] = (),
    head: tuple[str, ...] = (),
    stubs: tuple[int, ...] = (),
) -> PageIdentity:
    """One page stated as it prints: a digest per block, and what the page adds around them.

    Every field is a keyword so a test can change one input and keep the rest — that is the shape
    of this section: same indices, same box, one different fact. `stubs` is the blocks a front
    page prints as note rows; a reading page prints the same rows as body. `head` is the three text
    digests the page prints above its body, taken from `head_digests` so a test states the head the
    way the pass does.
    """
    printed = tuple((block, text_digest(words)) for block in blocks)
    return PageIdentity(
        blocks=printed,
        fragments=fragments,
        devices=devices,
        role=role,
        furniture=furniture,
        head=head,
        stubs=stubs,
        box=box.as_dict(),
    )


def fold_key(*pages: PageIdentity) -> str:
    """The key a fold of these pages is filed under, built the way `earn_pages` builds it."""
    merged = pages[0]
    for page in pages[1:]:
        merged = merged.merged_with(page)
    return candidate_key(merged)


def stated_fold(**overrides: Any) -> dict[int, PageIdentity]:
    """The two pages `fit_with` describes, stated: page 1 holds blocks 0 and 1, page 2 holds 2."""
    return {1: stated((0, 1), **overrides), 2: stated((2,), **overrides)}


def fit_with(pages: tuple[float, ...], *, reason: str = "break.capacity") -> PageFit:
    """A full first page, then one thin page per number: the shape the fold pass is given."""
    rows = [Fitted(1, (0, 1), A4.capacity(1) - 40.0, 0.0, Reason("break", reason, {}))]
    for number, used in enumerate(pages, start=2):
        rows.append(Fitted(number, (number,), used, 0.0, Reason("break", reason, {})))
    return PageFit(tuple(rows), ())


def folded(earned: PageFit) -> list[Any]:
    return [finding for finding in earned.findings if finding.code == "page.folded"]


def thin(earned: PageFit) -> list[Any]:
    return [finding for finding in earned.findings if finding.code.startswith("page.thin")]


# 1. Fit is measured, not added -------------------------------------------------


def test_a_page_the_browser_drew_over_its_box_refuses_a_fold_the_plan_allows():
    """Class 2: `planned_px` is a sum of two pages, and a sum is not a page.

    The plan fits: 517.6 on page 1 plus 30.0 on page 2 against a 577.6 box. The browser drew the
    merged page 9px taller than its paper, and that number decides, so no fold happens and the thin
    page keeps its sheet with both numbers in the record.
    """
    candidate = fold_key(stated((0, 1)), stated((2,)))
    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        rendered_pages={candidate: A4.page_h + 9.0},
        page_identities=stated_fold(),
    )

    assert [page.blocks for page in earned.pages] == [(0, 1), (2,)], "the sheet stays"
    assert folded(earned) == [], "a page that does not fit its paper may not be created"
    record = thin(earned)[0]
    assert record.code == "page.thin.accidental"
    assert record.params["page"] == 2 and record.params["blocks"] == [2]
    assert record.params["candidate"] == candidate, "the refusal names the candidate it measured"
    assert record.params["verified"] is True
    assert record.params["measured_px"] == round(A4.page_h + 9.0, 1)
    assert record.params["box_px"] == round(A4.page_h, 1)
    assert record.params["planned_px"] == round(A4.capacity(1) - 40.0 + 30.0, 1)


def test_a_fold_the_paper_was_consulted_for_records_both_heights():
    """The record carries what the plan added and what the paper drew, and says which decided.

    This is also the over-correction guard: the joined page has no opener and no cue-in, it is
    the tail of the piece the previous page opened, so the two pages' furniture *is* the sheet's
    and the fix may not turn a match into an unverified fold.
    """
    merged = stated_fold()[1].merged_with(stated_fold()[2])
    assert merged.furniture == (), "nothing was added, so nothing may be dropped"
    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        rendered_pages={fold_key(stated((0, 1)), stated((2,))): A4.page_h},
        page_identities=stated_fold(),
    )

    record = folded(earned)[0]
    assert record.params["candidate"] == fold_key(stated((0, 1)), stated((2,)))
    assert record.params["verified"] is True
    assert record.params["measured_px"] == round(A4.page_h, 1)
    assert record.params["box_px"] == round(A4.page_h, 1)
    assert record.params["planned_px"] == round(A4.capacity(1) - 40.0 + 30.0, 1)
    assert record.params["page"] == 2 and record.params["into"] == 1


def test_a_fold_nothing_measured_says_it_was_not_verified():
    """Class 2 from the other side: an estimate may fold, but it may not claim a fit nobody saw."""
    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        page_identities=stated_fold(),
    )

    record = folded(earned)[0]
    assert record.params["verified"] is False, "no measurement of this candidate exists"
    assert record.params["measured_px"] is None
    assert record.params["planned_px"] is not None
    assert record.params["unverified"] == "no-measurement"
    assert record.params["candidate"] == fold_key(stated((0, 1)), stated((2,))), (
        "the record says what it looked for"
    )


def test_a_measurement_of_other_blocks_in_the_same_box_neither_vetoes_nor_permits():
    """Q44 #4: a folio is not the candidate. This page held different blocks.

    The record below would have vetoed the merge if it were attributed by page number, because a
    number-keyed channel cannot tell the page at that number from any other. It must be ignored:
    the fold stands, and it says it was not verified.
    """
    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        rendered_pages={fold_key(stated((0, 97)), stated((98,))): A4.page_h + 50.0},
        page_identities=stated_fold(),
    )

    assert [page.blocks for page in earned.pages] == [(0, 1, 2)], "another page's height is no veto"
    assert folded(earned)[0].params["verified"] is False


def test_a_measurement_of_the_same_blocks_in_another_box_is_no_evidence():
    """The box is half the key: a height drawn in the phone's box says nothing about A4."""
    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        rendered_pages={fold_key(stated((0, 1), box=PHONE), stated((2,), box=PHONE)): 900.0},
        page_identities=stated_fold(),
    )

    assert [page.blocks for page in earned.pages] == [(0, 1, 2)]
    assert folded(earned)[0].params["verified"] is False, "a different geometry is no evidence"


def test_a_measurement_of_the_same_blocks_after_a_paragraph_was_edited_is_no_evidence():
    """Class 8, Q47 #1: a paragraph edited in place keeps its index, its kind and its box.

    The number below was drawn for the *old* words. The candidate holds new words at block 2, so
    the number is a fact about another page: it may not veto this merge and it may not vouch for
    it. The record names the key it looked up and the key of the page it would have folded.
    """
    before = stated_fold()
    after = {1: stated((0, 1)), 2: stated((2,), words="a longer paragraph, edited in place")}
    measured = fold_key(before[1], before[2])
    assert measured != fold_key(after[1], after[2]), "the edit must be visible in the key"

    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        rendered_pages={measured: A4.page_h + 50.0},
        page_identities=after,
    )

    assert [page.blocks for page in earned.pages] == [(0, 1, 2)], "another page's height is no veto"
    record = folded(earned)[0]
    assert record.params["candidate"] == fold_key(after[1], after[2])
    assert record.params["candidate"] != measured
    assert record.params["verified"] is False, "an edited paragraph is a different page"
    assert record.params["measured_px"] is None


def test_the_page_role_and_the_furniture_around_the_body_are_part_of_the_key():
    """Class 3, Q47 #1: the same six blocks do not print at one height on every sheet.

    A front page carries the opener, the note rows and a 300px furniture reserve; a reading page
    carries 96px and an incoming cue. Indices and box say nothing about any of that, so each one
    of these must move the key. The furniture stated here is the **surviving** page's: the folded
    page's own rows join underneath it, so its opener and its cue-in print nowhere.
    """
    reading = fold_key(stated((0, 1)), stated((2,)))
    front = fold_key(stated((0, 1), role="front"), stated((2,)))
    opened = fold_key(stated((0, 1), furniture=("opener",)), stated((2,)))
    cued = fold_key(stated((0, 1), furniture=("cue-in",)), stated((2,)))
    noted = fold_key(stated((0, 1), role="front", furniture=("notes:1",), stubs=(0,)), stated((2,)))
    joined_flags = fold_key(stated((0, 1)), stated((2,), furniture=("opener", "cue-in")))

    assert len({reading, front, opened, cued, noted}) == 5, (
        "role and furniture decide height; a key that ignores them is an indices key"
    )
    assert joined_flags == reading, (
        "the folded page's rows print nowhere: they may not move the key"
    )


def test_the_device_printed_on_the_page_is_part_of_the_key():
    """Class 3: a pull quote prints *in place of* nothing — it adds its own height to the page."""
    plain = fold_key(stated((0, 1)), stated((2,)))
    quoted = fold_key(stated((0, 1)), stated((2,), devices=("pull_quote",)))

    assert plain != quoted


def test_the_head_above_the_body_is_the_previous_pages():
    """Class 1 and 3, Q61 #3: the merged sheet keeps the words that open it, not the joined page's.

    A fold puts the joined page's rows *under* the previous page's, so the previous page's content
    still opens the sheet and the head it printed is the head the sheet prints. Taking the incoming
    piece's title would state a page nobody drew, and this fold is a real one: a closing page
    joining the front, which is how `long-read` A4 folds its last sheet.
    """
    head = head_digests("Lead story", "A deck", "A. Correspondent")
    incoming = head_digests("Subscribe", "", "")
    front = stated((0, 1), role="front", head=head)
    joined = stated((2,), head=incoming)
    printed = stated((0, 1, 2), role="front", head=head)

    assert fold_key(front, joined) == candidate_key(printed), (
        "the sheet begins at the previous page: its head, not the incoming piece's"
    )
    assert fold_key(front, joined) != fold_key(stated((0, 1), role="front"), joined), (
        "a page with a head is not the same page without one"
    )


def test_a_fold_into_a_sheet_with_no_body_row_cannot_state_the_head():
    """Q68: the one case that cannot be bound, named instead of guessed.

    A page that prints only repeats puts no row on the merged sheet, so the joined page's first row
    opens it — and if that row begins a piece the head could be the incoming piece's. Nothing says
    which, so the candidate has no identity and the record names `head`. `verified` stays false:
    a named field is not a verification (Q48 addendum).
    """
    previous = stated((), devices=("pull_quote",))
    joined = stated((1,), furniture=("opener",))
    fit = PageFit(
        (
            Fitted(
                1,
                (),
                A4.capacity(1) - 40.0,
                0.0,
                Reason("break", "break.capacity", {}),
                # A sheet of repeats and no body row: it prints, so it stays a page.
                repeats=(("pull_quote", 0.0),),
            ),
            Fitted(2, (1,), 20.0, 0.0, Reason("break", "segment-start", {})),
        ),
        (),
    )
    every_key = candidate_key(joined.merged_with(joined))
    earned = earn_pages(
        fit,
        owner=owners("closing", "closing"),
        box=A4,
        rendered_pages={every_key: A4.page_h - 20.0},
        page_identities={1: previous, 2: joined},
    )

    record = folded(earned)[0]
    assert record.params["verified"] is False
    assert record.params["unverified"] == "head", "the field that could not be bound is named"
    assert record.params["candidate"] is None


def test_a_continued_paragraph_split_at_another_line_is_another_page():
    """Class 8: the fragment shape decides how much text the page prints.

    `paragraph.continued` records `split_after_lines`: the renderer cuts there, so a page holding
    the second half from line 7 and one holding it from line 9 print different amounts of text in
    the same box. The half matters too, not only the split point.
    """
    from_line_seven = fold_key(stated((0, 1)), stated((2,), fragments=((2, 1, 7),)))
    from_line_nine = fold_key(stated((0, 1)), stated((2,), fragments=((2, 1, 9),)))
    first_half = fold_key(stated((0, 1), fragments=((2, 0, 7),)), stated((2,)))

    assert len({from_line_seven, from_line_nine, first_half}) == 3


# 1b. The merged sheet is the page that prints, not the union of two pages ----------


def test_a_continuation_record_whose_pages_lag_the_split_states_the_cue_where_the_block_prints():
    """Class 8: the record can name the wrong pages, and a cue stated by number lands on neither.

    `split_at_boundaries` moves one half of a continued paragraph without moving the record with
    it: `image-heavy`'s phone record for block 38 still said 16 -> 17 after the half moved to 18,
    so page 16 (block 30) was stated with a cue-out. A cue belongs to the page that holds the block,
    so the pair is read from the pages, not from the record.
    """
    fit = PageFit(
        (
            Fitted(1, (0, 1), 400.0, 0.0, Reason("break", "break.capacity", {})),
            Fitted(2, (2,), 400.0, 0.0, Reason("break", "break.capacity", {})),
            Fitted(3, (2, 3), 400.0, 0.0, Reason("break", "break.capacity", {})),
        ),
        (
            Finding(
                "paragraph.continued",
                {
                    "block": 2,
                    "from_page": 1,
                    "to_page": 2,
                    "split_after_lines": 4,
                    "height_px": 100.0,
                },
            ),
        ),
    )
    stated = stated_pages(
        fit,
        body=[paragraph("a paragraph of several words") for _ in range(4)],
        starts=frozenset(),
        box=A4,
    )

    assert stated[1].furniture == (), "page 1 holds neither half of block 2"
    assert stated[2].furniture == ("cue-out",), "block 2 begins here and continues on page 3"
    assert stated[2].fragments == ((2, 0, 4),)
    assert stated[3].furniture == ("cue-in",)
    assert stated[3].fragments == ((2, 1, 4),)


def plan_page_identity(contract: Any, number: int) -> PageIdentity:
    """One finished plan page stated as `build.py` states it, so a measurement can be filed there.

    The producer keys a drawn height by the plan page's own identity. This derivation is built
    from the contract, not by `earn_pages`, so finding it is evidence and not a mirror.
    """
    envelope = next(row for row in contract.source["items"] if row["id"] == contract.lead.item)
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
    return stated_pages(
        fit,
        body=envelope["body"],
        starts=frozenset(segment.start for segment in contract.segmentation.segments),
        box=A4,
        # The page's own head, as the contract states it (Q103 §2): not the lead item's words for
        # every page.
        heads={page.number: (page.opens, page.head) for page in contract.pages},
    )[number]


def test_a_fold_whose_joined_page_opens_a_piece_is_verified_by_the_page_the_plan_prints():
    """The measured defect end to end: `closing_edition(12)` A4 folds the closing page into p2.

    The joined page opens a piece, so the union key named a page nobody drew (`f8aa485b74c7da1e`
    against the plan page's `7f8da0976b2002f7`) and every such fold stayed `no-measurement`. The
    height is filed under the plan page's own identity and the fold must find it.
    """
    contract = build_intent(closing_edition())
    fold = next(row for row in contract.findings if row.code == "page.folded")
    printed = candidate_key(plan_page_identity(contract, int(fold.params["into"])))

    assert fold.params["candidate"] == printed, "the candidate names the page the plan prints"

    measured = build_intent(closing_edition(), rendered_pages={printed: A4.page_h - 30.0})
    record = next(row for row in measured.findings if row.code == "page.folded")
    assert record.params["candidate"] == printed
    assert record.params["verified"] is True, "the page the browser drew is this candidate"
    assert record.params["measured_px"] == round(A4.page_h - 30.0, 1)


def test_a_fold_whose_joined_page_continues_a_paragraph_is_keyed_on_the_page_that_prints():
    """A paragraph cut by a page break prints as one piece once both halves share a sheet.

    The joined page carries the second half, so it prints a cue-in and a fragment; the previous
    page carries the first half and a cue-out. Neither prints on the merged sheet: the cue-in lost
    its page, the cue-out lost its break, and the fragment is not a fragment. Only the surviving
    content decides, so the key must drop all three.
    """
    previous = stated((0, 1), fragments=((1, 0, 6),), furniture=("cue-out",))
    joined = stated((1, 2), fragments=((1, 1, 6),), furniture=("cue-in",))
    printed = stated((0, 1, 2))

    assert candidate_key(previous.merged_with(joined)) == candidate_key(printed), (
        "both halves print on one sheet: no cue, no fragment, and the key says so"
    )

    fit = PageFit(
        (
            Fitted(1, (0, 1), A4.capacity(1) - 40.0, 0.0, Reason("break", "break.capacity", {})),
            Fitted(2, (1, 2), 30.0, 0.0, Reason("break", "break.capacity", {})),
        ),
        (),
    )
    measured = candidate_key(printed)
    earned = earn_pages(
        fit,
        owner=owners("section", "section", "section"),
        box=A4,
        rendered_pages={measured: A4.page_h - 20.0},
        page_identities={1: previous, 2: joined},
    )

    record = folded(earned)[0]
    assert record.params["candidate"] == measured
    assert record.params["verified"] is True, (
        "the fused paragraph prints on the merged sheet, so its height is evidence"
    )


def test_a_fold_into_the_front_page_states_the_note_rows_the_merged_sheet_prints():
    """A short row is body on a reading page and a note on the front page.

    The joined page is a reading page, so it states no notes; once its stub prints on the merged
    front page the renderer marks it a note (`plan._flag_notes`). The count comes from the rows
    that print, so a union of the two pages' `notes:N` strings would miss the arriving row.
    """
    previous = stated((0, 1), role="front", furniture=("notes:1",), stubs=(1,))
    joined = stated((2,), stubs=(2,))
    printed = stated((0, 1, 2), role="front", furniture=("notes:2",), stubs=(1, 2))

    assert candidate_key(previous.merged_with(joined)) == candidate_key(printed), (
        "two note rows print on the merged front page, and the front's reserve pays for both"
    )


def test_a_fold_of_an_opening_page_nothing_measured_stays_unverified():
    """Q48 addendum: a correct key is not a verification.

    The candidate now names the page that prints, but no height was drawn for it, so the record
    still says `no-measurement`: the fix moves which page is looked up, never whether a fold is
    vouched for.
    """
    previous = stated((0, 1))
    joined = stated((2,), furniture=("opener",))
    printed = stated((0, 1, 2))

    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        page_identities={1: previous, 2: joined},
    )

    record = folded(earned)[0]
    assert record.params["candidate"] == candidate_key(printed)
    assert record.params["verified"] is False
    assert record.params["measured_px"] is None
    assert record.params["unverified"] == "no-measurement"


def test_the_same_page_stated_twice_from_the_same_facts_is_one_key():
    """The other half of the falsifier: a key that changes every run is as useless as one that
    never changes, because a genuine fold could never be verified.

    The second statement lists its blocks backwards, because a plan walked one way and a DOM
    walked the other hold the same page: the key may not depend on the order the caller knew
    things in.
    """
    forwards = stated((0, 1))
    backwards = PageIdentity(
        blocks=((1, text_digest("the printed words")), (0, text_digest("the printed words"))),
        role="reading",
        box=A4.as_dict(),
    )
    assert candidate_key(forwards) == candidate_key(backwards)
    assert fold_key(forwards, stated((2,))) == fold_key(stated((2,)), backwards)

    # And the number that key names is still usable evidence for a fold.
    candidate = fold_key(stated((0, 1)), stated((2,)))
    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        rendered_pages={candidate: A4.page_h - 20.0},
        page_identities=stated_fold(),
    )
    assert folded(earned)[0].params["verified"] is True
    assert folded(earned)[0].params["measured_px"] == round(A4.page_h - 20.0, 1)


def test_a_second_fold_into_one_sheet_is_keyed_on_the_page_that_sheet_has_become():
    """Two thin pages can fold into the same sheet, so the second candidate holds all three.

    Keying the second merge on the first page alone would name a page that does not exist: the
    sheet already carries the page that folded into it. The measured number below belongs to the
    three-page sheet and must verify the second fold.
    """
    capacity = A4.capacity(1)
    fit = PageFit(
        (
            Fitted(1, (0, 1), capacity - 100.0, 0.0, Reason("break", "break.capacity", {})),
            Fitted(2, (2,), 40.0, 0.0, Reason("break", "break.capacity", {})),
            Fitted(3, (3,), 40.0, 0.0, Reason("break", "break.capacity", {})),
        ),
        (),
    )
    identities = {1: stated((0, 1)), 2: stated((2,)), 3: stated((3,))}
    once = fold_key(identities[1], identities[2])
    twice = fold_key(identities[1], identities[2], identities[3])
    assert once != twice

    earned = earn_pages(
        fit,
        owner=owners("section", "section", "section", "section"),
        box=A4,
        rendered_pages={once: A4.page_h, twice: A4.page_h - 30.0},
        page_identities=identities,
    )

    folds = folded(earned)
    assert len(folds) == 2, "both thin pages fit on the first sheet"
    assert folds[-1].params["candidate"] == twice, "the sheet holds all three pages' material"
    assert folds[-1].params["verified"] is True


def test_a_fold_whose_pages_are_not_stated_looks_up_nothing_and_says_so():
    """Class 8 from the other side: with nothing said about what the merged page prints, there is
    no key to look a measurement up by. Silence here is how an indices key kept its old number."""
    earned = earn_pages(
        fit_with((30.0,)),
        owner=owners("section", "section", "section"),
        box=A4,
        rendered_pages={"0123456789abcdef": A4.page_h - 20.0},
    )

    record = folded(earned)[0]
    assert record.params["candidate"] is None
    assert record.params["verified"] is False
    assert record.params["measured_px"] is None
    assert record.params["unverified"] == "no-identity"


def test_the_measured_page_height_reaches_the_fold_through_build_intent():
    """The seam: `report.py` reads the render, `contract.py` hands it on, the fold obeys it."""
    contract = build_intent(closing_edition())
    plan = surface_plan(contract)
    folds = [finding for finding in contract.findings if finding.code == "page.folded"]
    assert folds, "the fixture folds on the plan alone, or this test proves nothing"
    into = folds[0].params["into"]

    candidate = str(folds[0].params["candidate"])
    refused = build_intent(closing_edition(), rendered_pages={candidate: A4.page_h + 12.0})
    assert len(refused.pages) == len(plan["pages"]) + 1, "one sheet is kept, so one page more"
    assert not [row for row in refused.findings if row.code == "page.folded"]
    record = next(
        row
        for row in refused.findings
        if row.code.startswith("page.thin") and "measured_px" in row.params
    )
    assert record.params["page"] == into + 1, "the sheet that stayed is the one after the merge"
    assert record.params["candidate"] == candidate
    assert record.params["measured_px"] == round(A4.page_h + 12.0, 1)
    assert record.code == "page.thin.accidental"


# 2. `page.empty`, both directions ----------------------------------------------


def test_a_sheet_that_prints_nothing_is_removed_and_named():
    """Class 9: a sheet that prints nothing may not be dropped in silence, and may not be kept."""
    fit = PageFit(
        (
            Fitted(1, (0,), A4.capacity(1) - 40.0, 0.0, Reason("break", "break.capacity", {})),
            Fitted(2, (), 0.0, 0.0, Reason("break", "break.capacity", {})),
        ),
        (),
    )
    earned = earn_pages(fit, owner=owners("section"), box=A4)

    assert [page.blocks for page in earned.pages] == [(0,)]
    record = next(row for row in earned.findings if row.code == "page.empty")
    assert record.params["page"] == 2, "the record names the sheet the reader will not find"
    assert record.params["why"]


def test_a_sheet_that_prints_a_repeat_is_not_empty():
    """Class 3: a page is judged by what it prints, not by how many body rows it holds."""
    fit = PageFit(
        (
            Fitted(1, (0,), A4.capacity(1) - 40.0, 0.0, Reason("break", "break.capacity", {})),
            Fitted(
                2,
                (),
                A4.capacity(2) * 0.5,
                0.0,
                Reason("break", "break.capacity", {}),
                repeats=(("pull_quote", A4.capacity(2) * 0.5),),
            ),
        ),
        (),
    )
    earned = earn_pages(fit, owner=owners("section"), box=A4)

    assert not [row for row in earned.findings if row.code == "page.empty"], (
        "a display repeat is paper: the sheet prints a quote, not a folio"
    )
    assert [page.blocks for page in earned.pages] == [(0,), ()]


def test_a_held_list_page_survives_and_names_every_held_story():
    """Class 3 and class 9: the close page prints no body row and is still material.

    `long-read` A4 carries 3 held stories on its close page and `image-heavy` 4. Counting "rows"
    as source body blocks read that sheet as empty. This asserts the page survives the fold of the
    page before it, prints the held list, and says how many pages the edition has.
    """
    contract = build_intent(closing_edition())
    plan = surface_plan(contract)
    close = plan["pages"][-1]

    assert close["role"] == "close"
    assert not close.get("regions"), "the close page draws no body rows: that was the doubt"
    assert [row["title"] for row in close["list"]] == [held.title for held in contract.held]
    assert close["counts"]["held"] == len(contract.held) > 0
    assert close["counts"]["edition_pages"] == len(plan["pages"]) - 1
    assert not [row for row in contract.findings if row.code == "held.omitted-for-space"], (
        "a page printed the list, so nothing was omitted for space"
    )
    assert not [row for row in contract.findings if row.code == "page.empty"]


def test_every_page_of_a_plan_prints_something_a_reader_can_use():
    """The invariant behind `page.empty`: a sheet earns its place with rows, a list or counts.

    Read from the plan, not from the contract's block lists: the close page's list and counts are
    what it prints, and a page carrying only a folio would fail here.
    """
    plan = surface_plan(build_intent(closing_edition()))

    for page in plan["pages"]:
        rows = [
            row
            for region in page.get("regions") or ()
            for row in region.get("blocks", {}).get("body") or ()
        ]
        prints = rows or page.get("list") or page.get("counts") or page.get("note")
        assert prints, f"page {page['number']} prints nothing but its folio"


# 3. A boundary that must not fold ----------------------------------------------


def test_a_thin_last_page_of_story_material_keeps_its_sheet():
    """Class 6: the negative case. A fold here moves a break the reader is following.

    The page carries *story* material whose piece was opened on another page (a capacity break, not
    `break.segment-start`), so folding it would move a break mid-story: the sheet stays and the
    record says why with its numbers.
    """
    owner = {
        0: ("other:0", "other", "A first item"),
        1: ("other:0", "other", "A first item"),
        2: ("other:0", "other", "A first item"),
        3: ("other:9", "other", "A second item"),
    }
    earned = earn_pages(fit_with((500.0, 30.0)), owner=owner, box=A4)

    assert [page.blocks for page in earned.pages] == [(0, 1), (2,), (3,)]
    assert folded(earned) == [], "two items of one kind are still two stories"
    record = thin(earned)[0]
    assert record.code == "page.thin.by-design"
    assert record.params["kinds"] == ["other"]
    assert record.params["px"] == 30.0 and record.params["share"] > 0
    assert "mid-story" in record.params["why"]


def test_a_thin_closing_matter_page_folds_into_the_story_page():
    """Furniture is not a story boundary (Q35's accidental class).

    Measured before this: `image-heavy` A4 p8 printed "CLOSING MATTER / YouTube | Apple | Spotify |
    RSS | NPR" alone on a sheet of 58.0px, because the page's kind ("closing") differed from the
    page before it and the boundary rule protected it. A closing row moves nothing: the story
    before it stays exactly where it printed.
    """
    owner = {
        0: ("lead:T", "lede", "T"),
        1: ("lead:T", "lede", "T"),
        2: ("lead:T", "lede", "T"),
        3: ("closing:3", "closing", None),
    }
    earned = earn_pages(fit_with((500.0, 30.0)), owner=owner, box=A4)

    assert [page.blocks for page in earned.pages] == [(0, 1), (2, 3)], "the closing row joins it"
    fold = folded(earned)[0]
    assert fold.params["page"] == 3 and fold.params["into"] == 2
    assert fold.params["kinds"] == ["closing"]
    assert thin(earned) == [], "a folded page is not a short page"


def test_a_section_transition_inside_one_story_still_folds():
    """The other side of the story rule: one item's section is not a new story.

    A section mark keeps its item's story key, so a thin section page is the tail of the piece the
    page before it carries. Comparing kinds alone refused this merge, which moved no break.
    """
    owner = {
        0: ("lead:T", "lede", "T"),
        1: ("lead:T", "lede", "T"),
        2: ("lead:T", "lede", "T"),
        3: ("lead:T", "section", "Part two"),
    }
    earned = earn_pages(fit_with((500.0, 30.0)), owner=owner, box=A4)

    assert [page.blocks for page in earned.pages] == [(0, 1), (2, 3)]
    assert folded(earned)[0].params["page"] == 3
    assert thin(earned) == []


def test_a_thin_page_that_opens_its_own_piece_folds_into_the_page_before():
    """The positive case: `long-read` A4 p10 is a `break.segment-start` cut that fits.

    It is a different piece from the page before it, and it is allowed because the paginator
    already cut the boundary: the merged page prints the new piece's opener, so a reader is told.
    """
    earned = earn_pages(
        PageFit(
            (
                Fitted(
                    1, (0, 1), A4.capacity(1) - 40.0, 0.0, Reason("break", "break.capacity", {})
                ),
                Fitted(2, (2,), 30.0, 0.0, Reason("break", "break.segment-start", {"at": 2})),
            ),
            (),
        ),
        owner={
            0: ("lead:T", "section", "T"),
            1: ("lead:T", "section", "T"),
            2: ("x:2", "closing", None),
        },
        box=A4,
    )

    assert [page.blocks for page in earned.pages] == [(0, 1, 2)]
    assert folded(earned)[0].params["page"] == 2


def test_a_stranded_tail_that_cannot_fit_records_the_accidental_class():
    """Q35: a tail that could not be placed is `accidental`, and it names the reason."""
    earned = earn_pages(
        PageFit(
            (
                Fitted(1, (0, 1), A4.capacity(1) - 5.0, 0.0, Reason("break", "break.capacity", {})),
                Fitted(2, (2,), 30.0, 0.0, Reason("break", "break.capacity", {})),
            ),
            (),
        ),
        owner=owners("section", "section", "section"),
        box=A4,
    )

    assert [page.blocks for page in earned.pages] == [(0, 1), (2,)]
    record = thin(earned)[0]
    assert record.code == "page.thin.accidental"
    assert record.params["why"] == "it does not fit into the page before it"
    assert record.params["page"] == 2 and record.params["px"] == 30.0


# 4. After a fold, the numbers are recomputed ----------------------------------


def test_a_fold_renumbers_folios_cues_and_the_edition_count_together():
    """Class 6: the page a folio, a cue and the close page's count name must be the page printed.

    The two plans are the same fixture folded and not folded. Everything that names a page — the
    folio label, its "of", the in and out cue destinations, and `counts.edition_pages` — agrees
    with its own plan and with the page count, so a fold cannot leave one of them on the old
    numbering.
    """
    folded_contract = build_intent(closing_edition())
    candidate = next(
        str(row.params["candidate"])
        for row in folded_contract.findings
        if row.code == "page.folded"
    )
    plans = [
        surface_plan(folded_contract),
        surface_plan(build_intent(closing_edition(), rendered_pages={candidate: A4.page_h + 12.0})),
    ]
    assert len(plans[0]["pages"]) != len(plans[1]["pages"]), "the fold must change the page count"

    for plan in plans:
        pages = plan["pages"]
        total = len(pages)
        numbers = {page["number"] for page in pages}
        for page in pages:
            label = f"A{page['number']}"
            assert page["folio"] == {"label": label, "of": str(total)}
            for cue in ("jump_in", "jump_out"):
                text = page.get(cue)
                if text:
                    destination = int(text.split()[-1].lstrip("A"))
                    assert destination in numbers, f"{cue} {text!r} names a page that is not drawn"
        assert pages[-1]["counts"]["edition_pages"] == total - 1
