"""The day's shape picks the day's cover, and the cover says which rule picked it.

The owner approved six covers (plan §8.0). A cover that is chosen but not recorded is an
opinion; a cover whose rule cannot be read is a guess. These tests read the rule: each of the
six day shapes gets its approved cover, and the plan carries the choice as a `layout` reason.
"""

from __future__ import annotations

import hashlib
import json
from itertools import pairwise
from typing import Any

import pytest

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import DeskPlan, EditorialPlan, RundownGroup
from app.curated.contracts.facts import ItemFacts, Picture, has_still
from app.curated.contracts.style import Primitive
from app.curated.dev.review import CORPUS, real_day_plans
from app.curated.flow.book import compose, cuts_for, desk_pages
from app.curated.flow.furniture.cover import cover_page
from app.curated.flow.furniture.cover_air import tail_gap
from app.curated.flow.furniture.cover_quiet import quiet_block
from app.curated.flow.furniture.covers import (
    LAYOUTS,
    choose_cover,
    is_quiet_day,
)
from app.curated.flow.furniture.head import cover_box
from app.curated.styles import load_style
from tests.test_curated_critic_fixture import editorial_of, facts_of


def _plan(**updates: object) -> EditorialPlan:
    """A small edition, changed into the day shape a rule reads."""
    return editorial_of().model_copy(update=updates)


def _lead(kind: str = "article", *, picture: bool = False) -> dict[str, ItemFacts]:
    """The facts of a lead, with a half-page picture or none."""
    facts = facts_of("lead-1", kind=kind)
    if picture:
        facts = facts.model_copy(
            update={
                "picture": Picture(
                    kind="photograph",
                    aspect="3:2",
                    url="https://images.example.com/a.jpg",
                    px_w=1600,
                    px_h=1067,
                    sharpness=0.8,
                    contrast=0.6,
                )
            }
        )
    return {"lead-1": facts}


def _with_lead(**updates: object) -> EditorialPlan:
    """An edition whose lead is `lead-1` and that has enough features not to be a quiet day."""
    plan = _plan(lead="lead-1", **updates)
    if len(plan.features) >= 3:
        return plan
    first = plan.features[0]
    extra = [first.model_copy(update={"item_id": f"extra-{index}"}) for index in (1, 2)]
    return plan.model_copy(update={"features": [*plan.features, *extra]})


def test_a_picture_lead_gets_the_picture_cover() -> None:
    """The lead has a picture that can carry the cover: the picture leads."""
    assert choose_cover(_with_lead(), _lead(picture=True)).name == "picture-lead"


def test_a_lead_without_a_dominating_picture_gets_the_type_only_cover() -> None:
    """No picture, or one too small to carry a cover: the type leads."""
    assert choose_cover(_with_lead(), _lead()).name == "type-only"


def test_a_video_lead_gets_the_video_cover() -> None:
    """A video's still prints with its play mark: the video cover."""
    assert choose_cover(_with_lead(), _lead("video", picture=True)).name == "video-lead"


def test_a_rundown_edition_gets_the_quiet_cover() -> None:
    """No lead and no features: nothing to shout about, so the quiet cover."""
    quiet = editorial_of().model_copy(update={"lead": None, "features": []})
    assert choose_cover(quiet, {}).name == "quiet"


def test_a_news_heavy_day_gets_the_briefing_cover() -> None:
    """A day of many briefs is a briefing: the cover prints the briefs themselves."""
    plan = _with_lead()
    heavy = plan.model_copy(
        update={
            "rundown": [
                RundownGroup.model_construct(group_id="news", item_ids=[f"b{i}" for i in range(9)])
            ]
        }
    )
    assert choose_cover(heavy, _lead(picture=True)).name == "briefing"


