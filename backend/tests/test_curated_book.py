"""The book: the edition as one page plan, cover to end panel (plan step 2).

`pour.py` decides where a section's lines go; this file decides what stands around them —
the cover, the contents, the room kept for the end panel, and the back cover it takes when
the edition's last page cannot hold it (page kit §7.6). The seven editions' page-by-page
oracle is `test_curated_parity.py`; these tests pin the book's own rules on one edition.
"""

from __future__ import annotations

from functools import cache
from typing import Any

import pytest

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import PagePlan, PrimitiveRole
from app.curated.critic.reading import printed as prints_on
from app.curated.flow import compose
from app.curated.flow.furniture.head import inset
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut
from tests.curated_fixture import EDITIONS, load_editions, load_facts

#: The edition this file reads: five features, so it has a contents page and a back cover.
EDITION = "reading"


@cache
def style() -> Any:
    return load_style()


@cache
def frame() -> Any:
    return next(f for f in style().frames if f.frame_id == "a4")


@cache
def cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in style().fonts.values()}


@cache
def plan() -> PagePlan:
    edition = next(e for e in load_editions() if e.edition_id == EDITIONS[EDITION])
    return compose(style=style(), plan=edition, facts=load_facts(), frame_id="a4")


def bottom() -> int:
    """The foot of the flow, where a page's content may end."""
    return frame().height_px - frame().margin_bottom_px


def test_a_rundown_edition_composes_a_cover_and_its_rundown_pages() -> None:
    """§8.0: a cover and every item as a rundown row - no lead, no contents, no feature.

    The owner's decision of 16 November: a day with nothing to feature still prints. The book
    draws the cover at page 1, skips the contents (there are no features), and pours the
    rundown from page 2; every row names its item and every item prints once. The fixture
    states one such plan (`days-quiet-rundown`), so this is a ten-second check: no corpus, no
    hand-built plan.
    """
    plan_ed = next(e for e in load_editions() if e.edition_id.endswith("-rundown"))
    assert plan_ed.kind == "rundown" and plan_ed.lead is None and plan_ed.features == []
    composed = compose(style=style(), plan=plan_ed, facts=load_facts(), frame_id="a4")
    roles = [(page.n, page.role) for page in composed.pages]
    assert roles[0] == (1, "cover"), "the cover is the first page"
    assert all(role != "contents" for _n, role in roles), "no features, so no contents page"
    printed = {item for page in composed.pages for item in (*page.feats, *page.rids)}
    expected = {item for group in plan_ed.rundown for item in group.item_ids}
    assert printed == expected, "every item prints once as a rundown row"
    assert [page for page in composed.pages if page.role == "body"], "the rundown has pages"
    assert plan_ed.extent.read or plan_ed.extent.watch or plan_ed.extent.listen, (
        "the fixture states the edition's own minutes (§8.0)"
    )


def test_the_phone_sets_each_role_from_its_own_cell() -> None:
    """§12, re-pinned by the token sheet: a phone is not a scaled A4, it is its own column.

    The old law was one factor per family (93 % text, 75 % display), and every phone drift
    came from it (D1, D8, D9, D10). The sheet now states a cell per role per device, and the
    frame carries it, so this test asks the renderer for a title and a body line on each
    frame and compares them with the SHEET's own cells: no factor, no rounding, no default.
    """
    from app.curated.contracts.tokens import TokenSheet
    from app.curated.flow.block_parts import BlockContext
    from app.curated.flow.measure.block_layout import render
    from app.curated.flow.column_items import body_items, item_words

    edition = next(e for e in load_editions() if e.edition_id == EDITIONS["reading"])
    item = load_facts()[_lead_id(edition)]
    base = style()
    sheet = TokenSheet.load()
    passes = [
        (frame, sheet.cell("lead-title", frame.frame_id), sheet.cell("body", frame.frame_id))
        for frame in base.frames
    ]
    for frame, title_cell, body_cell in passes:
        cuts = {font.metrics_id: load_cut(font.metrics_id) for font in base.fonts.values()}
        parts = render(
            base,
            "lead-head",
            BlockContext(values=item_words(base, item), item=item, type_scale=frame.type_scale),
            frame.content_px,
            cuts,
        )
        title = next(part for part in parts if part.role == "title")
        assert title.size_px == title_cell.size_px, (frame.frame_id, title.size_px)
        lines = body_items(base, item, cuts, frame.content_px, frame.type_scale)
        line = next(one for one in lines if one.kind == "line")
        drawn = (line.size_px, line.line_px)
        assert drawn == (body_cell.size_px, body_cell.line_px), frame.frame_id


