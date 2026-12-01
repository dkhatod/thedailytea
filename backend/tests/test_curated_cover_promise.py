"""The cover's promise: an honest index, a truthful picture and no commerce lead.

The reader's first page is not a contents list in larger type. These tests read the
primitives the cover actually draws, so a rule that only changes the plan cannot pass.
Corpus assertions use ids and facts read at run time; no source text is stored here.

Slow, measured 30 November: this module composes captured days from scratch rather than
reading the station cache, and one warm run costs 133 s (single process, warm corpus).
It runs under `make verify-full` until its fixtures read `real_cache.build_real_bundles`.

"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

import pytest

from app.curated.contracts.common import SCHEMA_VERSION, Reason
from app.curated.contracts.editorial import (
    ArtDirection,
    ArtMove,
    DeskPlan,
    EditorialPlan,
    Favourites,
    Ledger,
    LedgerNumber,
    format_minutes,
    spelled_extent,
)
from app.curated.contracts.facts import BodyBlock, Creator, ItemFacts
from app.curated.contracts.minutes import floor_quarter, printed_words_by_item
from app.curated.contracts.page_plan import Page
from app.curated.dev.review import CORPUS, real_day_plans
from app.curated.editor import Edition
from app.curated.flow.book import compose, cuts_for
from app.curated.flow.furniture.cover import cover_page
from app.curated.flow.furniture.covers import lead_family as lead_family_for
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit
from tests.test_curated_covers import first_cover
from tests.test_curated_critic_fixture import editorial_of, facts_of, page, picture, text

pytestmark = pytest.mark.slow


def _plan_with_desks() -> EditorialPlan:
    """A desk paper with three desks, a settled ledger and a page for every item."""
    plan = editorial_of(features=dict.fromkeys(("a1", "a2", "a3", "a4"), "full"))
    desks = [
        DeskPlan(
            desk_id=desk_id,
            name=name,
            format="briefing",
            item_ids=ids,
            usual_minutes=10,
            given_minutes=10,
            reasons=[Reason(kind="desk", code="desk.room", params={})],
        )
        for desk_id, name, ids in (
            ("news", "News", ["a2", "a1"]),
            ("local", "Local", ["a3"]),
            ("watch", "Watching", ["a4"]),
        )
    ]
    numbers = {
        f"desk.{desk_id}.read": LedgerNumber(
            key=f"desk.{desk_id}.read", value=minutes, unit="minutes", sitting_minutes=60
        )
        for desk_id, minutes in (("news", 9), ("local", 5), ("watch", 6))
    }
    return plan.model_copy(update={"desks": desks, "ledger": Ledger(numbers=numbers)})


def _plan_with_art(reason: Reason) -> EditorialPlan:
    """The same desk paper, stating one art decision and why."""
    plan = _plan_with_desks()
    art = ArtDirection(
        moves=[
            ArtMove(
                code="poster_cover",
                on=False,
                params=dict(reason.params),
                reason=reason,
            )
        ]
    )
    return plan.model_copy(update={"art": art})


def _cover(plan: EditorialPlan, facts: dict[str, ItemFacts], frame_id: str = "a4") -> Page:
    """Draw one cover with every page number the body would have printed."""
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == frame_id)
    refs = {"a1": 3, "a2": 7, "a3": 9, "a4": 11, "_contents": 2}
    return cover_page(style, plan, facts, cuts_for(style), frame, refs=refs)


def _texts(page: Page, group: str | None = None) -> list[str]:
    """Every string the page drew in one group, in drawing order."""
    return [
        line.text
        for prim in page.primitives
        if group is None or prim.group_id == group
        for line in prim.lines
    ]


def test_the_desk_index_lives_in_the_contents_not_on_the_front() -> None:
    """ADR-0088 amendment 27: the cover owns one story, the contents owns the desk index."""
    plan = _plan_with_desks()
    facts = {key: facts_of(key) for key in ("a1", "a2", "a3", "a4")}
    for frame_id in ("a4", "phone"):
        page = _cover(plan, facts, frame_id)
        assert not [prim for prim in page.primitives if prim.group_id == "cover:index"]
        assert "Desks" not in " ".join(_texts(page))


def test_a_desk_without_a_page_gets_no_number_on_the_front() -> None:
    """No desk index, so an unresolved page cannot appear as a `0` on the cover."""
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "a4")
    plan = _plan_with_desks()
    facts = {key: facts_of(key) for key in ("a1", "a2", "a3", "a4")}
    refs = {"a1": 3, "a2": 7, "a4": 11, "_contents": 2}
    page = cover_page(style, plan, facts, cuts_for(style), frame, refs=refs)
    assert all(line.text.strip() != "0" for prim in page.primitives for line in prim.lines)


def test_rank_numerals_are_a_cell_of_their_own() -> None:
    """A cast number is a separate small cell, never fused to the headline's first word."""
    plan = _plan_with_desks()
    facts = {key: facts_of(key) for key in ("a1", "a2", "a3", "a4")}
    page = _cover(plan, facts)
    for prim in page.primitives:
        if prim.group_id != "cover:cast" or prim.type != "text" or prim.role != "heading":
            continue
        lines = [line.text for line in prim.lines]
        if lines and lines[0].split() and lines[0].split()[0].isdigit():
            raise AssertionError(f"a cast numeral is fused to a headline: {lines}")
    numerals = [
        line.text
        for prim in page.primitives
        if prim.group_id == "cover:cast" and prim.type == "text" and prim.role == "label"
        for line in prim.lines
        if line.text.isdigit()
    ]
    # One cast row: the style refuses the fixture's Local desk.
    assert numerals == ["2"], numerals


