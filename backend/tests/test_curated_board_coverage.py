"""Board accepted coverage: negotiated cells, atomic replacement and exact conservation."""

from __future__ import annotations

import pytest

from app.curated.contracts.board import BoardCell, BoardPlan
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.editorial import Preset
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, Primitive
from app.curated.editor.edition_plan import make_plan
from app.curated.facts import StoredVersion, build_facts
from app.curated.flow import composition_items
from app.curated.flow.accepted_coverage import step_refusal
from app.curated.flow.composition_items import render_item_compositions
from app.curated.flow.settle import board_cells
from app.curated.flow.shape_result import ShapeResult
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans
from tests.board_fixtures import story_board_style
from tests.curated_editor_fixtures import edition, facts, with_a_stated_break
from tests.curated_picture_fixtures import recast

STYLE = load_style()


def _method(
    n: int,
    *,
    title: str | None = None,
    deck: str | None = None,
    image: bool = True,
    url: str | None = None,
) -> ItemFacts:
    payload: dict[str, object] = {
        "title": title or f"A method {n}",
        "summary": deck or f"A distinctive method for ingredient {n}.",
        "shape": "procedure",
        "steps": ["one", "two"],
    }
    if image:
        payload["image"] = {
            "url": url if url is not None else f"https://example.invalid/{n}.jpg",
            "width": 1200,
            "height": 900,
        }
    return build_facts(
        StoredVersion(
            item_id=f"m{n}",
            version_id=f"m{n}@1",
            source_id=f"src-kitchen-{n}",
            plugin_id="web_recipe",
            type="article",
            title=title or f"A method {n}",
            url=f"https://example.invalid/{n}",
            outlet="A Kitchen",
            payload=payload,
        )
    )


def _five_methods(*, mutate: dict[int, ItemFacts] | None = None) -> tuple:
    methods = [_method(n) for n in range(5)]
    full = with_a_stated_break(facts("full", words=600))
    methods[0] = methods[0].model_copy(
        update={"body": full.body, "text_extent": "full", "length": full.length}
    )
    for index, one in (mutate or {}).items():
        methods[index] = one
    cut = edition(
        *methods,
        source_desks={f"src-kitchen-{n}": "practical" for n in range(5)},
        preset=Preset(time="long", lean="read", articles="auto", medium="screen"),
        desk_rooms={"practical": "more"},
    )
    plan = make_plan(cut, cut_rule=HOUSE_RULE, style=STYLE)
    item_facts = {item.item_id: item for item in methods}
    result = compose_plans(style=STYLE, editorial=plan, facts=item_facts, frames=("a4",))
    return plan, item_facts, result


def _method_board_pages(result) -> list[Page]:
    return [page for page in result.page_plans["a4"].pages if page.desk == "practical"]


def _shelf_cells(pages: list[Page]) -> dict[str, list[Page]]:
    seen: dict[str, list[Page]] = {}
    for page in pages:
        for part in page.primitives:
            group = part.group_id or ""
            if group.startswith("shelf:") and group.endswith(":title"):
                seen.setdefault(group.split(":")[1], []).append(page)
    return seen


def test_five_methods_are_represented_exactly_once_across_board_pages() -> None:
    _plan, item_facts, result = _five_methods()
    pages = _method_board_pages(result)
    assert len(pages) > 1, "the five-method shelf continues on another page"
    cells = _shelf_cells(pages)
    assert set(cells) == {item.item_id for item in item_facts.values()}
    assert len({item.source_id for item in item_facts.values()}) == 5
    for item_id, owned in cells.items():
        assert len(owned) == 1, f"{item_id} prints on {len(owned)} cells"
        part_ids = [
            part
            for page in pages
            for part in page.primitives
            if part.item_id == item_id and part.type != "rule"
        ]
        assert sum(part.type == "picture" for part in part_ids) == 1
        titles = [
            part
            for part in part_ids
            if part.type == "text" and part.group_id == f"shelf:{item_id}:title"
        ]
        assert len(titles) == 1
        assert titles[0].lines[0].text == item_facts[item_id].title
        decks = [
            part
            for part in part_ids
            if part.type == "text" and part.group_id == f"shelf:{item_id}:deck"
        ]
        assert len(decks) == 1
        assert decks[0].lines[0].text == item_facts[item_id].deck
        assert all(part.item_id == item_id for part in part_ids)
        assert len(part_ids) == 3


def test_a_negotiated_cell_that_emits_no_picture_abandons_the_whole_replacement() -> None:
    good = _method(2)
    assert good.picture is not None
    assert good.picture is not None
    broken = good.model_copy(update={"picture": recast(good.picture, url="")})
    _plan, _facts, result = _five_methods(mutate={2: broken})
    pages = _method_board_pages(result)
    assert not _shelf_cells(pages), "an incomplete cell cannot replace the desk"
    refusals = [
        reason for reason in result.page_plans["a4"].findings if reason.code == "board.unplaced"
    ]
    assert any(
        reason.params.get("item") == "m2" and reason.params.get("why") == "no_picture"
        for reason in refusals
    ), refusals


