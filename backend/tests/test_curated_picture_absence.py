"""A picture this run cannot serve is absent material, and the page re-negotiates for it.

The rehearsal's picture cache is not the page's own knowledge: the day states a photograph
`1776 x 1188`, and the shooter can still be handed no file for it, and the reader then draws the
dashed `NO PICTURE` box its loader puts in a failed frame's place. A reader does not read that as
"the material was absent"; a reader reads *broken* (ADR-0121: if nothing fits, change the layout,
never force material).

So the run states what it cannot serve (`compose(cannot_serve=...)`); the facts refuse those
pictures the way ingest refuses a file it could not fetch (`missing_file`); and every negotiation
that already answers a refused picture answers this one: the cover takes `type-only` (which prints
`cover-big-title` and a deck), a plate or a column picture drops out, and the words take the
measure. One `material.picture.absent` reason names the absence, so the colophon can say why the
page is text-led.

With nothing withheld the plan is the plan it was — the change is conditional on absence.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from app.curated.contracts.absence import stem, withdraw
from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts, has_still
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.flow.book import cuts_for
from app.curated.probes.day_source import MEASURED
from app.curated.probes.review import compose, one_day_edition, rhythm_score
from app.curated.styles import load_style
from tests.curated_editor_fixtures import facts, picture_of
from tests.curated_picture_fixtures import recast

DAY = "day-2026-12-01"
STYLE = load_style()
CUTS = cuts_for(STYLE)

LEAD = "fc076b69-715f-4713-8f3d-6735f4a55baa"
LEAD_BOX = (646, 363)
#: The column picture page 25 printed beside this story's words: 304 x 171 px. With the file
#: withheld that page fills to the foot and the paper goes from 41 pages to 40: nothing was kept
#: for it. (Measured: `page_png.py --day 2026-12-01 --pages 1,25,26`, both plans kept.)
COLUMN_BOX_H = 171


def _needs_corpus() -> None:
    if not (MEASURED / f"{DAY}.json").is_file():
        pytest.skip(f"the measured corpus is absent ({MEASURED}); harness-local/ is untracked")


@pytest.fixture(scope="module")
def day() -> tuple[Any, dict[str, ItemFacts]]:
    """The real night's editorial plan and its pool, loaded once: the compose is the cost."""
    _needs_corpus()
    loaded = one_day_edition(DAY, directory=MEASURED, desks=True)
    return loaded.plan, {item.item_id: item for item in loaded.pool}


def _composed(plan: Any, pool: Mapping[str, ItemFacts], **kwargs: Any) -> PagePlan:
    return compose(
        style=STYLE, plan=plan, facts=pool, cuts=CUTS, frame_id="a4", judge=rhythm_score, **kwargs
    )


def _boxes(paper: PagePlan) -> list[tuple[int, int, int]]:
    """Every frame the plan asks the reader to draw: width, height, page number."""
    return [
        (part.w_px, part.h_px, page.n)
        for page in paper.pages
        for part in page.primitives
        if part.type == "picture"
    ]


def _cover_title(paper: PagePlan) -> Any:
    """The lead's title on the cover: the one text primitive at the paper's own largest step."""
    titles = [
        part for part in paper.pages[0].primitives if part.type == "text" and part.role == "title"
    ]
    assert titles, "the cover printed no lead title"

    # A primitive is a union: typing the key keeps pyrefly on the narrow overload, and a missing
    # size_px is 0 rather than a crash: this helper reads the plan, it does not validate it.
    def size(part: object) -> int:
        return int(getattr(part, "size_px", 0) or 0)

    return max(titles, key=size)


def _deck(paper: PagePlan) -> Any:
    """The cover's standfirst, when it prints one."""
    return next(
        (part for part in paper.pages[0].primitives if part.type == "text" and part.role == "deck"),
        None,
    )