def test_a_paper_with_sections_gets_the_contents_cover() -> None:
    """Desks print as light departments: the cover leads with where things are."""
    desk = DeskPlan.model_construct(desk_id="news", name="News", format="feature")
    plan = _with_lead().model_copy(
        update={
            "desks": [
                desk,
                DeskPlan.model_construct(desk_id="watch", name="Watching", format="watch_grid"),
            ]
        }
    )
    assert choose_cover(plan, _lead(picture=True)).name == "sections"


_CORPUS_MARK = "the private corpus is not here"


def _bands(page):
    """The page's vertical bands, side-by-side parts merged, in reading order."""
    spans = sorted(
        (one.y_px, one.y_px + one.h_px)
        for one in page.primitives
        if one.type in ("text", "rule", "rows", "picture") and one.role != "folio"
    )
    bands: list[list[int]] = []
    for top, bottom in spans:
        if bands and top <= bands[-1][1]:
            bands[-1][1] = max(bands[-1][1], bottom)
        else:
            bands.append([top, bottom])
    return [(top, bottom) for top, bottom in bands]


def _gaps(page, frame) -> list[int]:
    bands = _bands(page)
    return [bands[i + 1][0] - bands[i][1] for i in range(len(bands) - 1)]


@pytest.mark.skipif(not CORPUS.is_dir(), reason=_CORPUS_MARK)
def test_the_cover_tail_lines_never_share_pixels() -> None:
    """The desk label, contents pointer and extent are three lines, never one band.

    On live-2026-11-16-refetched-desks' phone cover they shared twenty pixels (727/721/729);
    A4 nearly touched. Three separately rendered blocks must be stacked with stated gaps.
    """
    style = load_style()
    cuts = cuts_for(style)
    checked = 0
    for name, plan, pool in real_day_plans():
        if not name.endswith("-desks"):
            continue
        facts = {item.item_id: item for item in pool}
        for frame in style.frames:
            page = cover_page(style, plan, facts, cuts, frame, refs={})
            letters = [one for one in page.primitives if one.y_px > frame.height_px // 2]
            spans = sorted(
                (
                    one.y_px,
                    one.y_px + one.h_px,
                    one.x_px,
                    one.x_px + one.w_px,
                    one.role,
                )
                for one in letters
                if one.h_px
            )
            # DK0457 sets rank numerals in their own cell beside the headline, so two
            # primitives may share a baseline without sharing a pixel. Check the vertical
            # gap only where their horizontal spans actually meet.
            for first, second in pairwise(spans):
                if second[2] < first[3] and first[2] < second[3]:
                    assert second[0] >= first[1], (name, frame.frame_id, first, second)
            checked += 1
    assert checked, "no desk day's cover was checked"


@pytest.mark.skipif(not CORPUS.is_dir(), reason=_CORPUS_MARK)
def test_the_closing_lines_stand_one_stated_gap_above_the_folio() -> None:
    """The tail is furniture too: it keeps its stated gap to the page's own folio band.

    The quiet phone cover's pointer ended 3 px above the folio (ink at y 799, the folio's
    band at 802): the stack's own gap rule held between the closing lines but not to the
    page's furniture. The cover's box ends where the folio's band begins, so the lowest
    ink on every cover, on both frames, stands one stated gap above it.
    """
    style = load_style()
    cuts = cuts_for(style)
    gap = tail_gap(style)
    checked = 0
    for name, plan, pool in real_day_plans():
        facts = {item.item_id: item for item in pool}
        for frame in style.frames:
            page = cover_page(style, plan, facts, cuts, frame, refs={})
            # `cover_box` measures the cover's real folio (ADR §8: the folio states the
            # section and the preset, never the internal shape), so it takes no shape name.
            box = cover_box(style, plan, frame, cuts)
            deepest = max((one.y_px + one.h_px for one in page.primitives if one.h_px), default=0)
            assert deepest <= box.bottom_px - gap, (
                name,
                frame.frame_id,
                "deepest",
                deepest,
                "box foot",
                box.bottom_px,
            )
            checked += 1
    assert checked, "no cover was checked"


@pytest.mark.skipif(not CORPUS.is_dir(), reason=_CORPUS_MARK)
def test_a_quiet_cover_frames_the_lone_lead_in_two_named_fields() -> None:
    """The quiet cover prints the lead alone, framed by two stated air fields.

    The ruling: no picks and no quiet sentence on a day whose ranked cast is empty or
    single. The lead is the page; the spare is split into exactly two measured fields
    (above and below it), each no deeper than half the page; the foot carries the desk
    line and the contents pointer. The missing picks block is a stated reason.
    """
    style = load_style()
    cuts = cuts_for(style)
    frame = next(one for one in style.frames if one.frame_id == "a4")
    _name, plan, pool = next(
        (name, plan, pool)
        for name, plan, pool in real_day_plans()
        if name.startswith("quiet-2026-11-10") and name.endswith("-desks")
    )
    facts = {item.item_id: item for item in pool}
    assert plan.lead is not None, "a quiet cover needs its lead"
    others = [one.item_id for one in plan.features if one.item_id != plan.lead]
    refs = {others[0]: 2} if others else {}
    page = cover_page(style, plan, facts, cuts, frame, refs=refs)
    text = " ".join(line.text for one in page.primitives for line in one.lines)
    assert facts[plan.lead].title in text
    if others:
        assert all(facts[one].title not in text for one in others), "a quiet cover lists a pick"
    assert "Desks" in text, text
    assert "Watching 2 · page 2" in text, text
    assert "are quiet today" in text, text
    assert "min to watch" in text, text
    assert page.finding is not None
    assert page.finding.code == "fit.cover_picks_absent", page.finding
    assert page.finding.params["picks"] == len(others)
    gaps = _gaps(page, frame)
    assert min(gaps) >= 0, gaps
    budget = frame.height_px // 2
    assert max(gaps) <= budget, (gaps, budget)
    fields = [gap for gap in gaps if gap > frame.line_px * 3]
    assert len(fields) == 2, (gaps, fields)
    assert abs(fields[0] - fields[1]) <= frame.line_px, fields


def _quiet_day():
    return next(
        (name, plan, pool)
        for name, plan, pool in real_day_plans()
        if name == "quiet-2026-11-10-desks"
    )


@pytest.mark.skipif(not CORPUS.is_dir(), reason=_CORPUS_MARK)
def test_a_quiet_day_spends_no_contents_page_on_either_frame() -> None:
    """The fold: the quiet cover IS the front matter, so the body begins on page 2."""
    style = load_style()
    cuts = cuts_for(style)
    _name, plan, pool = _quiet_day()
    facts = {item.item_id: item for item in pool}
    assert is_quiet_day(plan)
    for frame in style.frames:
        composed = compose(style=style, plan=plan, facts=facts, cuts=cuts, frame_id=frame.frame_id)
        roles = [page.role for page in composed.pages]
        assert "contents" not in roles, (frame.frame_id, roles)
        assert composed.pages[0].role == "cover"
        assert composed.pages[1].role == "body" and composed.pages[1].n == 2, frame.frame_id
        text = " ".join(
            line.text
            for page in composed.pages[:1]
            for prim in page.primitives
            for line in prim.lines
        )
        assert "Watching 2 · page 2" in text, (frame.frame_id, text[:200])


@pytest.mark.skipif(not CORPUS.is_dir(), reason=_CORPUS_MARK)
def test_the_phone_quiet_lead_uses_its_own_type_step() -> None:
    """The a4 display step never composes on the phone frame for a quiet day."""
    style = load_style()
    cuts = cuts_for(style)
    _name, plan, pool = _quiet_day()
    facts = {item.item_id: item for item in pool}
    sizes = {}
    for frame in style.frames:
        page = cover_page(style, plan, facts, cuts, frame, refs={})
        lead = [
            prim for prim in page.primitives if prim.item_id == plan.lead and prim.role == "title"
        ]
        assert lead, frame.frame_id
        sizes[frame.frame_id] = max(prim.size_px or 0 for prim in lead)
    a4 = next(one for one in style.frames if one.frame_id == "a4")
    phone = next(one for one in style.frames if one.frame_id == "phone")
    assert sizes["a4"] == style.types["cover-big-title"].size_px
    expected = round(style.types["cover-quiet-phone"].size_px * phone.type_scale.display)
    assert sizes["phone"] == expected
    a4_phone_step = round(style.types["cover-big-title"].size_px * phone.type_scale.display)
    assert sizes["phone"] != a4_phone_step
    assert a4.width_px > phone.width_px


#: The multi-desk front matter at the fold's base, with the quiet gate disabled: cover and
#: contents, in that role order. Captured from the working tree at the fold's branch point;
#: Re-pinned for the approved folio, source-chrome and lead-continuation changes.
#: the fold must never change these bytes.
#: Re-captured once, at the r10 closing row (the short-column law): the fronts'
#: geometry is unchanged, and the numbers the body hands the front (an item's page number
#: in the cover's read-promise, the contents' index) moved with the denser body (live a4:
#: 15 -> 13 pages), as the front's own rule says they must.
# r11 Clean: chrome-only edits moved live cover page numbers and read minutes (a4 + phone).
# ADR-0088 a10 §1/§14.4: the front now prints settled costs (live a4 44 -> 29.25 min,
# heavy 14 -> 11.75), item lengths and a separately keyed desk room, so these hashes move.
# Geometry and order are unchanged; only the numbers and their labels differ.
#: DK0466 (FairFinish): one cause moves six fronts, not their geometry or their section list.
#: Fair's rarity and persistent-penalty selection changes which items each desk features and
#: their order (item ids in evidence/fair/fronts-diff.md), so cover and contents carry new
#: titles, page numbers and read-promises. Watching's two fronts do not move.
#: DK0468 Minutes (23 Nov) also moves all eight: quarter glyphs replace decimals and the
#: masthead spells the reading minutes from `edition.read` (printed words and widths only).
# DK0467 spine: a cover row's children share one baseline (`cover_air.spread` moves a whole
# band), so each front below a two-child row moves up by that row's share of the spare.
# Cause of each moved pin: front primitives at 8f0d2eeb vs this tree differ only in
# y_px/h_px (evidence/spine/front-diff-land-8f0d2eeb.json); no words, numbers or pages moved.
#: Merged tree (23 Nov): Stories7's DK0452 story grouping (one score per story, ALSO
#: members under the principal) AND Chrome4's page-frame removal (the Verge's menus and
#: rails leave facts, 3352b94f is a short entry) AND Truth's folio/desk/minute causes all
#: move the chosen features and the page numbers cover and contents print. Digests are
#: measured on the merged tree; the causes, per front, are: story grouping moves the
#: feature list; fullstory and live also lose the Verge lead; heavy and watching take
#: Truth's masthead/furniture changes only. Evidence: evidence/stories2/, evidence/chrome4/.
# Stories7 re-pin: all eight fronts move with DK0452 story grouping (one score per
# story, ALSO members under the principal). The cover and contents print the chosen
# feature list and its page numbers; front_diff.py against 117f7149 shows moved words
# and y/h fields (front-diff-stories7.json), not a geometry-only drift.
#: DK0472 Cover2 (23 Nov): the ledger owner prices every printed item's own words once,
#: so the masthead, footer and index figures change; `cover-head` gives the date and
#: minutes a measured 24 px gap; sections covers try the 56 px display step (42 px on
#: phone); contents desk lines print `desk.<id>.read` and More leaves the quiet line.
#: DK0471 Shapes7 (24 Nov) frames a plate at the picture's own aspect, moving the cover's
#: geometry where a plate prints. Cover3's re-pin below is measured on the union tree
#: (ec217d3e + Cover3) by evidence/rhythm4/probe_front_digest.py; the two causes are the
#: Cover3 union (Stories7 selection, printed minutes, dateline gap, display step, contents,
#: plate geometry, one-line extent) and Chrome5's folio gap (+12 px right, 12 px narrower,
#: the same words). No section list, page order or item selection changed in this rebase.
UNTOUCHED_FRONT = {
    # Causes, measured on THIS merged tree (More6 061966d0 + Cover3), probe
    # harness-local/agent-workflow/evidence/merge/probe_front_direction5.py, all eight
    # fronts. Two causes change the front primitives from the More6-only pins:
    #   - Cover3's cover anatomy (`cover:why`, a desk row per desk, a rank/list pair),
    #     Cover2's printed-minute owner and dateline/display steps, Stories7's grouping,
    #     Shapes7's plate geometry, Direction5's one caption, Chrome5's folio gap;
    #   - Cover3's one-line extent law: fullstory, live and watching have no spelled form
    #     that fits one a4 line, so their a4 masthead prints the numeral with the
    #     `cover.extent_numeral` reason (36 1/4, 39 1/2 and 2 1/2 MIN); heavy's spelled
    #     extent fits; the phone never prints the figure.
    # More6 restates the contents desk detail line (`· N in More` instead of the
    # unprinted rest) and adds More and colophon pages AFTER these two fronts. All
    # eight digests are re-measured once on the union tree, not from either branch.
    #
    # RE-PINNED by the token sheet (decision 74), 25 Nov, with the cause inline: the front
    # matter is now set from tokens.json — masthead 88/83 opsz96 (D1), contents head 40/40
    # (D3), the cover's display roles from their cells (D2/D4), the folio 11/11 .88 (D10),
    # and the phone's own cells and 22/346 grid (D11) — so every word and every measured box
    # on the two fronts moved. Re-measured with evidence/craft1/probe_front_digest.py on THIS
    # branch; no item selection, page order or section list changed. CRAFT2's plate change
    # re-captures again with its own cause.
    "fullstory-2026-11-16-desks/a4": "b4412c95539f1c76",  # + token sheet (D1, D3-D5, D8, D10, D11)
    "fullstory-2026-11-16-desks/phone": "9f8497f476a8954b",  # the same, phone cells
    # Merge5 final re-pins, both causes traced and measured on THIS tree:
    #   - AD cover3 auto-reject: a desk with 0 printed minutes drops the bare `· min`
    #     unit (flow.desks.detail);
    #   - OakNova's 24 Nov option A: More returns to the quiet line on the days whose
    #     rundown prints, so the refetched desk named More nowhere on p02.
    # fullstory and quiet have neither cause, so their digests are unchanged.
    "heavy-2026-11-14-desks/a4": "746726dfd0ce5eee",  # + token sheet
    "heavy-2026-11-14-desks/phone": "0045de2e26d7b945",  # the same, phone cells
    "live-2026-11-16-desks/a4": "18086f083121223e",  # + token sheet
    "live-2026-11-16-desks/phone": "ca0f123eb5726c7a",  # the same, phone cells
    "watching-2026-11-15-desks/a4": "2a5859f81d541744",  # + token sheet
    "watching-2026-11-15-desks/phone": "2afe66b14fe72f2e",  # the same, phone cells
}


@pytest.mark.skipif(not CORPUS.is_dir(), reason=_CORPUS_MARK)
def test_the_fold_leaves_every_multi_desk_front_byte_identical() -> None:
    """live, heavy, fullstory and watching keep cover + contents, byte for byte."""
    style = load_style()
    cuts = cuts_for(style)
    seen = {}
    for name, plan, pool in real_day_plans():
        if name not in {key.rsplit("/", 1)[0] for key in UNTOUCHED_FRONT}:
            continue
        assert not is_quiet_day(plan), name
        facts = {item.item_id: item for item in pool}
        for frame in style.frames:
            layout = choose_cover(plan, facts, None)
            assert quiet_block(style, layout, frame) is None, name
            composed = compose(
                style=style, plan=plan, facts=facts, cuts=cuts, frame_id=frame.frame_id
            )
            front = []
            for page in composed.pages:
                if page.role not in ("cover", "contents"):
                    break
                front.append(
                    {
                        "n": page.n,
                        "role": page.role,
                        "prims": [
                            (
                                prim.type,
                                prim.role,
                                prim.x_px,
                                prim.y_px,
                                prim.w_px,
                                prim.h_px,
                                tuple(line.text for line in prim.lines),
                            )
                            for prim in page.primitives
                        ],
                    }
                )
            seen[f"{name}/{frame.frame_id}"] = (
                hashlib.sha256(json.dumps(front, sort_keys=True).encode()).hexdigest()[:16],
                [one["role"] for one in front],
            )
    assert seen == {key: (value, ["cover", "contents"]) for key, value in UNTOUCHED_FRONT.items()}


def _sections_plan():
    """A desk paper: one lead and three picks, the lead not first in its desk's ids."""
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
            ("local", "Local", ["a3", "a4"]),
        )
    ]
    return plan.model_copy(update={"desks": desks})


