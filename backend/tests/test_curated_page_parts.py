"""Section page parts: data alone prints a style part on any section's own pages.

The mechanism is `DeskRecord.page_parts` (`contracts/page_parts.py`, `flow/desk_parts.py`):
a section row declares boxes of style primitives; each part binds to the page's items whose
facts resolve its slots. The proofs here are the composition law's two proofs plus the
extensible cases: data only changes the paper, a second desk/source and dynamic custom
section/subsection ids use it with data alone, and disabling, duplicating or moving a part
fails a named oracle. The real refetched nights are the oracle in
`test_curated_page_compositions.py`.
"""

from __future__ import annotations

import copy
from functools import cache

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.facts import Entry, EntryTitles, ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style
from app.curated.editor.edition_plan import make_plan
from app.curated.probes import review
from app.curated.probes.day_source import MEASURED as CORPUS
from app.curated.probes.review import one_day_edition
from app.curated.styles import load_style, style_document
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, facts
from tests.native_title_oracle import native_title_problems
from tests.test_curated_page_compositions import NIGHTS, REASON


def _item(
    item_id: str,
    native: str,
    *,
    kind: str = "article",
    series: str = "A Show",
    series_id: str = "shelf-a:1",
    episode: int | None = None,
    source: str = "src1",
    words: int = 300,
    minutes: int = 3,
):
    item = facts(
        item_id,
        kind=kind,
        title=f"{series}: Episode {episode if episode is not None else item_id}",
        series=series,
        series_id=series_id,
        episode=episode,
        minutes=minutes,
        words=words,
        source=source,
        native_title=native,
    )
    entry = Entry(
        entry_id=f"{series_id}:{episode if episode is not None else item_id}",
        series=series,
        series_id=series_id,
        episode=episode,
        titles=EntryTitles(native=native),
    )
    return item.model_copy(update={"entries": (entry,)})


def _part(
    box: dict[str, tuple[int, int, int, int]],
    *,
    item_index: int = 0,
    text: str = "{entry.native}",
):
    return {
        "item_index": item_index,
        "box": box,
        "primitives": [
            {
                "type": "text",
                "style": "section.spine",
                "text": text,
                "writing_mode": "vertical",
                "z": 4,
            }
        ],
    }


BOX = {
    "a4": (720, 107, 74, 909),
    "phone": (368, 60, 22, 320),
}


def _desk(
    desk_id: str,
    *,
    prefix: str | None = None,
    kind: str = "episode",
    parent: str | None = None,
    page_format: str = "digest",
    page_parts: tuple[dict, ...] = (),
):
    row = {
        "id": desk_id,
        "name": desk_id.replace(".", " ").title(),
        "format": page_format,
        "claim": [
            {"path": "facts.series_id", "op": "in", "value": prefix}
            if prefix is not None
            else {"path": "facts.kind", "op": "eq", "value": kind}
        ],
        "priority": 100,
        "hidden": False,
        "page_parts": list(page_parts),
    }
    if parent is not None:
        row["parent"] = parent
    return row


def _style(*desks: dict) -> Style:
    document = copy.deepcopy(style_document())
    position = max(int(row["position"]) for row in document["desks"])
    for offset, desk in enumerate(desks, start=1):
        row = copy.deepcopy(desk)
        row["position"] = position + offset
        document["desks"].append(row)
    return Style.model_validate(document)


def _compose(style: Style, *items, sources: dict[str, str | None] | None = None):
    plan, by_id = _compose_frames(style, *items, sources=sources, frames=("a4",))
    return plan["a4"], by_id


def _compose_frames(
    style: Style,
    *items,
    sources: dict[str, str | None] | None = None,
    frames: tuple[str, ...] = ("a4", "phone"),
) -> tuple[dict[str, PagePlan], dict[str, ItemFacts]]:
    by_id = {item.item_id: item for item in items}
    editorial = make_plan(edition(*items, source_desks=sources), cut_rule=HOUSE_RULE, style=style)
    plans = compose_plans(style=style, editorial=editorial, facts=by_id, frames=frames).page_plans
    return {frame: plans[frame] for frame in frames}, by_id


@cache
def _night_frames(name: str) -> tuple[dict[str, PagePlan], dict[str, ItemFacts]]:
    if any(not (CORPUS / f"{one}.json").is_file() for one in NIGHTS):
        pytest.skip(REASON)
    review.MEASURED = CORPUS
    one = one_day_edition(name, directory=CORPUS, desks=True)
    by_id = {item.item_id: item for item in one.pool}
    plans = compose_plans(
        style=load_style(), editorial=one.plan, facts=by_id, frames=("a4", "phone")
    ).page_plans
    return dict(plans), by_id


