"""A plan with desks composes: each desk once, in order, and every item printed once.

The owner's decision of 16 November (plan §8.0): the paper prints its desks in the reader's
order, a desk never moves because the day is busy, and a desk with nothing new takes one
contents line and no page. These tests read the composed page plan, not the sections alone, so
a red says what a reader would see.

Slow, measured 30 November: each test composes a captured day's desks from scratch rather than
reading the station's cached bundles, and one file costs over 420 s at 1.8 GB with the compose
cache warm (memguard killed it). It runs under `make verify-full` until its fixtures read the
cache (`real_cache.build_real_bundles`), which is the shared road every other reader takes.
"""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from dataclasses import replace

import pytest

from app.curated.contracts.editorial import EditorialPlan, RundownMore
from app.curated.contracts.facts import ItemFacts
from app.curated.critic import check
from app.curated.critic.rules.membership import once
from app.curated.critic.rules.rule_finding import Context
from app.curated.flow import compose
from app.curated.flow.book import cuts_for
from app.curated.flow.desk_format import detail, more
from app.curated.flow.edition_sections import build
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit
from tests.test_curated_editor import edition, facts

pytestmark = pytest.mark.slow

STYLE = load_style()
CUTS = cuts_for(STYLE)

type CapturedDays = tuple[tuple[str, EditorialPlan, dict[str, ItemFacts]], ...]


def _desk_plan(*pool):
    """An explicit desk mapping for a hand-made pool, as the editor builds it."""
    return edit(replace(edition(*pool), source_desks={}))


def texts_of(page) -> list[str]:
    """Every text one page prints, one string a text primitive."""
    return [
        " ".join(line.text for line in primitive.lines)
        for primitive in page.primitives
        if primitive.type == "text" and primitive.lines
    ]


def _texts(composed) -> list[str]:
    """Every text a page of the edition prints, one string a text primitive."""
    return [text for page in composed.pages for text in texts_of(page)]


def _pool():
    return [
        facts("short", minutes=4),
        facts("long", minutes=15),
        facts("video", kind="video", picture=True),
    ]


def test_a_desk_plan_opens_each_section_once_at_the_top_of_its_first_page() -> None:
    pool = _pool()
    plan = _desk_plan(*pool)
    by_id = {item.item_id: item for item in pool}
    composed = compose(style=STYLE, plan=plan, facts=by_id)
    texts = _texts(composed)
    assert not [text for text in texts if text.startswith("Desk ")]
    openers = {
        group.split(":", 1)[1]
        for page in composed.pages
        for primitive in page.primitives
        if (group := primitive.group_id or "").startswith("desk:")
    }
    # A desk that prints a page composition (feature, wall, room) wears that form's letterhead,
    # not a desk opener (`flow/desk_forms.py`), so its page states no `desk:` group.
    formed = {
        page.desk
        for page in composed.pages
        if any(
            (primitive.group_id or "").startswith(("feature:", "wall:", "room:", "plate:"))
            for primitive in page.primitives
        )
    }
    assert openers == {desk.desk_id for desk in plan.desks if desk.item_ids} - formed
    for desk in plan.desks:
        if not desk.item_ids or desk.desk_id in formed:
            continue
        page = next(
            page
            for page in composed.pages
            if any(
                (primitive.group_id or "").startswith(f"desk:{desk.desk_id}")
                for primitive in page.primitives
            )
        )
        printed = texts_of(page)
        # §15 rule 1: the section opens on a line at the top of its page, beside the running
        # head. The name prints once, in the head; the line carries today's count and the
        # minutes (DK0411: the page printed "Long reads" twice, 137 px apart). A page a short
        # department shares keeps the running head of the section that started it (§15 rule 2).
        # ADR-0088 a10 §1: the desk head prints the remainder from its ledger, even zero.
        # The settled paper ledger prices the line the reader sees (amendment 13 §5).
        # The pre-compose plan ledger can print a different quarter figure.
        line = detail(
            STYLE,
            desk,
            len(desk.item_ids),
            facts=by_id,
            ids=desk.item_ids,
            ledger=composed.ledger,
        )
        assert str(line) in printed, printed[:4]
        assert sum(text.count(desk.name) for text in printed) <= 1, printed[:4]
        # No divider page: the section's own items stand on the page its opener opens. A
        # department printed in rows carries its cells on the primitives, not in `rids`.
        assert page.rids or page.feats or len(page.primitives) > 4, desk.name


def test_every_item_prints_once_and_no_item_is_foreign() -> None:
    pool = _pool()
    plan = _desk_plan(*pool)
    by_id = {item.item_id: item for item in pool}
    composed = compose(style=STYLE, plan=plan, facts=by_id)
    assert not once(Context.of(composed, plan, by_id, STYLE)), "no item lost or printed twice"