def test_the_sections_cover_leads_with_one_display_story_then_ranked_picks() -> None:
    """The owner's hierarchy: a display lead, numbered row picks, then one quiet desk line.

    The live cover read as an inventory: masthead, summary, six same-weight desk-count lines,
    then numbered stories. This fails while the desk digests print as six same-weight rows.
    """
    plan = _sections_plan()
    facts = {key: facts_of(key) for key in ("a1", "a2", "a3", "a4")}
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "a4")
    refs = {"a1": 3, "a2": 7, "a3": 9, "a4": 11, "_contents": 2}
    page = cover_page(style, plan, facts, cuts_for(style), frame, refs=refs)
    texts = [
        (primitive, " ".join(line.text for line in primitive.lines))
        for primitive in page.primitives
        if primitive.type == "text"
    ]
    # A display lead: the plan's lead story, set at display weight, not a row.
    # Re-pinned by the token sheet (D2, PENDING:craft2): the sections plate sets its lead in
    # the sheet's `feature-title` (30 px) today; the 44 px `cover-lead` role is CRAFT2's
    # wiring. When the plate takes that role the floor rises with it, and
    # test_curated_tokens' PENDING_ROLES fails first if the role is wired without this.
    display = [
        (primitive, words)
        for primitive, words in texts
        if (primitive.size_px or 0) >= 30 and facts["a1"].title in words
    ]
    assert display, "the sections cover prints no display-weight lead"
    # Ranked picks at row weight: the numeral is now its OWN cell (owner decision 23 Nov),
    # so the number and the headline are two primitives of the same row, never one string.
    picks = [
        words
        for primitive, words in texts
        if primitive.group_id == "cover:list" and (primitive.size_px or 0) == 24
    ]
    ranks = [
        words
        for primitive, words in texts
        if primitive.group_id == "cover:rank" and words.isdigit()
    ]
    assert picks and ranks == ["2", "3", "4"], (picks, ranks)
    # The desks are now an OPENING INDEX: numbered rows with pages and minutes, not one
    # same-weight digest under the picks.
    index = [words for primitive, words in texts if primitive.group_id == "cover:index"]
    assert index and any("news" in words.lower() for words in index), index
    assert not any(
        words.startswith("Desks ") for _primitive, words in texts if isinstance(words, str)
    ), texts
    tall_desk = [
        words for primitive, words in texts if (primitive.size_px or 0) >= 24 and "News" in words
    ]
    assert tall_desk == [], tall_desk