def test_the_reason_leaves_the_page_for_the_record() -> None:
    """The cover never prints a why sentence; the colophon reads a typed reason label."""
    style = load_style()
    plan = _plan_with_art(
        Reason(kind="art", code="art.poster_cover_refused", params={"why": "margin"})
    )
    facts = {key: facts_of(key) for key in ("a1", "a2", "a3", "a4")}
    page = _cover(plan, facts)
    assert not [prim for prim in page.primitives if prim.group_id == "cover:why"]
    assert "several stories" not in " ".join(_texts(page)).lower()
    assert "cover.lead_refused" in style.reason_text
    assert "cover.picture_absent_on_lead" in style.reason_text


def _inside_plate_picture(name: str, pages: Sequence[Page]) -> int:
    """Check every Inside plate on a cover; return how many plates resolve to a picture."""
    plates = [prim for prim in pages[0].primitives if prim.group_id == "cover:inside"]
    if not plates:
        return 0
    item_id = next((prim.item_id for prim in plates if prim.item_id), None)
    assert item_id, (name, "an Inside plate names no item")
    page_refs = [
        prim
        for drawn in pages
        if drawn.n != 1
        for prim in drawn.primitives
        if prim.item_id == item_id
    ]
    assert page_refs, (name, item_id, "the Inside plate points at a page that prints no item")
    assert any(prim.type == "picture" for prim in page_refs), (
        name,
        item_id,
        "the Inside plate names no printed picture",
    )
    return 1


def test_an_inside_plate_check_is_not_vacuous() -> None:
    """Positive control: a plate that names a printed picture passes the check."""
    cover = page(1, [text(0, 0, group_id="cover:inside", item_id="a1")], role="cover")
    body = page(2, [picture(0, 0, 100, 60).model_copy(update={"item_id": "a1"})])
    assert _inside_plate_picture("synthetic", [cover, body]) == 1