def test_no_section_crosses_a_desk_boundary() -> None:
    pool = _pool()
    plan = _desk_plan(*pool)
    by_id = {item.item_id: item for item in pool}
    sections = build(
        STYLE,
        plan,
        by_id,
        CUTS,
        frame_width=STYLE.frames[0].content_px,
        column_width=STYLE.frames[0].columns_px[0],
    )
    order: list[str] = []
    for section in sections:
        assert section.desk_id is not None, section.name
        if not order or order[-1] != section.desk_id:
            order.append(section.desk_id)
    assert len(order) == len(set(order)), f"a desk printed twice: {order}"
    expected = [desk.desk_id for desk in plan.desks if desk.item_ids]
    assert order == expected


def test_an_empty_desk_takes_one_contents_line_and_no_page() -> None:
    pool = _pool()
    plan = _desk_plan(*pool)
    empty = [desk for desk in plan.desks if not desk.item_ids]
    assert empty, "the hand-made pool leaves a desk empty"
    by_id = {item.item_id: item for item in pool}
    composed = compose(style=STYLE, plan=plan, facts=by_id)
    texts = _texts(composed)
    # §14.7 (owner, 18 November; pinned by test_curated_contents_desks): the contents
    # indexes the active day — an empty desk prints no row and no page, and the quiet
    # desks share one line built from their `no_new_items` reasons. A desk the style
    # mutes when quiet (`mute_when_quiet` in desks.json) is not named even there.
    contents = [
        text for page in composed.pages if page.role == "contents" for text in texts_of(page)
    ]
    muted = {row.id for row in STYLE.desks if row.mute_when_quiet}
    for desk in empty:
        number = [one.desk_id for one in plan.desks].index(desk.desk_id) + 1
        assert not [text for text in texts if text.startswith(f"Desk {number} · ")], desk.name
        assert not [page for page in composed.pages if page.desk == desk.desk_id], desk.name
        if desk.desk_id in muted:
            assert not any(desk.name in text for text in contents), desk.name
        else:
            assert any(desk.name in text for text in contents), f"{desk.name} keeps its line"
    quiet = [text for text in contents if "quiet today" in text.lower()]
    assert len(quiet) <= 1, "the quiet desks share one line, or none when full"


def test_a_plan_without_desks_builds_the_legacy_sections() -> None:
    pool = _pool()
    plan = edit(edition(*pool))
    assert plan.desks == []
    by_id = {item.item_id: item for item in pool}
    sections = build(
        STYLE,
        plan,
        by_id,
        CUTS,
        frame_width=STYLE.frames[0].content_px,
        column_width=STYLE.frames[0].columns_px[0],
    )
    assert sections and all(section.desk_id is None for section in sections)


@pytest.fixture(scope="module")
def captured_days() -> Callable[[], CapturedDays]:
    """The captured days, composed once; every reader takes its own copy."""
    from app.curated.probes import review

    if not review.CORPUS.is_dir() and not review.REFETCHED.is_dir():
        pytest.skip("the private corpus is not available")
    snapshot: CapturedDays = tuple(
        (name, plan, {item.item_id: item for item in pool})
        for name, plan, pool in review.real_day_plans()
    )

    def read() -> CapturedDays:
        return deepcopy(snapshot)

    return read


def test_each_captured_days_reader_gets_its_own_copy(
    captured_days: Callable[[], CapturedDays],
) -> None:
    """A reader that edits its facts cannot reach a peer or the composed snapshot."""
    first = captured_days()
    second = captured_days()
    assert first == second, "both readers start from the same composed day"
    first[0][2].clear()
    assert second[0][2], "an edit to one reader's facts reached another"
    assert captured_days()[0][2], "an edit reached the composed snapshot"