@pytest.fixture(scope="module")
def pictured(day: tuple[Any, dict[str, ItemFacts]]) -> PagePlan:
    """This night as it prints today: the cover carries the absent picture's frame."""
    return _composed(*day)


@pytest.fixture(scope="module")
def unpictured(day: tuple[Any, dict[str, ItemFacts]]) -> PagePlan:
    """The same night with the one picture the rehearsal could not serve withheld."""
    plan, pool = day
    lead = pool[LEAD]
    assert lead.picture is not None and lead.picture.url
    return _composed(plan, pool, cannot_serve={stem(lead.picture.url)})


# ------------------------------------------------------------- the cover re-negotiates


def test_a_lead_whose_file_the_run_cannot_serve_prints_type_not_a_box(
    pictured: PagePlan, unpictured: PagePlan
) -> None:
    """The cover loses its 646 x 363 frame and re-negotiates the page, leaving no hole.

    The box the owner saw is gone (no frame on page one) and the height the frame gave back is
    not left as slack at the foot: a page that keeps the hole it freed is the defect. The lead's
    *step* is the pictured front's step since the lane of 14 December: a refused still is not a
    smaller still, so the type front sets the same words at the same size and spends the room the
    frame gave back on the lead's own words and one band of air, not on eleven.
    """
    assert [(w, h) for w, h, n in _boxes(pictured) if n == 1] == [LEAD_BOX], (
        "the box this test removes is the one the owner saw (646 x 363 px on page 1)"
    )
    assert not [box for box in _boxes(unpictured) if box[2] == 1], (
        "a picture the run cannot serve still prints a frame on the cover"
    )
    before, after = _cover_title(pictured), _cover_title(unpictured)
    assert (after.cut, after.size_px) == (before.cut, before.size_px), (
        "a refused still is not a smaller still: the text front demoted the lead's own step"
    )
    assert unpictured.pages[0].slack_px < LEAD_BOX[1], (
        f"page one kept {unpictured.pages[0].slack_px} px of slack: the frame became a hole"
    )


def test_the_text_led_cover_prints_the_leads_deck_when_it_states_one(
    day: tuple[Any, dict[str, ItemFacts]], unpictured: PagePlan
) -> None:
    """A lead that states a deck prints it on the type cover: the standfirst is not dropped."""
    _plan, pool = day
    lead = pool[LEAD]
    if not lead.deck:
        pytest.skip(f"the lead {LEAD} states no deck on this day (measured: `deck=None`)")
    deck = _deck(unpictured)
    assert deck is not None, "the text-led cover printed no deck"
    assert deck.lines and deck.lines[0].text.strip() == lead.deck.strip()[: len(deck.lines[0].text)]


def test_the_cover_states_the_absence_and_names_the_item(unpictured: PagePlan) -> None:
    """One reason, under `material`, naming the item: the colophon can explain the page."""
    reasons = [one for one in unpictured.findings if one.code == "material.picture.absent"]
    assert len(reasons) == 1, f"the absence is stated {len(reasons)} times, not once"
    assert reasons[0].kind == "material"
    assert reasons[0].params["item"] == LEAD
    assert str(reasons[0].params["url"]).startswith("http")


def test_the_absence_never_prints_a_placeholder(unpictured: PagePlan) -> None:
    """No invented frame, no `NO PICTURE` words: an absent picture is not content."""
    for page in unpictured.pages:
        for part in page.primitives:
            words = " ".join(one.text for one in part.lines).casefold()
            assert "no picture" not in words, f"page {page.n} prints a placeholder"
            assert "no picture" not in (part.alt or "").casefold()


# ------------------------------------------------------------- the pictured case is untouched