def test_the_cover_lists_the_other_features_with_the_page_they_print_on() -> None:
    """§5: the cover names the other features with the page each one starts on.

    A cover with a 3:2 picture cannot hold every feature inside the frame's content box: the
    mockup's own page is `data-inset="56 74 30 74"` (1037 px), and the cover prints no
    running head, while paper.json's a4 frame is 136 + 75 = 912. Lane B therefore lists what
    fits and records the cut as `Page.finding` (`fit.cover_list_cut`); this test asks for the
    prefix and the record, and `test_curated_furniture` owns the finding itself.
    """
    edition = next(e for e in load_editions() if e.edition_id == EDITIONS[EDITION])
    cover = plan().pages[0]
    assert cover.role == "cover" and cover.n == 1
    printed = {
        primitive.item_id
        for primitive in cover.primitives
        if primitive.item_id is not None and primitive.note_n is None
    }
    others = [feature.item_id for feature in edition.features[1:]]
    listed = [item_id for item_id in others if item_id in printed]
    assert listed == others[: len(listed)], "the cover skips a feature"
    assert listed, "the cover lists no other feature"
    if len(listed) < len(others):
        assert cover.finding is not None, "a cut list must say why (Page.finding)"
        assert cover.finding.params["listed"] == len(listed)
    assert edition.lead not in others


def test_the_contents_names_every_feature_with_its_page() -> None:
    """§5: the contents lists the features in reading order; the reader can turn to them."""
    edition = next(e for e in load_editions() if e.edition_id == EDITIONS[EDITION])
    contents = plan().pages[1]
    assert contents.role == "contents" and contents.n == 2
    printed = {
        primitive.item_id
        for primitive in contents.primitives
        if primitive.item_id is not None and primitive.note_n is None
    }
    assert {feature.item_id for feature in edition.features} <= printed


@pytest.mark.parametrize("edition", sorted(EDITIONS))
def test_a_printed_page_number_is_the_page_the_item_prints_on(edition: str) -> None:
    """The cover and the contents print these numbers for a reader (`check.mjs`'s refs row).

    A page reference is measured off the finished body, never off the page the section
    starts on: the rundown often runs onto a further page, and a number a reader cannot turn
    to is the one wrong thing a contents page can do.
    """
    plan_ed = next(e for e in load_editions() if e.edition_id == EDITIONS[edition])
    made = compose(style=style(), plan=plan_ed, facts=load_facts(), frame_id="a4")
    # The engine's own definition of "the page an item prints on" (critic.reading.printed):
    # a feature opener page carries the feature in `page.feats` with its head and no body, so
    # a scan of primitives alone would name the body page and disagree with the contents.
    where = {item: mark.page for item, mark in prints_on(made).items()}
    wrong = [
        (page.n, item_id, printed, where.get(item_id))
        for page in made.pages
        for item_id, printed in page.refs.items()
        if item_id in where and where[item_id] != printed
    ]
    assert not wrong, f"{edition}: (on page, item, printed, prints on) {wrong[:4]}"


def test_the_end_panel_closes_the_last_page() -> None:
    """§7.6: the panel ends the body, on its last page or on a stock back cover.

    Decision 33 re-pins this by the panel's fit record: the colophon follows as the
    edition's last page, so a page index no longer names the closing page.
    """
    page = next(page for page in reversed(plan().pages) if _has_panel(page))
    if page.section == "end":
        assert page.stock is True, "a back cover is on the stock colour"


def test_the_panel_never_stands_in_less_room_than_it_needs() -> None:
    """§7.6: the room the panel is given is enough for the panel it chose.

    A form taller than the room it stands in would print past the foot of the page, which is
    the one thing a panel may never do: the smallest form and then the back cover are the ways
    out, and the record says which was taken.
    """
    page = next(page for page in reversed(plan().pages) if _panel_records(page))
    for record in _panel_records(page):
        assert record.params["panel_px"] <= record.params["room_px"], record


def _panel_records(page: Any) -> list[Any]:
    """The page's end-panel fit records, which say the room, the form and the panel's height."""
    return [record for record in page.fit if record.code.startswith("fit.end_panel")]


def _has_panel(page: Any) -> bool:
    return bool(_panel(page))