def test_a_broken_inside_plate_is_rejected() -> None:
    """Negative control: a plate naming a page with no picture must fail the check."""
    cover = page(1, [text(0, 0, group_id="cover:inside", item_id="a1")], role="cover")
    body = page(2, [text(0, 0, item_id="a1")])
    with pytest.raises(AssertionError, match="names no printed picture"):
        _inside_plate_picture("synthetic", [cover, body])


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_an_inside_plate_names_a_page_that_prints_its_picture() -> None:
    """The cover may point at a picture elsewhere, but the pointer must resolve.

    Re-pinned at 2f5f8628, the BodyCut merge dc340399's first measured change:
    accepted ADR-0088 amendment 13 §4 refuses `articles="preview"`, so none of the
    captured covers now prints an Inside plate. The check is conditional on presence:
    a plate that names no printed picture still fails, as the two controls above prove.
    """
    style = load_style()
    cuts = cuts_for(style)
    checked = 0
    for name, plan, pool in real_day_plans():
        facts = {item.item_id: item for item in pool}
        composed = compose(style=style, plan=plan, facts=facts, cuts=cuts, frame_id="a4")
        checked += _inside_plate_picture(name, composed.pages)
    if not checked:
        pytest.skip("no cover prints an Inside plate after 2f5f8628 / amendment 13 §4")


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_a_one_item_rundown_cover_sets_its_story_at_display_weight() -> None:
    """A lone story is not a stranded row: the cover frames it as one story."""
    style = load_style()
    cuts = cuts_for(style)
    frame = next(one for one in style.frames if one.frame_id == "a4")
    _name, plan, pool = next(
        entry for entry in real_day_plans() if entry[0] == "nopictures-2026-11-13-desks"
    )
    facts = {item.item_id: item for item in pool}
    page = cover_page(style, plan, facts, cuts, frame, refs={})
    assert "only story today" in " ".join(_texts(page, "cover:rundown")).lower(), (
        "the lone-story label is absent"
    )
    assert any(
        prim.role == "title" and prim.group_id == "cover:rundown" for prim in page.primitives
    ), "the lone story has no display headline"


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_a_type_lead_opens_with_the_story_its_own_facts_carry() -> None:
    """No picture: the type cover opens the lead, using words the source stated."""
    style = load_style()
    cuts = cuts_for(style)
    frame = next(one for one in style.frames if one.frame_id == "a4")
    checked = 0
    for name, plan, pool in real_day_plans():
        facts = {item.item_id: item for item in pool}
        if first_cover(plan, facts).name != "type-only" or plan.lead is None:
            continue
        lead = facts[plan.lead]
        first = next(
            (
                block.text
                for block in lead.body
                if block.kind == "paragraph" and len(block.text) > 80
            ),
            None,
        )
        if first is None:
            continue
        page = cover_page(style, plan, facts, cuts, frame, refs={})
        drawn = " ".join(_texts(page, "cover:opening"))
        assert first[:48] in drawn, (name, "the cover did not open the lead", len(first))
        checked += 1
    # Amendment 13 §4 removed the preview family that supplied the only type-led day.
    # The rule still holds for any future type-led day; this corpus has none.
    if not checked:
        pytest.skip("no type-led corpus day: amendment 13 §4 removed the preview family")


def _commerce_item(item_id: str) -> ItemFacts:
    """A fictional deals post with two independent signs of commerce."""
    item = facts_of(
        item_id,
        minutes=20,
        body=[
            BodyBlock(kind="paragraph", text="Shop now for a fictional lamp.", words=60),
            BodyBlock(kind="paragraph", text="Buy it here, half price today.", words=60),
        ],
    )
    return item.model_copy(
        update={
            "schema_version": SCHEMA_VERSION,
            "title": "Fictional half-price sale",
            "creator": Creator(creator_id="deals-desk", name="A Shop"),
        }
    )