def _vertical(plan: PagePlan) -> list[tuple[str, str]]:
    return [
        (
            page.desk or str(page.role),
            "".join(line.text for line in primitive.lines),
        )
        for page in plan.pages
        for primitive in page.primitives
        if primitive.writing_mode == "vertical"
    ]


def _primitives(plan: PagePlan, desk: str) -> list:
    return [one for page in plan.pages if page.desk == desk for one in page.primitives]


def _spines(plan: PagePlan) -> list:
    return [one for page in plan.pages for one in page.primitives if one.writing_mode == "vertical"]


def _assert_non_overlapping(plan: PagePlan) -> None:
    for one in _spines(plan):
        assert one.line_px >= one.size_px, (one.group_id, one.size_px, one.line_px)
        assert one.h_px == len(one.lines) * one.line_px, (one.group_id, one.h_px, one.line_px)


@pytest.mark.parametrize(
    ("frame", "box", "size", "line"),
    [
        ("a4", (700, 107, 74, 909), 44.0, 54.0),
        ("phone", (300, 60, 40, 909), 36.0, 44.0),
    ],
)
def test_each_frame_reads_its_own_type_cell_and_keeps_the_vertical_leading(
    frame: str, box: tuple[int, int, int, int], size: float, line: int
) -> None:
    item = _item("e1", "静かな朝", series_id="shelf-a:1")
    wide = {"a4": (700, 107, 74, 909), "phone": (300, 60, 40, 909)}
    style = _style(_desk("shelf.a", prefix="shelf-a:", page_parts=(_part(wide),)))
    plans, _ = _compose_frames(style, item, sources={"src1": "shelf.a"})
    _assert_non_overlapping(plans[frame])
    spine = _spines(plans[frame])[0]
    assert (spine.size_px, spine.line_px) == (size, line)
    assert (spine.x_px, spine.y_px) == (box[0], box[1])
    assert spine.w_px <= box[2]
    assert spine.h_px <= box[3]


@pytest.mark.parametrize("frame", ["a4", "phone"])
def test_phone_and_a4_boxes_place_the_spine_in_the_margin_without_overlap(frame: str) -> None:
    first = _item("a1", "薬屋のひとりごと 第3期", series_id="shelf-a:1", source="src1")
    second = _item(
        "b1",
        "ブラッククローバー 第2期",
        series="Black Clover",
        series_id="shelf-b:1",
        source="src2",
    )
    style = _style(
        _desk(
            "shelf.mixed",
            prefix="shelf-",
            page_parts=(
                _part({"a4": (735, 107, 44, 909), "phone": (368, 60, 22, 320)}, item_index=0),
                _part({"a4": (15, 107, 44, 909), "phone": (0, 60, 22, 320)}, item_index=1),
            ),
        )
    )
    plans, by_id = _compose_frames(
        style, first, second, sources={"src1": "shelf.mixed", "src2": "shelf.mixed"}
    )
    plan = plans[frame]
    _assert_non_overlapping(plan)
    spines = _spines(plan)
    assert spines
    boxes = (
        ((735, 107, 44, 909), (15, 107, 44, 909))
        if frame == "a4"
        else ((368, 60, 22, 320), (0, 60, 22, 320))
    )
    for spine in spines:
        box = boxes[int(str(spine.group_id).rsplit(":", 1)[1])]
        assert (spine.x_px, spine.y_px) == (box[0], box[1])
        assert spine.w_px <= box[2]
        assert spine.h_px <= box[3]
    assert native_title_problems(plan, by_id) == []


@pytest.mark.parametrize("frame", ["a4", "phone"])
@pytest.mark.parametrize("name", NIGHTS)
def test_both_refetched_nights_print_non_overlapping_spines_on_a4_and_phone(
    name: str, frame: str
) -> None:
    plans, by_id = _night_frames(name)
    plan = plans[frame]
    _assert_non_overlapping(plan)
    spines = [one for one in _spines(plan) if str(one.group_id).startswith("desk:")]
    assert len(spines) == 3, [(one.group_id, one.h_px) for one in spines]
    boxes = (
        ((735, 107, 44, 909), (15, 107, 44, 909))
        if frame == "a4"
        else ((368, 60, 22, 320), (0, 60, 22, 320))
    )
    for one in spines:
        box = boxes[int(str(one.group_id).rsplit(":", 1)[1])]
        assert (one.x_px, one.y_px) == (box[0], box[1])
        assert one.w_px <= box[2]
        assert one.h_px <= box[3]
        assert one.size_px <= (44.0 if frame == "a4" else 36.0)
    assert native_title_problems(plan, by_id) == []