def test_a_form_requiring_pictures_refuses_material_without_a_picture() -> None:
    _plan, _item_facts, result = _five_methods(mutate={2: _method(2, image=False)})
    pages = _method_board_pages(result)
    assert not _shelf_cells(pages)
    assert any(
        reason.code == "board.unplaced"
        and reason.params.get("item") == "m2"
        and reason.params.get("why") == "no_picture"
        for reason in result.page_plans["a4"].findings
    )


def test_foreign_negotiated_cell_ids_are_refused_and_preserve_the_desk(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    editorial, item_facts, result = _five_methods()
    body = _method_board_pages(result)
    foreign = BoardPlan(
        cells=(
            BoardCell(
                item_id="ghost",
                x=0,
                y=0,
                w=100,
                h_px=100,
                block_h=0,
                band=0,
                index=0,
            ),
        )
    )
    monkeypatch.setattr(board_cells, "pack_page", lambda *_args, **_kwargs: foreign)
    frames = {frame.frame_id: frame for frame in STYLE.frames}
    pages, findings = render_item_compositions(body, editorial, item_facts, STYLE, frames["a4"])
    assert pages == body
    assert any(
        reason.code == "board.unplaced"
        and reason.params.get("item") == "ghost"
        and reason.params.get("why") == "foreign"
        for reason in findings
    ), findings


@pytest.mark.parametrize(
    ("accepted", "remaining", "why"),
    [
        ((), ("a",), "no_progress"),
        (("ghost",), ("a",), "foreign"),
        (("a", "a"), ("a", "b"), "duplicate"),
    ],
)
def test_accepted_step_rejects_empty_foreign_and_duplicate_results(
    accepted: tuple[str, ...], remaining: tuple[str, ...], why: str
) -> None:
    refusal = step_refusal(accepted, remaining)
    assert refusal is not None and refusal.code == "shape.unplaced"
    assert refusal.params["why"] == why
    assert step_refusal(("a",), ("a", "b")) is None


@pytest.mark.parametrize(
    ("accepted", "why"),
    [
        (("m0", "m0"), "duplicate"),
        (("ghost",), "foreign"),
        ((), "no_progress"),
    ],
)
def test_a_rejected_accepted_step_abandons_replacement_before_drawing(
    monkeypatch: pytest.MonkeyPatch, accepted: tuple[str, ...], why: str
) -> None:
    editorial, item_facts, result = _five_methods()
    body = _method_board_pages(result)
    frames = {frame.frame_id: frame for frame in STYLE.frames}
    monkeypatch.setattr(
        composition_items,
        "shape_named",
        lambda *_args, **_kwargs: ShapeResult(primitives=[], accepted=accepted),
    )
    pages, findings = render_item_compositions(body, editorial, item_facts, STYLE, frames["a4"])
    assert pages == body
    assert any(
        reason.code == "shape.unplaced" and reason.params.get("why") == why for reason in findings
    ), findings


def test_a_shared_page_retains_the_neighboring_desks_ink_and_references() -> None:
    def ink(item: str, desk: str) -> Primitive:
        return Primitive(
            type="rule",
            role="rule",
            x_px=0,
            y_px=0,
            w_px=10,
            h_px=1,
            item_id=item,
            group_id=f"rundown:desk:{desk}:{item}",
        )

    shared = Page(
        n=3,
        role="body",
        slack_px=0,
        rids=["recipe", "story"],
        refs={"recipe": 2, "story": 3},
        primitives=[ink("recipe", "practical"), ink("story", "news")],
    )
    other = shared.model_copy(update={"n": 4, "desk": "news"})
    cleaned = composition_items._without_items([shared, other], "practical", {"recipe"})
    assert cleaned[0].rids == ["story"]
    assert cleaned[0].refs == {"recipe": 2, "story": 3}
    assert [part.item_id for part in cleaned[0].primitives] == ["story"]
    assert cleaned[1] == other, "a different desk's own page is untouched"


def test_a_non_picture_representation_still_replaces_the_desk_without_pictures() -> None:
    style = story_board_style("story.prose")
    items = [
        with_a_stated_break(facts(f"s{n}", source=f"feed{n}", title=f"Story {n}", picture=False))
        for n in range(3)
    ]
    cut = edition(
        *items,
        source_desks={f"feed{n}": "news" for n in range(3)},
        preset=Preset(time="long", lean="read", articles="auto", medium="screen"),
    )
    editorial = make_plan(cut, cut_rule=HOUSE_RULE, style=style)
    result = compose_plans(
        style=style,
        editorial=editorial,
        facts={item.item_id: item for item in items},
        frames=("a4",),
    )
    pages = [page for page in result.page_plans["a4"].pages if page.desk == "news"]
    groups = {part.group_id for page in pages for part in page.primitives if part.group_id}
    assert {"prose:s0:title", "prose:s1:title", "prose:s2:title"} <= groups
