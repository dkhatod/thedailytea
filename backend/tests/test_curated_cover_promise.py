"""The cover's promise: an honest index, a truthful picture and no commerce lead.

The reader's first page is not a contents list in larger type. These tests read the
primitives the cover actually draws, so a rule that only changes the plan cannot pass.
Corpus assertions use ids and facts read at run time; no source text is stored here.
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
from app.curated.flow.furniture.covers import choose_cover
from app.curated.flow.furniture.covers import lead_family as lead_family_for
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit
from tests.test_curated_critic_fixture import editorial_of, facts_of, page, picture, text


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


def test_the_opening_index_has_no_skipped_numbers_and_binds_minutes_and_pages() -> None:
    """Numbers 1..N, each with the desk's ledger minutes and composed page, on both frames."""
    plan = _plan_with_desks()
    facts = {key: facts_of(key) for key in ("a1", "a2", "a3", "a4")}
    for frame_id in ("a4", "phone"):
        page = _cover(plan, facts, frame_id)
        rows = [prim for prim in page.primitives if prim.group_id == "cover:index"]
        numbers = [line.text for prim in rows for line in prim.lines if line.text.isdigit()]
        assert numbers == ["1", "2", "3"], (frame_id, numbers)
        words = " ".join(_texts(page, "cover:index")).lower()
        for desk, page_no, minutes in (("news", "page 3", "9"), ("local", "page 9", "5")):
            assert desk in words, (frame_id, words)
            assert page_no in words, (frame_id, words)
            assert minutes in words, (frame_id, words)


def test_a_desk_without_a_page_gets_no_number() -> None:
    """Only printing desks are numbered: the index never skips a number."""
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "a4")
    plan = _plan_with_desks()
    facts = {key: facts_of(key) for key in ("a1", "a2", "a3", "a4")}
    # Local's only item has no page, so that desk must not consume the number 2.
    refs = {"a1": 3, "a2": 7, "a4": 11, "_contents": 2}
    page = cover_page(style, plan, facts, cuts_for(style), frame, refs=refs)
    numbers = [
        line.text
        for prim in page.primitives
        if prim.group_id == "cover:index"
        for line in prim.lines
        if line.text.isdigit()
    ]
    assert numbers == ["1", "2"], numbers


def test_rank_numerals_are_a_cell_of_their_own() -> None:
    """A pick's number is a separate small cell, never fused to the headline's first word."""
    plan = _plan_with_desks()
    facts = {key: facts_of(key) for key in ("a1", "a2", "a3", "a4")}
    page = _cover(plan, facts)
    for prim in page.primitives:
        if prim.group_id != "cover:list" or prim.type != "text" or prim.role != "heading":
            continue
        lines = [line.text for line in prim.lines]
        if lines and lines[0].split() and lines[0].split()[0].isdigit():
            raise AssertionError(f"a rank numeral is fused to a headline: {lines}")
    numerals = [
        line.text
        for prim in page.primitives
        if prim.group_id == "cover:rank"
        for line in prim.lines
    ]
    assert numerals == ["2", "3", "4"], numerals


def test_the_why_line_reads_the_art_direction_reason() -> None:
    """The cover says why the paper looks as it does, from one stated ArtDirection reason."""
    plan = _plan_with_art(
        Reason(kind="art", code="art.poster_cover_refused", params={"why": "margin"})
    )
    facts = {key: facts_of(key) for key in ("a1", "a2", "a3", "a4")}
    page = _cover(plan, facts)
    why = " ".join(_texts(page, "cover:why"))
    assert "several stories" in why.lower(), why
    assert len(why.split()) <= 12, why
    assert not ({"margin", "crop", "aspect", "engine", "model"} & set(why.lower().split())), why
    other = _cover(_plan_with_desks(), facts)
    assert "several stories" not in " ".join(_texts(other, "cover:why"))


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
        name, item_id, "the Inside plate names no printed picture"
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
        if choose_cover(plan, facts).name != "type-only" or plan.lead is None:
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
def test_masthead_footer_and_index_share_one_minute_owner() -> None:
    """Decision 26: master, foot and the index rows all read the ledger's printed minutes."""
    style = load_style()
    cuts = cuts_for(style)
    checked = 0
    for name, plan, pool in real_day_plans():
        facts = {item.item_id: item for item in pool}
        composed = compose(style=style, plan=plan, facts=facts, cuts=cuts, frame_id="a4")
        cover = composed.pages[0]
        index = " ".join(_texts(cover, "cover:index"))
        if not index or not plan.desks:
            continue
        ledger = composed.ledger or plan.ledger
        read = ledger.number("edition.read").value
        all_text = " ".join(_texts(cover)).lower()
        shown_read = format_minutes(read)
        if shown_read:
            # A spelled extent that cannot stand on one line falls back to the numeral,
            # with the limit stated as a reason; the one-line law has its own falsifier.
            numeral = f"{shown_read} min".lower() in all_text and any(
                one.code == "cover.extent_numeral" for one in composed.findings
            )
            assert spelled_extent(read).lower() in all_text or numeral, (name, "masthead")
            assert shown_read.lower() in all_text, (name, "footer")
        total = 0.0
        for desk in plan.desks:
            number = ledger.numbers.get(f"desk.{desk.desk_id}.read")
            if number is None or not number.display():
                continue
            total += number.value
            assert number.display() in index, (name, desk.desk_id, "index row")
        # Scoped exception (OakNova 12:17): a non-printing `edition.front` atom
        # must never take a quarter, or the index sums short of its masthead
        # (live-desks: 21 vs 22 quarters after Craft1c's token reflow; red first).
        assert round(total * 4) == round(read * 4), (name, "index sum")
        checked += 1
    assert checked, "no desk day had an opening index"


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
        index = " ".join(_texts(cover, "cover:index"))
        # The six legacy days have no desk index; the footer and masthead still print.
        desk_days_only = bool(index and plan.desks)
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
            assert shown.lower() in all_text, (name, "footer")
        if desk_days_only:
            total = sum(
                ledger.numbers[f"desk.{desk.desk_id}.read"].value
                for desk in plan.desks
                if f"desk.{desk.desk_id}.read" in ledger.numbers
                and ledger.numbers[f"desk.{desk.desk_id}.read"].display()
            )
            assert round(total * 4) == round(read * 4), (name, "index sum")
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
        layout = choose_cover(plan, facts, lead_family_for(style))
        if layout.name not in ("sections", "type-only"):
            continue
        composed = compose(style=style, plan=plan, facts=facts, cuts=cuts, frame_id="a4")
        groups = {primitive.group_id for primitive in composed.pages[0].primitives}
        expected = (
            "cover-sections-display" if layout.name == "sections" else "cover-lead-type-opening-big"
        )
        assert expected in groups, (name, layout.name, sorted(str(x) for x in groups))
        seen.add(layout.name)
    # Amendment 13 §4 refuses `articles="preview"`; the -refetched-desks-preview
    # family was the only type-led day, so only the sections display step remains.
    assert seen == {"sections"}