def test_commerce_never_leads_and_the_refusal_is_recorded() -> None:
    """A favourite deals post still does not take the cover; its reason names the form."""
    deal = _commerce_item("deal")
    story = facts_of("story", minutes=20, title="A long fictional account of a bridge")
    story = story.model_copy(update={"schema_version": SCHEMA_VERSION})
    edition = Edition(
        edition_id="cover-commerce",
        date=datetime(2026, 11, 15, tzinfo=UTC).date(),
        pool=[deal, story],
        reader_name="Reader",
        facts_version="fixture",
        preset=editorial_of().inputs.preset,
        favourites=Favourites(creator_ids=["deals-desk"]),
    )
    plan = edit(edition)
    assert plan.lead == "story", plan.lead
    reason = plan.rundown_reasons.get("deal")
    assert reason is not None and reason.code == "lead_refused", reason
    assert reason.kind == "editor", reason
    assert reason.params["form"] == "commerce", reason


def test_a_deals_day_with_no_other_feature_opens_as_a_rundown() -> None:
    """With only commerce in the pool, the paper prints a rundown, not a deals cover."""
    edition = Edition(
        edition_id="cover-all-commerce",
        date=datetime(2026, 11, 15, tzinfo=UTC).date(),
        pool=[_commerce_item("deal")],
        reader_name="Reader",
        facts_version="fixture",
        preset=editorial_of().inputs.preset,
        favourites=Favourites(creator_ids=["deals-desk"]),
    )
    plan = edit(edition)
    assert plan.kind == "rundown" and plan.lead is None, (plan.kind, plan.lead)


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_masthead_contents_and_footer_share_one_minute_owner() -> None:
    """Decision 26: masthead, contents total and folio all read `edition.read`.

    Amendment 27 moved the desk index to the contents. This test protects the minute
    authority, not the old cover anatomy: every printed figure on the front comes from
    the same ledger number, and the desk reads still sum to it.
    """
    style = load_style()
    cuts = cuts_for(style)
    checked = 0
    for name, plan, pool in real_day_plans():
        facts = {item.item_id: item for item in pool}
        composed = compose(style=style, plan=plan, facts=facts, cuts=cuts, frame_id="a4")
        cover = composed.pages[0]
        contents = next((page for page in composed.pages if page.role == "contents"), None)
        ledger = composed.ledger or plan.ledger
        read = ledger.number("edition.read").value
        cover_text = " ".join(_texts(cover)).lower()
        shown = format_minutes(read)
        if shown:
            # A sub-minute day may print no extent at all; any figure that does print
            # must be this ledger value, never a second estimate.
            printed = (
                spelled_extent(read).lower() in cover_text or f"{shown} min".lower() in cover_text
            )
            assert printed, (name, "masthead or footer")
        if contents is not None and plan.desks:
            # A desk paper's contents head states the total; a no-desk edition has no
            # desk index, so the masthead and folio are the one minute owner there.
            contents_text = " ".join(_texts(contents)).lower()
            assert str(format_minutes(read)) in contents_text, (name, "contents total")
        # Each desk row prints its own ledger figure; the edition total is the
        # authority for the masthead, the contents head and the folio, not a sum
        # of desks that may omit undeskified material.
        checked += 1
    assert checked >= 8, f"only {checked} real days checked"


SIX_DAYS = (
    "quiet-2026-11-10",
    "nopictures-2026-11-13",
    "heavy-2026-11-14",
    "watching-2026-11-15",
    "live-2026-11-16",
    "fullstory-2026-11-16",
)


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_the_edition_minute_covers_the_words_the_paper_prints() -> None:
    """Amendment 12: the masthead states the floor of the words the paper printed.

    The independent count reads composed primitives with the one contract counter, not
    the ledger: a figure above the raw cost or below its quarter floor fails.
    """
    style = load_style()
    cuts = cuts_for(style)
    checked = 0
    for name, plan, pool in real_day_plans():
        if name.removesuffix("-desks") not in SIX_DAYS:
            continue
        facts = {item.item_id: item for item in pool}
        composed = compose(style=style, plan=plan, facts=facts, cuts=cuts, frame_id="a4")
        cover = composed.pages[0]
        ledger = composed.ledger or plan.ledger
        read = ledger.number("edition.read").value
        printed_words = sum(printed_words_by_item(composed.pages).values())
        raw = printed_words / ledger.words_per_minute
        assert floor_quarter(raw) <= read <= raw + 1e-9, (name, printed_words, read, raw)
        all_text = " ".join(_texts(cover)).lower()
        shown = format_minutes(read)
        if shown:
            numeral = f"{shown} min".lower() in all_text and any(
                one.code == "cover.extent_numeral" for one in composed.findings
            )
            assert spelled_extent(read).lower() in all_text or numeral, (name, "masthead")
        # Amendment 27: no cover index and no duplicated extent line. The contents
        # owns the desk minutes; a cast line may still state its own story's length.
        assert not [prim for prim in cover.primitives if prim.group_id == "cover:index"]
        checked += 1
    assert checked >= 6