def test_a_phone_sections_cover_demotes_the_lead_when_its_title_cannot_fit() -> None:
    """A narrow frame: the display lead gives way to the compact block, with a reason."""
    plan = _sections_plan()
    long_title = "A universal cross-site scripting hole " * 12
    facts = {key: facts_of(key) for key in ("a1", "a2", "a3", "a4")}
    facts["a1"] = facts["a1"].model_copy(update={"title": long_title})
    style = load_style()
    phone = next(one for one in style.frames if one.frame_id == "phone")
    page = cover_page(
        style,
        plan,
        facts,
        cuts_for(style),
        phone,
        refs={"a1": 3, "a2": 7, "a3": 9, "a4": 11, "_contents": 2},
    )
    assert page.finding is not None
    assert page.finding.code == "fit.cover_lead_cut", page.finding
    deepest = max(p.y_px + p.h_px for p in page.primitives if p.role != "folio")
    assert deepest <= phone.height_px - 30, deepest


def test_a_desk_starts_where_its_material_starts() -> None:
    """The contents' desk page is the min over its items, not its first item's page."""
    plan = _sections_plan()
    pages = {"a2": 7, "a1": 3, "a3": 9, "a4": 11}
    assert desk_pages(plan, pages) == {"news": 3, "local": 9}