def test_the_real_watching_episodes_keep_their_band_and_print_on_watching() -> None:
    plans, by_id = _night_frames("day-2026-12-01-refetched")
    plan = plans["a4"]
    watching = [page for page in plan.pages if page.desk == "watching" and page.role == "body"]
    items = {
        one.item_id
        for page in watching
        for one in page.primitives
        if one.item_id in by_id and by_id[one.item_id].kind == "episode"
    }
    assert len(items) == 6, sorted(items)
    titles = {text for desk, text in _vertical(plan) if desk == "watching"}
    assert titles == {"薬屋のひとりごと第3期", "ブラッククローバー第2期"}, titles
    assert native_title_problems(plan, by_id) == []


@pytest.mark.parametrize("frame", ["a4", "phone"])
def test_disabling_the_part_in_style_data_removes_the_native_title(frame: str) -> None:
    item = _item("e1", "薬屋のひとりごと 第3期", series_id="shelf-a:1")
    with_part = _style(_desk("shelf.a", prefix="shelf-a:", page_parts=(_part(BOX),)))
    without = _style(_desk("shelf.a", prefix="shelf-a:"))
    sources: dict[str, str | None] = {"src1": "shelf.a"}
    printed_plans, _facts = _compose_frames(with_part, item, sources=sources)
    bare_plans, bare_facts = _compose_frames(without, item, sources=sources)
    printed, bare = printed_plans[frame], bare_plans[frame]
    assert _vertical(printed), "the part did not print with its style row"
    _assert_non_overlapping(printed)
    assert _vertical(bare) == [], "the native title printed when the style row had no part"
    assert any(one.item_id == "e1" for page in bare.pages for one in page.primitives), (
        "removing the part also removed the item's own row"
    )
    assert native_title_problems(printed, _facts) == []
    assert native_title_problems(bare, bare_facts), "the oracle missed a removed native title"


@pytest.mark.parametrize("frame", ["a4", "phone"])
def test_changing_style_data_alone_moves_the_part_to_another_section(frame: str) -> None:
    first = _item("a1", "薬屋のひとりごと 第3期", series_id="shelf-a:1", source="src1")
    second = _item(
        "b1",
        "ブラッククローバー 第2期",
        series="Black Clover",
        series_id="shelf-b:1",
        source="src2",
    )
    arm_a = _style(
        _desk("shelf.a", prefix="shelf-a:", page_parts=(_part(BOX),)),
        _desk("shelf.b", prefix="shelf-b:"),
    )
    arm_b = _style(
        _desk("shelf.a", prefix="shelf-a:"),
        _desk("shelf.b", prefix="shelf-b:", page_parts=(_part(BOX),)),
    )
    sources: dict[str, str | None] = {"src1": "shelf.a", "src2": "shelf.b"}
    plans_a, _ = _compose_frames(arm_a, first, second, sources=sources)
    plans_b, _ = _compose_frames(arm_b, first, second, sources=sources)
    plan_a, plan_b = plans_a[frame], plans_b[frame]
    _assert_non_overlapping(plan_a)
    _assert_non_overlapping(plan_b)
    titles_a = {desk for desk, _text in _vertical(plan_a)}
    titles_b = {desk for desk, _text in _vertical(plan_b)}
    assert titles_a == {"shelf.a"}, titles_a
    assert titles_b == {"shelf.b"}, titles_b
    assert _primitives(plan_a, "shelf.a") != _primitives(plan_b, "shelf.a")
    assert _primitives(plan_a, "shelf.b") != _primitives(plan_b, "shelf.b")


@pytest.mark.parametrize("frame", ["a4", "phone"])
def test_a_second_desk_and_source_use_the_part_mechanism_with_data_alone(frame: str) -> None:
    article = _item(
        "a1", "静かな朝", kind="article", series_id="shelf-a:1", episode=None, source="src1"
    )
    video = _item(
        "v1",
        "夜の窓",
        kind="video",
        series="Night Window",
        series_id="shelf-b:1",
        episode=None,
        source="src2",
    )
    style = _style(
        _desk("shelf.a", prefix="shelf-a:", page_parts=(_part(BOX),)),
        _desk("shelf.b", prefix="shelf-b:", page_parts=(_part(BOX),)),
    )
    plans, by_id = _compose_frames(
        style, article, video, sources={"src1": "shelf.a", "src2": "shelf.b"}
    )
    plan = plans[frame]
    _assert_non_overlapping(plan)
    assert native_title_problems(plan, by_id) == []
    assert {desk for desk, _ in _vertical(plan)} == {"shelf.a", "shelf.b"}