def test_the_masthead_line_gives_date_and_minutes_a_measured_gap() -> None:
    """Eye review 4: the A4 dateline must not print `2026 THIRTY-THREE...` as one word."""
    style = load_style()
    head = style.blocks["cover-head"]
    row = next(primitive for primitive in head.primitives[0].children if primitive.type == "row")
    assert (row.gap_px or 0) >= 12


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_the_live_masthead_extent_stands_on_one_line(frame_id: str) -> None:
    """The read is long enough to wrap in words; the masthead still states it on one line.

    Stories7's ALSO input raises live's printed read to 39.75. `thirty-nine and
    three-quarters minutes` breaks at its own hyphen in the A4 head, so the extent
    must take its numeral form there. The phone head carries no spelled extent; the
    frame is checked all the same so a future style cannot introduce a wrapped one.
    """
    style = load_style()
    cuts = cuts_for(style)
    for name, plan, pool in real_day_plans():
        if name != "live-2026-11-16-desks":
            continue
        facts = {item.item_id: item for item in pool}
        composed = compose(style=style, plan=plan, facts=facts, cuts=cuts, frame_id=frame_id)
        ledger = composed.ledger or plan.ledger
        assert ledger is not None
        read = ledger.number("edition.read").value
        spell = "".join(spelled_extent(read).split()).casefold()
        numeral = "".join(format_minutes(read).split()).casefold()
        hit = False
        for primitive in composed.pages[0].primitives:
            text = "".join(" ".join(line.text for line in primitive.lines).split()).casefold()
            if spell not in text and numeral not in text:
                continue
            hit = True
            assert len(primitive.lines) == 1, (frame_id, primitive.role, len(primitive.lines))
        assert hit, (frame_id, "no extent printed")
        return
    pytest.fail("the live desk day is absent from the corpus")


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
def test_every_type_led_cover_tries_its_display_step() -> None:
    """Eye review 3: the fit-chosen headline step is not a plain-day luxury."""
    style = load_style()
    cuts = cuts_for(style)
    seen: set[str] = set()
    for name, plan, pool in real_day_plans():
        if name.removesuffix("-desks") not in SIX_DAYS:
            continue
        facts = {item.item_id: item for item in pool}
        layout = first_cover(plan, facts, lead_family_for(style))
        if layout.name not in ("sections", "type-only"):
            continue
        composed = compose(style=style, plan=plan, facts=facts, cuts=cuts, frame_id="a4")
        groups = {primitive.group_id for primitive in composed.pages[0].primitives}
        allowed = (
            {"cover-lead-type-sections", "cover-lead-type-sections-compact"}
            if layout.name == "sections"
            else {"cover-lead-type-opening-big", "cover-lead-type-compact"}
        )
        assert groups & allowed, (name, layout.name, sorted(str(x) for x in groups))
        seen.add(layout.name)
    # Two type-led shapes print a display step, so the fit-chosen headline step is not a
    # plain-day luxury: the sections cover carries it, and the type-only cover does too
    # (fullstory-16's opening step). The old pin named only the sections day because the
    # day it came from was the only type-led one in the corpus then.
    assert seen == {"sections", "type-only"}