def test_the_six_covers_draw_six_different_shapes() -> None:
    """A cover that drew the same blocks as another would not be a different cover."""
    shapes = {
        (one.lead_block, one.picture, one.list_rows, one.contents) for one in LAYOUTS.values()
    }
    assert len(shapes) == len(LAYOUTS) == 6


# --- the real days: which cover each one's own material chooses -------------------------

CORPUS_MARK = "the private corpus is not here"


@pytest.mark.skipif(not CORPUS.is_dir(), reason=CORPUS_MARK)
def test_every_real_day_gets_the_cover_its_shape_chooses() -> None:
    """The station's days, each read by the rule: the names are the answer, not a mock."""
    from app.curated.dev.review import _real_days

    chosen = {}
    for name, plan, pool in _real_days():
        chosen[name] = choose_cover(plan, {item.item_id: item for item in pool}).name
    assert len(chosen) >= 5, chosen
    assert len(set(chosen.values())) >= 2, f"every day got the same cover: {chosen}"


@pytest.mark.skipif(not CORPUS.is_dir(), reason=CORPUS_MARK)
def test_a_real_days_picture_lead_chooses_the_picture_cover() -> None:
    """A printable lead picture takes a picture cover; a refused one never takes a plate."""
    from app.curated.dev.review import _real_days
    from app.curated.facts.pictures import can_dominate

    picks = []
    refused = []
    for name, plan, pool in _real_days():
        facts = {item.item_id: item for item in pool}
        lead = facts.get(plan.lead or "")
        if lead is None or lead.picture is None:
            continue
        # The cover asks two facts of a lead's picture: it dominates and it paints. A large
        # picture the pipeline refused as a beacon earns the type cover, never a plate.
        printed = has_still(lead) and can_dominate(lead.picture)
        choice = choose_cover(plan, facts).name
        if printed:
            picks.append((name, choice))
        else:
            refused.append((name, choice))
    assert refused, "no corpus lead has a picture the cover refuses to print"
    assert all(choice != "picture-lead" for _day, choice in refused), refused
    assert all(
        name in ("picture-lead", "video-lead", "briefing", "sections") for _day, name in picks
    ), picks