def _panel(page: Any) -> list[Any]:
    """The primitives the end panel prints: its computed number lines carry a group."""
    return [p for p in page.primitives if (p.group_id or "").startswith("numbers:")]


#: The content box a page stands in, by what kind of page it is (page kit §2, §7.7).
ROLE = {"cover": "cover", "contents": "contents", "back-cover": "back-cover"}


def role_of(page: Any) -> str:
    """Which content box this page stands in: a body page's flow, or a page with no head."""
    return ROLE.get(page.role, "body")


def test_the_lead_s_notes_sit_beside_its_picture_in_a_rail() -> None:
    """§7.2, §5 opener, "beside the picture": the lead's notes stand to the right of its art.

    `flow.js`'s `leadHead`: `.lead-row{display:flex;gap:34px}`, the picture at its aspect's
    width and the notes in what is left, stacked 12 apart. The opener prints a picture only
    when the spread has one to give it (the cover shows the lead's own, §8.0), so this test
    hands the head a picture and asks where the rail stands: directly beside it.
    """
    from app.curated.flow.leadhead import lead_head
    from app.curated.flow.column_items import item_words
    from app.curated.flow.edition_sections import Note

    edition = next(e for e in load_editions() if e.edition_id == EDITIONS[EDITION])
    item = load_facts()[_lead_id(edition)]
    notes = [
        Note(n=1, item_id=item.item_id, sentence="because you like it", control="your favourites"),
        Note(n=2, item_id=item.item_id, sentence="and it is new", control="catch up or read"),
    ]
    parts, railed = lead_head(
        style(),
        cuts(),
        item,
        notes,
        block_name="lead-head",
        values=item_words(style(), item),
        width_px=frame().content_px,
        gutter_px=frame().gutter_px,
        scale=0.0,
    )
    picture = next(part for part in parts if part.type == "picture")
    assert railed, "notes beside a picture make a rail"
    note_parts = [part for part in parts if part.note_n is not None]
    assert note_parts
    assert min(part.x_px for part in note_parts) == picture.x_px + picture.w_px + frame().gutter_px
    assert min(part.y_px for part in note_parts) < picture.y_px + picture.height_px, (
        "beside it, not under it"
    )


def test_a_body_page_prints_its_running_head_and_every_page_its_folio() -> None:
    """§2: the head names the page's section over a rule; the folio names the paper and page.

    Both stand in the frame's margins - the head in the 51 px band above the flow, the folio
    34 px above the foot - so they print no item, name no block and move no page's flow. The
    cover prints the folio and no head, because the masthead is its head (page kit §5).
    """
    composed = plan()
    for page in composed.pages:
        foot = [p for p in page.primitives if p.role == "folio"]
        assert foot, f"page {page.n} prints no folio"
        assert str(page.n) in " ".join(line.text for p in foot for line in p.lines)
        assert all(p.item_id is None for p in foot), "the folio prints no item"
        band = [p for p in page.primitives if p.role == "label" and p.y_px < frame().margin_top_px]
        if page.role in ("cover", "colophon"):
            # Decision 33: the colophon is the paper's last page and draws its own head.
            assert not band, f"the {page.role}'s own head is in its body"
            continue
        assert band, f"page {page.n} prints no running head"
        assert all(p.item_id is None for p in band), "the head prints no item"
        rule = next(
            p for p in page.primitives if p.type == "rule" and p.y_px < frame().margin_top_px
        )
        assert rule.y_px + rule.h_px + 15 == frame().margin_top_px, "the flow starts under it"


def test_the_running_head_names_the_pages_section() -> None:
    """§2: a page names the section of the first thing it prints, and nothing else.

    The owner's rule of 16 November (print a fact once) took the length out of the head: the
    credit line under it already prints it. A page that starts the rundown names `The rundown`.
    """
    composed = plan()
    page = next(p for p in composed.pages if p.role == "body" and p.feats)
    words = [
        line.text
        for p in page.primitives
        if p.role == "label" and p.y_px < frame().margin_top_px
        for line in p.lines
    ]
    assert len(words) == 1, words
    assert words[0], "the head names a section"
    assert "min read" not in words[0] and "min to" not in words[0], words


