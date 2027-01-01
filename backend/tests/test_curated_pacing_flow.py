"""Pacing flow: rows plates, text-run plates and the own-head opener across their seams."""

from __future__ import annotations

from dataclasses import replace

from app.curated.contracts.editorial import (
    ArtDirection,
    ArtMove,
    DeskPlan,
    Feature,
    Reason,
    TextRun,
)
from app.curated.contracts.facts import BodyBlock
from app.curated.contracts.page_plan import TextLine
from app.curated.editor import PRESETS
from app.curated.flow.block_parts import Part
from app.curated.flow.book import cuts_for
from app.curated.flow.columns import Item
from app.curated.flow.exhibit import src_key
from app.curated.flow.furniture.breather import SECTION, arc
from app.curated.flow.section_types import Built, Section
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts
from tests.curated_picture_fixtures import drawn_picture

FULL = PRESETS["Print"]

STYLE = load_style("magazine")
A4 = next(frame for frame in STYLE.frames if frame.frame_id == "a4")
WIDTH = A4.columns_px[0]


def head_part() -> Part:
    return Part(
        type="text",
        role="title",
        tone="ink",
        cut="",
        size_px=20.0,
        line_px=20.0,
        w_px=100,
        height_px=20,
        group_id=None,
    )


ON = ArtMove(
    code="breathing_page",
    on=True,
    params={"because": "text_run", "slot": "i1", "articles": 2, "words": 3800},
    reason=Reason(kind="art", code="art.breathing_page", params={}),
)