# --- the screening still (OakNova's pixel-guard ruling, 03:15 UTC) -----------------------

#: A video still's own pixels: smaller than the cover's 646 px plate, so the form must not
#: blow it up (the AD rejected a 320 x 180 still drawn at 1008 px).
STILL_PX_W, STILL_PX_H = 320, 180


def _still_facts() -> dict[str, ItemFacts]:
    """A video lead whose own still states 320 x 180 pixels and whose own length is stated."""
    facts = facts_of("lead-1", kind="video", minutes=44)
    return {
        "lead-1": facts.model_copy(
            update={
                "picture": Picture(
                    kind="photograph",
                    url="https://images.example.com/still.jpg",
                    px_w=STILL_PX_W,
                    px_h=STILL_PX_H,
                    sharpness=0.6,
                    contrast=0.5,
                )
            }
        )
    }


def _render_cover_block(block_id: str) -> list[Any]:
    """One cover block, rendered on the video lead at the A4 frame's own measure."""
    from app.curated.flow.block_layout import render
    from app.curated.flow.blocks import BlockContext
    from app.curated.flow.pieces import item_words

    style = load_style()
    facts = _still_facts()["lead-1"]
    frame = next(one for one in style.frames if one.frame_id == "a4")
    return render(
        style,
        block_id,
        BlockContext(values=item_words(style, facts), item=facts),
        frame.content_px,
        cuts_for(style),
    )