def test_the_back_cover_is_a_page_with_no_running_head_of_its_own() -> None:
    """§7.6-7.7: the panel on a page of its own is the cover's twin: role `back-cover`.

    Its content box is the cover's (56..1093), not the flow's, so the critic judges it by
    the box the page really uses (page kit §9 reads `data-inset`, not the margins).
    """
    # A day of briefs leaves the last body page too full for the panel, which is the case
    # the real corpus reaches (`nopictures-2026-11-13`, `live-2026-11-16-desks`): the pour
    # reserves the panel's least room, and a page of small rows spends it. Build that case
    # here instead of relying on a fixture day's fit.
    from app.curated.contracts.body_cut import HOUSE_RULE
    from app.curated.editor import make_plan
    from tests.curated_editor_fixtures import edition
    from tests.curated_editor_fixtures import facts as make_facts

    briefs = [make_facts(f"back{index}", minutes=1, words=40) for index in range(14)]
    plan = make_plan(edition(*briefs), cut_rule=HOUSE_RULE)
    composed = compose(
        style=style(),
        plan=plan,
        facts={item.item_id: item for item in briefs},
        frame_id="a4",
    )
    back = next((p for p in composed.pages if p.section == "end"), None)
    assert back is not None, "a day ends with the panel on a page of its own"
    assert back.role == "back-cover"
    assert back.stock
    assert inset(style(), frame(), back.role).bottom_px > bottom()
    band = [p for p in back.primitives if p.role == "label" and p.y_px < frame().margin_top_px]
    assert not band, "the back cover prints no running head"


@pytest.mark.parametrize("edition", sorted(EDITIONS))
def test_every_edition_ends_inside_its_page(edition: str) -> None:
    """Nothing a page prints leaves the box its role gives it: the flow, or the whole page.

    A page that prints no running head — the cover, the back cover — may use the page's own
    inset, 56 px from the top and 30 px from the foot; every other page lives in the flow.
    """
    plan_ed = next(e for e in load_editions() if e.edition_id == EDITIONS[edition])
    composed = compose(style=style(), plan=plan_ed, facts=load_facts(), frame_id="a4")
    past: list[tuple[int, str, int]] = []
    for page in composed.pages:
        if page.finding is not None:
            continue
        box = inset(style(), frame(), role_of(page))
        # The running head and the folio stand in the frame's margins, not in the content
        # box: a body page's head sits in the band above the flow and its folio 34 px above
        # the foot, which is why the body's own inset leaves 104 px there. What this test
        # judges is the content: what the page prints inside its box.
        content = [
            p
            for p in page.primitives
            if p.role != "folio" and (page.role != "body" or p.y_px >= frame().margin_top_px)
        ]
        deepest = max((p.y_px + p.h_px for p in content), default=0)
        if deepest > box.bottom_px:
            past.append((page.n, role_of(page), deepest))
    assert not past, f"{edition}: (page, role, deepest) past its box: {past}"


def _lead_id(edition: EditorialPlan) -> str:
    """The fixture edition's lead: a rundown edition is the one kind that has none (§8.0)."""
    lead = edition.lead
    assert lead is not None, "a fixture edition that prints a cover names its lead"
    return lead


def _numbers(
    composed: PagePlan,
) -> dict[tuple[str, PrimitiveRole], tuple[float | None, float | None]]:
    """The end panel's computed lines: group and role, and the size and line they draw at."""
    return {
        (primitive.group_id or "", primitive.role): (primitive.size_px, primitive.line_px)
        for page in composed.pages
        for primitive in page.primitives
        if (primitive.group_id or "").startswith("numbers:") and primitive.type == "text"
    }


def test_the_end_panel_s_numbers_are_the_phone_s_own_cells() -> None:
    """§8.0, re-pinned by the token sheet: the panel's numbers are set in the frame it closes.

    The furniture draws the numbers in the frame it closes with, so a phone's panel is set in
    the sheet's phone cells, not at a factor of A4. The owner's numbers must reach the page the
    reader ends on and not stop at the body (DK0373b's band rewrite dropped them once, and a
    composer that draws the panel at the content width cannot know which frame it is in).
    """
    from app.curated.contracts.tokens import TokenSheet

    edition = next(e for e in load_editions() if e.edition_id == EDITIONS[EDITION])
    a4 = _numbers(compose(style=style(), plan=edition, facts=load_facts(), frame_id="a4"))
    phone = _numbers(compose(style=style(), plan=edition, facts=load_facts(), frame_id="phone"))
    assert a4, "the edition closes with an end panel's numbers"
    assert a4.keys() == phone.keys(), "the same lines, in both frames"
    sheet = TokenSheet.load()
    panel_roles = {"label": "numbers-label", "body": "numbers-value", "row": "numbers-value"}
    wrong = {
        key: (sheet.cell(panel_roles.get(role, "numbers-value"), "phone").size_px, phone[key])
        for key, (sizes, _lines) in phone.items()
        for role in [key[1]]
        if sizes != sheet.cell(panel_roles.get(role, "numbers-value"), "phone").size_px
    }
    assert not wrong, f"the phone's numbers are the sheet's phone cells: {wrong}"