def plan_of(*sizes: int, quoted: str | None = None):
    """Two consecutive full articles the editor prints, in the order the test states."""
    pool = [
        facts(f"i{n}", words=words, minutes=max(1, words // 200)) for n, words in enumerate(sizes)
    ]
    if quoted is not None:
        block = BodyBlock(kind="quote", text=" ".join(["word"] * 20), words=20, by="Ana Ruiz")
        pool = [
            item.model_copy(update={"body": [block, *item.body]})
            if item.item_id == quoted
            else item
            for item in pool
        ]
    plan = edit(edition(*pool, preset=FULL))
    plan = plan.model_copy(
        update={
            "order": ["i1", "i2", "i0"],
            "lead": "i0",
            "art": ArtDirection(moves=[ON]),
        }
    )
    return plan, {item.item_id: item for item in pool}


def _arc_state(plan, by_id, sections):
    return Built(
        style=STYLE,
        plan=plan,
        facts=by_id,
        cuts=cuts_for(STYLE),
        frame_width=A4.content_px,
        column_width=WIDTH,
        gutter_px=A4.gutter_px,
        scale=0.0,
        sections=list(sections),
    )


def _headed_sections():
    return [
        Section(name="cover", section_id="cover", items=()),
        Section(name="article", section_id="a", items=(), head=(head_part(),), features=("i1",)),
        Section(name="article", section_id="b", items=(), head=(head_part(),), features=("i2",)),
    ]


def still_item(item_id: str, words: int = 1300, *, w: int = 2400, h: int = 1600):
    item = facts(item_id, words=words, minutes=max(1, words // 200))
    return item.model_copy(
        update={
            "picture": drawn_picture(
                url=f"https://example.test/{item_id}.jpg",
                kind="photograph",
                size=(w, h),
            )
        }
    )


def body_items(item) -> tuple[Item, ...]:
    made = []
    for index, block in enumerate(item.body):
        text = block.text or ""
        made.append(
            Item(
                kind="line",
                height_px=10,
                role="body",
                block_kind=block.kind,
                group_id=f"body:{index}",
                block_index=index,
                item_id=item.item_id,
                lines=(TextLine(text=text, width_px=100),),
            )
        )
    return tuple(made)


def article_section(
    item, section_id: str, *, head: tuple[Part, ...] | None = None, desk_id=None
) -> Section:
    return Section(
        name="article",
        section_id=section_id,
        items=body_items(item),
        head=head if head is not None else (head_part(),),
        features=(item.item_id,),
        desk_id=desk_id,
    )


def make_desks_plan(by_id, *, left_ids, right_ids, bits=None):
    from app.curated.contracts.common import Reason as R

    left = DeskPlan(
        desk_id="news",
        name="News",
        format="briefing",
        item_ids=list(left_ids),
        features=list(left_ids),
        usual_minutes=0,
        given_minutes=0,
        reasons=[R(kind="editor", code="desk.test")],
    )
    right = DeskPlan(
        desk_id="watching",
        name="News",
        format="briefing",
        item_ids=list(right_ids),
        features=list(right_ids),
        usual_minutes=0,
        given_minutes=0,
        reasons=[R(kind="editor", code="desk.test")],
    )
    run = TextRun(
        articles=len(left_ids) + len(right_ids),
        words=sum(
            block.words or len((block.text or "").split())
            for item in by_id.values()
            for block in item.body
        ),
        first=left_ids[0],
        last=right_ids[-1],
        ids=(*left_ids, *right_ids),
    )
    plan = edit(edition(*list(by_id.values()), preset=FULL))
    return plan.model_copy(
        update={
            "desks": [left, right],
            "text_run": run,
            "lead": "lead",
            "features": [
                Feature(
                    item_id=item_id,
                    mode="full",
                    weight=100,
                    reasons=[R(kind="signal", code="fresh")],
                )
                for item_id in (*left_ids, *right_ids)
            ],
        }
    )


def move_rows():
    return ArtMove(
        code="breathing_page",
        on=True,
        params={
            "because": "rows",
            "slot": "news",
            "before": 8,
            "after": 8,
            "form": "still",
        },
        reason=Reason(kind="art", code="art.breathing_page", params={}),
    )


def move_text(ids, words, *, form=None):
    params = {
        "because": "text_run",
        "slot": ids[0],
        "articles": len(ids),
        "words": words,
    }
    if form is not None:
        params["form"] = form
    return ArtMove(
        code="breathing_page",
        on=True,
        params=params,
        reason=Reason(kind="art", code="art.breathing_page", params={}),
    )


def rows_state():
    left_ids = tuple(f"a{n}" for n in range(1, 9))
    right_ids = tuple(f"b{n}" for n in range(1, 9))
    pool = [
        still_item("a1", words=100),
        *[facts(item_id, words=100) for item_id in left_ids[1:]],
        *[facts(item_id, words=100) for item_id in right_ids],
        facts("lead", words=100),
    ]
    by_id = {item.item_id: item for item in pool}
    plan = make_desks_plan(by_id, left_ids=left_ids, right_ids=right_ids)
    sections = [
        Section(name="cover", section_id="cover", items=()),
        Section(
            name="article", section_id="left-1", items=(), features=left_ids[:4], desk_id="news"
        ),
        Section(
            name="article", section_id="left-2", items=(), features=left_ids[4:], desk_id="news"
        ),
        Section(
            name="article",
            section_id="right-1",
            items=(),
            features=right_ids[:4],
            desk_id="watching",
        ),
        Section(
            name="article",
            section_id="right-2",
            items=(),
            features=right_ids[4:],
            desk_id="watching",
        ),
    ]
    plan = plan.model_copy(update={"art": ArtDirection(moves=[move_rows()])})
    state = Built(
        style=STYLE,
        plan=plan,
        facts=by_id,
        cuts=cuts_for(STYLE),
        frame_width=A4.content_px,
        column_width=WIDTH,
        gutter_px=A4.gutter_px,
        scale=0.0,
        sections=sections,
    )
    return state, sections


def test_rows_plate_positive_and_spliced_between_desks() -> None:
    state, original = rows_state()
    result = arc(state)
    ids = [section.section_id for section in result]
    assert ids == ["cover", "left-1", "left-2", SECTION, "right-1", "right-2"]
    rest = result[3]
    assert rest.name == SECTION and rest.air is True and rest.starts_page is True
    assert rest.desk_id == "news"
    assert rest.head == ()
    assert len(rest.items) == 1
    plate = rest.items[0]
    assert plate.item_id == "a1"
    assert plate.group_id == "air:a1"
    assert result[4].starts_page is True
    assert [s.section_id for s in state.sections] == [s.section_id for s in original]
    realization = [r for r in result.pairing_returns if r.code == "art.breathing_page"]
    assert len(realization) == 1
    assert realization[0].params["form"] == "still"
    assert realization[0].params["item"] == "a1"
    assert realization[0].params["because"] == "rows"
    assert realization[0].params["frame"] == "a4"


def test_rows_spent_still_refuses_without_compensation() -> None:
    state, original = rows_state()
    still = state.facts["a1"].picture
    assert still is not None
    state.drawn = {src_key(still.url)}
    result = arc(state)
    assert [s.section_id for s in result] == [s.section_id for s in original]
    assert not any(s.name in (SECTION, "opener") for s in result)
    refuses = [r for r in result.pairing_returns if r.code == "art.breathing_page_refused"]
    assert len(refuses) == 1
    assert refuses[0].params["why"] == "spent_art"
    assert refuses[0].params["available"] == 0


def test_rows_lost_neighbor_when_right_span_vanishes() -> None:
    state, _original = rows_state()
    state.sections = [s for s in state.sections if s.desk_id != "watching"]
    before = list(state.sections)
    result = arc(state)
    assert list(result) == before
    refuses = [r for r in result.pairing_returns if r.code == "art.breathing_page_refused"]
    assert refuses and refuses[0].params["why"] == "lost_neighbor"


def test_rows_split_span_refuses() -> None:
    state, _original = rows_state()
    state.sections = [
        Section(
            name="article",
            section_id="left-1",
            items=(),
            features=("a1", "a2", "a3", "a4"),
            desk_id="news",
        ),
        Section(name="article", section_id="mid", items=(), features=("lead",), desk_id=None),
        Section(
            name="article",
            section_id="left-2",
            items=(),
            features=("a5", "a6", "a7", "a8"),
            desk_id="news",
        ),
        Section(
            name="article",
            section_id="right-1",
            items=(),
            features=("b1", "b2", "b3", "b4"),
            desk_id="watching",
        ),
        Section(
            name="article",
            section_id="right-2",
            items=(),
            features=("b5", "b6", "b7", "b8"),
            desk_id="watching",
        ),
    ]
    before = list(state.sections)
    result = arc(state)
    assert list(result) == before
    refuses = [r for r in result.pairing_returns if r.code == "art.breathing_page_refused"]
    assert refuses and refuses[0].params["why"] == "lost_neighbor"


def text_state(*, words=(1300, 1300), drawn_still=False, head_a=None, head_b=None, sections=None):
    a = still_item("a1", words=words[0])
    b = facts("b1", words=words[1], minutes=4)
    by_id = {"a1": a, "b1": b, "lead": facts("lead", words=100)}
    run = TextRun(articles=2, words=sum(words), first="a1", last="b1", ids=("a1", "b1"))
    plan = edit(edition(a, b, by_id["lead"], preset=FULL)).model_copy(
        update={
            "desks": [],
            "text_run": run,
            "lead": "lead",
            "order": ["lead", "a1", "b1"],
            "features": [
                Feature(
                    item_id=item_id,
                    mode="full",
                    weight=100,
                    reasons=[Reason(kind="signal", code="fresh")],
                )
                for item_id in ("a1", "b1")
            ],
        }
    )
    sections = sections or [
        Section(name="cover", section_id="cover", items=()),
        article_section(by_id["a1"], "a", head=head_a),
        article_section(by_id["b1"], "b", head=head_b),
    ]
    plan = plan.model_copy(
        update={"art": ArtDirection(moves=[move_text(("a1", "b1"), sum(words))])}
    )
    state = Built(
        style=STYLE,
        plan=plan,
        facts=by_id,
        cuts=cuts_for(STYLE),
        frame_width=A4.content_px,
        column_width=WIDTH,
        gutter_px=A4.gutter_px,
        scale=0.0,
        sections=list(sections),
    )
    if drawn_still:
        assert a.picture is not None
        state.drawn = {src_key(a.picture.url)}
    return state, a, b


def test_text_run_spent_still_uses_own_head_at_same_seam() -> None:
    state, _a, _b = text_state(drawn_still=True, head_b=(head_part(),))
    original = list(state.sections)
    result = arc(state)
    assert [s.section_id for s in result] == ["cover", "a", "opener", "b"]
    opener = result[2]
    assert opener.name == "opener"
    assert opener.head == (head_part(),)
    assert opener.features == ("b1",)
    assert opener.air is True and opener.starts_page is True
    assert result[3].head == ()
    assert result[3].starts_page is True
    assert result[3].items == original[2].items
    assert result[1].head == original[1].head
    realization = [r for r in result.pairing_returns if r.code == "art.breathing_page"]
    assert len(realization) == 1
    assert realization[0].params["form"] == "opener"
    assert realization[0].params["item"] == "b1"
    assert realization[0].params["because"] == "text_run"


def test_text_run_unprinted_still_uses_plate_before_head() -> None:
    state, _a, _b = text_state(drawn_still=False, head_b=(head_part(),))
    result = arc(state)
    assert [s.section_id for s in result] == ["cover", "a", SECTION, "b"]
    rest = result[2]
    assert rest.air is True and rest.head == ()
    assert rest.items[0].group_id == "air:a1"
    assert result[3].head == (head_part(),)
    assert result[3].starts_page is True


def test_text_run_actual_printed_words_shortfall_refuses() -> None:
    state, _a, _b = text_state(words=(1300, 1300), head_b=(head_part(),))
    b_section = list(state.sections)[2]
    items = list(b_section.items)
    last = items[-1]
    line = last.lines[0]
    words = line.text.split()
    items[-1] = Item(
        kind=last.kind,
        height_px=last.height_px,
        role=last.role,
        block_kind=last.block_kind,
        group_id=last.group_id,
        block_index=last.block_index,
        item_id=last.item_id,
        lines=(TextLine(text=" ".join(words[:-1]), width_px=100),),
    )
    state.sections[2] = replace(b_section, items=tuple(items))
    before = list(state.sections)
    result = arc(state)
    assert list(result) == before
    refuses = [r for r in result.pairing_returns if r.code == "art.breathing_page_refused"]
    assert refuses and refuses[0].params["why"] == "density"
    assert refuses[0].params["words"] == 2599
    assert refuses[0].params["need_words"] == 2600


def test_text_run_lost_neighbor_when_second_home_not_immediate() -> None:
    state, _a, _b = text_state(drawn_still=True, head_b=(head_part(),))
    state.sections = [
        state.sections[0],
        state.sections[1],
        Section(name="notice", section_id="n", items=()),
        state.sections[2],
    ]
    before = list(state.sections)
    result = arc(state)
    assert list(result) == before
    refuses = [r for r in result.pairing_returns if r.code == "art.breathing_page_refused"]
    assert refuses and refuses[0].params["why"] == "lost_neighbor"


def test_commercial_still_is_never_resurrected_by_flow() -> None:
    a = still_item("a1", words=1300).model_copy(
        update={"title": "Deals under $50", "deck": "Where to buy"}
    )
    b = facts("b1", words=1300)
    by_id = {"a1": a, "b1": b, "lead": facts("lead", words=100)}
    run = TextRun(articles=2, words=2600, first="a1", last="b1", ids=("a1", "b1"))
    plan = edit(edition(a, b, by_id["lead"], preset=FULL)).model_copy(
        update={
            "desks": [],
            "text_run": run,
            "lead": "lead",
            "order": ["lead", "a1", "b1"],
            "features": [
                Feature(
                    item_id=item_id,
                    mode="full",
                    weight=100,
                    reasons=[Reason(kind="signal", code="fresh")],
                )
                for item_id in ("a1", "b1")
            ],
            "art": ArtDirection(moves=[move_text(("a1", "b1"), 2600, form="opener")]),
        }
    )
    sections = [
        Section(name="cover", section_id="cover", items=()),
        article_section(a, "a"),
        article_section(b, "b", head=(head_part(),)),
    ]
    state = Built(
        style=STYLE,
        plan=plan,
        facts=by_id,
        cuts=cuts_for(STYLE),
        frame_width=A4.content_px,
        column_width=WIDTH,
        gutter_px=A4.gutter_px,
        scale=0.0,
        sections=sections,
    )
    result = arc(state)
    assert [s.section_id for s in result] == ["cover", "a", "opener", "b"]
    assert result[2].name == "opener"


def test_opener_keeps_mast_once_and_declines_inseparable_head() -> None:
    mast = Part(
        type="text",
        role="label",
        tone="ink",
        cut="",
        size_px=12.0,
        line_px=12.0,
        w_px=100,
        height_px=12,
        group_id="desk:news",
    )
    own = Part(
        type="text",
        role="title",
        tone="ink",
        cut="",
        size_px=20.0,
        line_px=20.0,
        w_px=100,
        height_px=20,
        group_id=None,
    )
    state, _a, _b = text_state(drawn_still=True, head_b=(mast, own))
    result = arc(state)
    assert [s.section_id for s in result] == ["cover", "a", "opener", "b"]
    assert result[2].head == (own,)
    assert result[3].head == (mast,)
    state2, _a2, _b2 = text_state(drawn_still=True, head_b=(mast,))
    before = list(state2.sections)
    result2 = arc(state2)
    assert list(result2) == before
    refuses = [r for r in result2.pairing_returns if r.code == "art.breathing_page_refused"]
    assert refuses and refuses[0].params["why"] == "inseparable_head"


def test_arc_is_pure_across_repeated_calls() -> None:
    state, _a, _b = text_state(drawn_still=True, head_b=(head_part(),))
    first = arc(state)
    second = arc(state)
    assert [s.section_id for s in first] == [s.section_id for s in second]
    assert [s.head for s in first] == [s.head for s in second]
    assert state.drawn


def test_arc_refuses_a_forged_on_when_only_text_is_short() -> None:
    plan, by_id = plan_of(900, 1200)
    plan = plan.model_copy(
        update={
            "art": ArtDirection(
                moves=[
                    ArtMove(
                        code="breathing_page",
                        on=True,
                        params={"because": "text_run", "slot": "i1", "articles": 2, "words": 2100},
                        reason=Reason(kind="art", code="art.breathing_page", params={}),
                    )
                ]
            ),
            "text_run": TextRun(articles=2, words=2100, first="i1", last="i2", ids=("i1", "i2")),
        }
    )
    sections = _headed_sections()
    result = arc(_arc_state(plan, by_id, sections))
    assert list(result) == sections
    assert any(reason.code == "art.breathing_page_refused" for reason in result.pairing_returns)


def test_arc_print_switch_overrides_an_inconsistent_on() -> None:
    plan, by_id = plan_of(1900, 1900)
    plan = plan.model_copy(
        update={
            "art": ArtDirection(
                moves=[
                    ArtMove(
                        code="breathing_page",
                        on=True,
                        params={"because": "text_run", "slot": "i1", "articles": 2, "words": 3800},
                        reason=Reason(kind="art", code="art.breathing_page", params={}),
                    )
                ],
                print_safe=True,
            ),
            "text_run": TextRun(articles=2, words=3800, first="i1", last="i2", ids=("i1", "i2")),
        }
    )
    sections = _headed_sections()
    result = arc(_arc_state(plan, by_id, sections))
    assert list(result) == sections
    assert [reason.params.get("why") for reason in result.pairing_returns] == ["print_safe"]


def arc_moves():
    return [
        [],
        [
            ArtMove(
                code="breathing_page",
                on=False,
                params={"why": "no_dense_run"},
                reason=Reason(
                    kind="art", code="art.breathing_page_refused", params={"why": "no_dense_run"}
                ),
            )
        ],
        [
            ArtMove(
                code="breathing_page",
                on=True,
                params={"because": "text_run", "slot": "i1", "articles": 2, "words": 1000},
                reason=Reason(kind="art", code="art.breathing_page", params={}),
            )
        ],
        [
            ArtMove(
                code="breathing_page",
                on=True,
                params={
                    "because": "rows",
                    "slot": "desk-a",
                    "before": 8,
                    "after": 8,
                    "form": "still",
                },
                reason=Reason(kind="art", code="art.breathing_page", params={}),
            )
        ],
        [
            ArtMove(
                code="breathing_page",
                on=True,
                params={"because": "text_run", "slot": "wrong", "articles": 2, "words": 3800},
                reason=Reason(kind="art", code="art.breathing_page", params={}),
            )
        ],
    ]