def test_a_screening_still_never_draws_wider_than_its_own_pixels() -> None:
    """The pixel guard's form: a picture at most as wide as the pixels it has.

    An upscaled still is soft letterboxed mush on the reader's cover; the form states a
    ceiling of the picture's own `px_w`, so the plate draws 320 px and its own aspect holds
    (180 px tall), and a still with the pixels the plate wants still fills the plate.
    """
    from app.curated.flow.block_layout import render
    from app.curated.flow.blocks import BlockContext, picture_width
    from app.curated.flow.pieces import item_words
    from app.curated.styles import load_style as _style

    style = _style()
    facts = _still_facts()["lead-1"]
    block = style.blocks["cover-lead-video-still"]
    primitive = next(
        part for part in _parts(block.primitives) if getattr(part, "type", None) == "picture"
    )
    frame = next(one for one in style.frames if one.frame_id == "a4")
    drawn = picture_width(
        style, primitive, BlockContext(values=item_words(style, facts), item=facts),
        frame.content_px,
    )
    assert drawn == STILL_PX_W, f"the still's own {STILL_PX_W} px, not {drawn}"

    parts = [
        part
        for part in render(
            style,
            "cover-lead-video-still",
            BlockContext(values=item_words(style, facts), item=facts),
            frame.content_px,
            cuts_for(style),
        )
        if part.type == "picture"
    ]
    assert len(parts) == 1, "the form draws the still once"
    assert (parts[0].w_px, parts[0].height_px) == (STILL_PX_W, STILL_PX_H), "its own aspect holds"