@pytest.mark.parametrize("frame", ["a4", "phone"])
def test_future_custom_section_and_subsection_ids_print_with_data_alone(frame: str) -> None:
    episode = _item("e1", "薬屋のひとりごと 第3期", series_id="reader-42:1", source="src1")
    video = _item(
        "v1",
        "ブラッククローバー 第2期",
        kind="video",
        series="Black Clover",
        series_id="reader-42.notes:1",
        episode=None,
        source="src2",
    )
    style = _style(
        _desk(
            "reader.shelf",
            prefix="reader-42:",
            page_parts=(_part(BOX),),
        ),
        _desk(
            "reader.shelf.notes",
            prefix="reader-42.notes:",
            parent="reader.shelf",
            page_format="watch_grid",
            page_parts=(_part(BOX),),
        ),
    )
    plans, by_id = _compose_frames(
        style,
        episode,
        video,
        sources={"src1": "reader.shelf", "src2": "reader.shelf.notes"},
    )
    plan = plans[frame]
    _assert_non_overlapping(plan)
    assert native_title_problems(plan, by_id) == []
    assert {desk for desk, _ in _vertical(plan)} == {"reader.shelf", "reader.shelf.notes"}


@pytest.mark.parametrize("frame", ["a4", "phone"])
def test_two_show_bands_print_distinct_native_titles_by_item_index(frame: str) -> None:
    first = _item("a1", "薬屋のひとりごと 第3期", series_id="shelf-a:1", source="src1")
    second = _item(
        "b1",
        "ブラッククローバー 第2期",
        series="Black Clover",
        series_id="shelf-b:1",
        source="src2",
    )
    style = _style(
        _desk(
            "shelf.mixed",
            prefix="shelf-",
            page_parts=(
                _part(BOX, item_index=0),
                _part(
                    {
                        "a4": (0, 107, 74, 909),
                        "phone": (0, 60, 22, 320),
                    },
                    item_index=1,
                ),
            ),
        )
    )
    plans, by_id = _compose_frames(
        style, first, second, sources={"src1": "shelf.mixed", "src2": "shelf.mixed"}
    )
    plan = plans[frame]
    _assert_non_overlapping(plan)
    assert native_title_problems(plan, by_id) == []
    assert {text for _, text in _vertical(plan)} == {
        "薬屋のひとりごと第3期",
        "ブラッククローバー第2期",
    }


def test_duplicate_or_unowned_native_printing_fails_the_oracle() -> None:
    item = _item("e1", "薬屋のひとりごと 第3期", series_id="shelf-a:1")
    duplicate_style = _style(
        _desk("shelf.a", prefix="shelf-a:", page_parts=(_part(BOX), _part(BOX)))
    )
    duplicate, by_id = _compose(duplicate_style, item, sources={"src1": "shelf.a"})
    duplicate_problems = native_title_problems(duplicate, by_id)
    assert any("duplicate native title" in one for one in duplicate_problems), duplicate_problems

    healthy_style = _style(_desk("shelf.a", prefix="shelf-a:", page_parts=(_part(BOX),)))
    plain = facts("n1", kind="article", title="A plain lead", minutes=5, words=900, source="src2")
    healthy, healthy_facts = _compose(
        healthy_style,
        item,
        plain,
        sources={"src1": "shelf.a", "src2": "news"},
    )
    assert native_title_problems(healthy, healthy_facts) == []
    mutated = copy.deepcopy(healthy)
    spine_page = next(
        page
        for page in mutated.pages
        if any(one.writing_mode == "vertical" for one in page.primitives)
    )
    spine = next(one for one in spine_page.primitives if one.writing_mode == "vertical")
    target = next(page for page in mutated.pages if page.role == "body" and page.desk != "shelf.a")
    target.primitives.append(spine.model_copy(update={"x_px": 720}))
    moved = native_title_problems(mutated, healthy_facts)
    assert any("unowned by the page" in one for one in moved), moved


def test_a_printed_part_states_its_page_part_reason() -> None:
    """The part's finding names the desk, part index, bound item and frame."""
    item = _item("e1", "薬屋のひとりごと 第3期", series_id="shelf-a:1")
    style = _style(_desk("shelf.a", prefix="shelf-a:", page_parts=(_part(BOX),)))
    plan, _by_id = _compose(style, item, sources={"src1": "shelf.a"})
    reasons = [one for one in plan.findings if one.code == "page.part"]
    assert len(reasons) == 1, reasons
    assert reasons[0].kind == "layout"
    assert reasons[0].params == {"desk": "shelf.a", "part": 0, "item": "e1", "frame": "a4"}
    on_page = [one for page in plan.pages for one in page.reasons if one.code == "page.part"]
    assert on_page == reasons