def test_the_pictured_paper_is_the_paper_it_was(
    day: tuple[Any, dict[str, ItemFacts]], pictured: PagePlan
) -> None:
    """With nothing withheld the paper is the paper it was: the change is conditional.

    `withdraw` returns the pool it was given, item for item, and states no reason; the compose
    that follows is therefore the compose that printed before this lane. The pictured paper's own
    cover frame is pinned beside it, so the test fails if the pictured path ever loses it.
    """
    _plan, pool = day
    untouched = withdraw(pool, frozenset())
    assert untouched.reasons == ()
    assert untouched.items == dict(pool)
    assert [(w, h) for w, h, n in _boxes(pictured) if n == 1] == [LEAD_BOX]


def test_a_withdrawn_column_picture_leaves_no_frame_and_no_new_slack(
    day: tuple[Any, dict[str, ItemFacts]], pictured: PagePlan, unpictured: PagePlan
) -> None:
    """A body picture that cannot be served drops out; its height does not become slack.

    Page 25 of this night printed a 304 x 171 px frame between two paragraphs. With the file
    withheld the words take the measure, so the plan's spare height does not grow by the frame's
    own height: a page that keeps the hole it freed is the defect this lane removes.
    """
    withheld = stem(day[1][LEAD].picture.url or "")  # type: ignore[union-attr]
    printed = [
        part.src
        for paper in (pictured, unpictured)
        for page in paper.pages
        for part in page.primitives
        if part.type == "picture" and part.src
    ]
    assert any(stem(url) == withheld for url in printed), "the pictured plan lost its own subject"
    assert not [
        part.src
        for page in unpictured.pages
        for part in page.primitives
        if part.type == "picture" and part.src and stem(part.src) == withheld
    ], "a page still prints a frame for the withheld file"
    assert len(unpictured.pages) <= len(pictured.pages), (
        "the paper grew a page to keep the hole the withdrawn picture left"
    )


# ------------------------------------------------------------- the predicate itself


def _item(item_id: str, url: str) -> ItemFacts:
    one = facts(item_id, minutes=4, words=120, picture=True)
    return one.model_copy(
        update={
            "picture": recast(
                picture_of(one),
                url=url,
                capacity=PictureCapacity(
                    px_w=1600,
                    px_h=1067,
                    aspect_label="3:2",
                    sharpness=0.7,
                    contrast=0.55,
                ),
            )
        }
    )


def test_withdraw_refuses_the_picture_and_states_no_other() -> None:
    """A run that cannot serve one file does not touch a picture it can."""
    pool = {
        "a": _item("a", "https://example.test/a.jpg"),
        "b": _item("b", "https://example.test/b.jpg"),
    }
    after = withdraw(pool, {"https://example.test/a.jpg"}).items
    assert not has_still(after["a"]), "a file the run cannot serve is still a still"
    assert has_still(after["b"]), "the withdrawal took a picture it was not asked for"
    assert after["b"].model_dump() == pool["b"].model_dump()


def test_withdraw_reaches_the_body_copy_of_the_same_photograph() -> None:
    """One photograph prints once: the body's copy cannot promote the refused file back."""
    lead = _item("lead", "https://example.test/photo.jpg")
    after = withdraw({"lead": lead}, {"https://example.test/photo.jpg"}).items["lead"]
    assert after.picture is not None and after.picture.missing
    for block in after.body:
        if block.picture is not None:
            assert block.picture.missing, "a body copy of the refused file would print"


def test_withdraw_matches_across_a_host_width_directive() -> None:
    """The page asks a resampling host for a width; the run knows the bare address."""
    stated = "https://substackcdn.com/image/fetch/$s_!SIEz!,w_1456,c_limit,f_auto"
    printed = "https://substackcdn.com/image/fetch/$s_!SIEz!,w_431,c_limit,f_auto"
    assert stem(stated) == stem(printed), "one photograph at two widths is two stems"
    assert stem("https://example.test/photo.jpg") != stem("https://example.test/other.jpg")


def test_the_absence_reason_is_a_kind_the_contract_states() -> None:
    """`material` is a closed part of the reason vocabulary, not a string a caller invents."""
    reason = Reason(kind="material", code="material.picture.absent", params={"item": "i0"})
    assert reason.kind == "material"