def test_an_unreconcilable_folio_raises_in_dev_and_is_a_finding_in_the_nightly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-0117: an edition invariant is checked once, last, and never costs the reader his paper.

    The redraw makes a bad number good, so the one way to reach the guard is a folio that comes
    back wrong anyway — a later pass, or a frame whose band cannot hold the number. This stubs
    the folio drawer to print `n + 1`: under tests and dev that raises (a contradiction is a
    bug); with `strict=False` — the 05:30 nightly — it states `edition.folio_mismatch` and the
    paper still prints.
    """
    from app.curated.flow import folios
    from app.curated.flow.placement_errors import FlowError

    composed = plan()
    drawn = folios.folio

    def wrong(style: Any, plan: Any, frame: Any, n: int, **kwargs: Any) -> Any:
        return drawn(style, plan, frame, n + 1, **kwargs)

    monkeypatch.setattr(folios, "folio", wrong)
    # A page whose stamp disagrees with its place is what the pass is for; the stub above then
    # makes the redraw disagree too, so the guard (not the redraw) is what the test reaches.
    page = next(one for one in composed.pages if one.role == "body")
    stamped = [
        part
        for part in page.primitives
        if part.role == "folio" and any(line.text.strip().isdigit() for line in part.lines or ())
    ]
    assert stamped, "the composed body page prints a folio number"
    wrong_number = stamped[0].model_copy(
        update={
            "lines": [
                line.model_copy(update={"text": "99"}) if line.text.strip().isdigit() else line
                for line in stamped[0].lines
            ]
        }
    )
    composed = composed.model_copy(
        update={
            "pages": [
                one.model_copy(
                    update={
                        "primitives": [
                            wrong_number if part is stamped[0] else part for part in one.primitives
                        ]
                    }
                )
                if one is page
                else one
                for one in composed.pages
            ]
        }
    )
    editorial = next(e for e in load_editions() if e.edition_id == EDITIONS[EDITION])

    with pytest.raises(FlowError) as raised:
        folios.refolio(composed, plan=editorial, style=style(), frame=frame(), cuts=cuts())
    assert "prints the folio" in str(raised.value)

    tolerated = folios.refolio(
        composed, plan=editorial, style=style(), frame=frame(), cuts=cuts(), strict=False
    )
    codes = [reason.code for reason in tolerated.findings]
    assert "edition.folio_mismatch" in codes, codes
    mismatch = next(r for r in tolerated.findings if r.code == "edition.folio_mismatch")
    assert mismatch.kind == "layout" and {"page", "printed", "n"} <= set(mismatch.params)


def test_a_page_moved_after_its_folio_was_drawn_keeps_one_number() -> None:
    """A page furnished before a later pass moved it is redrawn to its own number, once.

    The back cover of the anime-look fixture was page 3 when its folio was drawn and page 4
    after a desk's pages landed: the redraw read the stale `3` as the page's *label* and printed
    `4` beside it, so the guard saw two numbers on a page that states one ("page 4 prints the
    folio 4", 1 Dec 2026). A numeral is never a label; only `refolio` owns the number.
    """
    from app.curated.flow import folios

    composed = plan()
    page = next(one for one in composed.pages if one.role == "body")
    moved = page.model_copy(update={"n": page.n + 1})
    composed = composed.model_copy(
        update={"pages": [moved if one is page else one for one in composed.pages]}
    )
    editorial = next(e for e in load_editions() if e.edition_id == EDITIONS[EDITION])

    redrawn = folios.refolio(composed, plan=editorial, style=style(), frame=frame(), cuts=cuts())
    after = next(one for one in redrawn.pages if one.n == moved.n)
    words = [
        " ".join(line.text for line in part.lines).strip()
        for part in after.primitives
        if part.role == "folio" and part.type == "text"
    ]
    assert [word for word in words if word.isdigit()] == [str(moved.n)], words