def _desk_sections(plan, facts, frame):
    return build(
        STYLE,
        plan,
        facts,
        CUTS,
        frame_width=frame.content_px,
        column_width=frame.columns_px[0],
    )


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_a_captured_days_desks_print_in_order_and_every_item_once(
    frame_id: str, captured_days: Callable[[], CapturedDays]
) -> None:
    frame = next(one for one in STYLE.frames if one.frame_id == frame_id)
    failures: list[str] = []
    for name, plan, day_facts in captured_days():
        if not plan.desks:
            continue
        composed = compose(style=STYLE, plan=plan, facts=day_facts, frame_id=frame_id)
        for row in once(Context.of(composed, plan, day_facts, STYLE)):
            failures.append(f"{name}/{frame_id}: {row.code} {row.params}")
        sections = _desk_sections(plan, day_facts, frame)
        order: list[str] = []
        for section in sections:
            if section.desk_id is None:
                failures.append(f"{name}/{frame_id}: `{section.name}` belongs to no desk")
            elif not order or order[-1] != section.desk_id:
                order.append(section.desk_id)
        expected = [desk.desk_id for desk in plan.desks if desk.item_ids]
        if order != expected:
            failures.append(f"{name}/{frame_id}: desks ran {order}, the plan gives {expected}")
    assert not failures, failures


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_a_desk_paper_does_not_print_more_than_its_sitting(
    frame_id: str, captured_days: Callable[[], CapturedDays]
) -> None:
    days = {name: (plan, day_facts) for name, plan, day_facts in captured_days()}
    failures: list[str] = []
    for name, (plan, day_facts) in days.items():
        if "-desks" not in name:
            continue
        legacy_name = name.replace("-desks", "").replace("-refetched", "")
        legacy = days.get(legacy_name)
        if legacy is None:
            continue
        if plan.extent.read + plan.extent.watch + plan.extent.listen == 0:
            # The desk editor states a zero extent for a rundown edition (out of this lane:
            # `editor/desk_plan.py`), so there is no sitting to compare against until it does.
            continue
        composed = compose(style=STYLE, plan=plan, facts=day_facts, frame_id=frame_id)
        before = compose(style=STYLE, plan=legacy[0], facts=legacy[1], frame_id=frame_id)
        was = [row.code for row in check(before, legacy[0], legacy[1], STYLE)].count(
            "length.over_sitting"
        )
        now = [row.code for row in check(composed, plan, day_facts, STYLE)].count(
            "length.over_sitting"
        )
        if now > was:
            failures.append(f"{name}/{frame_id}: {now} editions over the sitting, was {was}")
    assert not failures, failures


def test_a_desk_prints_no_tail_line_and_the_end_panel_names_the_rest() -> None:
    """The owner's 17 November look (`shots3/r3-7.png`): six `YouTube X …, 15 more` rows led a
    page and six `source …, N more` rows filled 330 px of a spread. The owner then ruled (1 Dec)
    that a desk page prints its own items only: `more()` states no tail, and the end panel still
    prints every source, so nothing is lost from the paper."""
    pool = _pool()
    plan = _desk_plan(*pool)
    desk = next(one for one in plan.desks if one.item_ids)
    # The facts now name the source: a source line prints only when a fact states a name.
    extra = [
        facts(f"tail-{index}", minutes=1).model_copy(
            update={
                "source_id": f"src{index}",
                "source_name": f"Source {index}",
                "source_name_kind": "stated",
            }
        )
        for index in range(4)
    ]
    entries = [
        RundownMore(
            source_id=f"src{index}",
            source_name=f"label-{index}",
            desk_id=desk.desk_id,
            count=count,
            item_ids=[extra[index].item_id],
        )
        for index, count in enumerate((15, 2, 12, 3))
    ]
    plan = plan.model_copy(update={"rundown_more": entries})
    by_id = {item.item_id: item for item in [*pool, *extra]}
    tail = more(STYLE, plan, desk, by_id, width=520, cuts=CUTS)
    assert tail == [], "a desk page prints its own items only; the end panel names the sources"


def test_a_desks_tail_line_does_not_open_a_page_of_its_own() -> None:
    """One `source, N more` row is not a page: the live day's a4 p11 stood at fill 0.09.

    A desk prints no tail line at all (`flow/desk_format.py::more`), so no page can stand on one:
    the end panel names every source.
    """
    pool = _pool()
    plan = _desk_plan(*pool)
    desk = next(one for one in plan.desks if one.item_ids)
    plan = plan.model_copy(
        update={
            "rundown_more": [
                RundownMore(
                    source_id="src",
                    source_name="label",
                    desk_id=desk.desk_id,
                    count=15,
                    item_ids=[pool[0].item_id],
                )
            ]
        }
    )
    by_id = {item.item_id: item for item in pool}
    # The facts now name the source: a source line prints only when a fact states a name.
    named = by_id[pool[0].item_id]
    by_id[pool[0].item_id] = named.model_copy(
        update={"source_id": "src", "source_name": "Source", "source_name_kind": "stated"}
    )
    composed = compose(style=STYLE, plan=plan, facts=by_id)
    for page in composed.pages:
        texts = texts_of(page)
        tail = [text for text in texts if text.endswith("more")]
        assert not (tail and len(texts) == 1), f"page {page.n} prints the tail alone"