def test_a_still_with_the_pixels_fills_the_plate() -> None:
    """The ceiling is the picture's, not the form's: a big still still fills the cover plate."""
    from app.curated.flow.blocks import picture_width
    from app.curated.styles import load_style as _style

    style = _style()
    facts = facts_of("lead-1", kind="video", minutes=44)
    big = facts.model_copy(
        update={
            "picture": Picture(
                kind="photograph",
                url="https://images.example.com/big.jpg",
                px_w=2400,
                px_h=1350,
                sharpness=0.8,
                contrast=0.6,
            )
        }
    )
    block = style.blocks["cover-lead-video-still"]
    primitive = next(
        part for part in _parts(block.primitives) if getattr(part, "type", None) == "picture"
    )
    frame = next(one for one in style.frames if one.frame_id == "a4")
    from app.curated.flow.blocks import BlockContext
    from app.curated.flow.pieces import item_words

    drawn = picture_width(
        style, primitive, BlockContext(values=item_words(style, big), item=big), frame.content_px
    )
    assert drawn == primitive.max_px, f"the plate's {primitive.max_px} px, not {drawn}"


def test_the_screening_still_form_states_the_still_and_its_running_time() -> None:
    """The form is data: a framed still at most its own pixels, and the video's own length."""
    style = load_style()
    block = style.blocks["cover-lead-video-still"]
    assert set(block.needs) >= {"picture", "title", "length"}, block.needs
    text = " ".join(
        part.text for part in _parts(block.primitives) if getattr(part, "text", None)
    )
    assert "{item.length}" in text, "the running time is the item's own stated length"
    drawn = _render_cover_block("cover-lead-video-still")
    printed = " ".join(line.text for part in drawn for line in getattr(part, "lines", []))
    assert "44 min" in printed, printed


def _parts(primitives: list[Primitive]) -> list[Primitive]:
    """Every primitive of a block, flattened: a form states parts inside stacks and rows."""
    flat: list[Primitive] = []
    for primitive in primitives:
        flat.append(primitive)
        flat.extend(_parts(primitive.children))
    return flat
