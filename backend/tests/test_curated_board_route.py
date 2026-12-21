"""The board's route prints a page: the negotiation's boxes, drawn, from style data alone.

`test_curated_board.py` proves the filling is exact. This file proves the *route*: that a block tree
asks for a board, that the packer's boxes become parts at those boxes, and that a designer's row — a
preset, a rhythm, a gap — moves the page with no code change.

The four sentences a board owes a reader:

- every band fills the measure exactly, in the parts that print (not only in the plan);
- a board of one and a board of seven print different pages from the same code and different data;
- a picture is never upscaled: the part it prints in is the width its own pixels hold;
- the preset a block names is the rules the page obeys, and a preset it never names is refused.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.block_language import Primitive as StylePrimitive
from app.curated.contracts.board import BoardBox
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.picture_facts import (
    PictureAffordance,
    PictureCapacity,
    PictureFacts,
)
from app.curated.flow.block_parts import BlockContext, Part
from app.curated.flow.book import cuts_for
from app.curated.flow.settle.board_cells import shelf_parts
from app.curated.styles import load_style

STYLE = load_style()
CUTS = cuts_for(STYLE)


def _picture(url: str, px_w: int, px_h: int) -> Picture:
    """One item's picture, with the pixels ingest measured: the board reads both."""
    return Picture(
        url=url,
        facts=PictureFacts(
            capacity=PictureCapacity(px_w=px_w, px_h=px_h),
            affordance=PictureAffordance(usable_work_art=True, refusal=None, measured=True),
        ),
    )


def _cell(styles: tuple[str, str]) -> StylePrimitive:
    """A shelf cell as data: a picture, a title and a blurb, in that order."""
    title, deck = styles
    return StylePrimitive.model_validate(
        {
            "type": "stack",
            "children": [
                {"type": "picture", "picture_fit": "width", "scale_step": 0},
                {"type": "text", "style": title, "text": "{item.title}"},
                {"type": "text", "style": deck, "text": "{item.deck}"},
            ],
        }
    )


def _shelf(preset: str | None) -> StylePrimitive:
    """The primitive a composition states, so the test drives the same tree the style ships."""
    return StylePrimitive.model_validate(
        {
            "type": "board",
            "entry": 0,
            "preset": preset,
            "children": [
                {
                    "type": "stack",
                    "children": [
                        {"type": "picture", "picture_fit": "width", "scale_step": 0},
                        {"type": "text", "style": "koma.title", "text": "{item.title}"},
                        {"type": "text", "style": "koma.meta", "text": "{item.deck}"},
                    ],
                }
            ],
        }
    )


def _scene(count: int, *, px: tuple[int, int] = (1600, 1200)) -> BlockContext:
    """A page's rows: `count` recipes, each with a picture and words a deck states."""
    titles = [
        "A dark rye with a three-day rise",
        "Lemon and thyme roast chicken",
        "The forty-clove braise",
        "Herb butter, whipped",
        "A sourdough starter that keeps",
        "Pickled shallots in ten minutes",
        "Brown butter made plainly",
    ]

    def scope(index: int) -> tuple[dict[str, str], Picture]:
        title = titles[index % len(titles)]
        return (
            {
                "item.id": f"r{index + 1}",
                "item.title": title,
                "item.deck": "Six sentences of method, and no more than that.",
                "entry.id": f"r{index + 1}",
            },
            _picture(f"https://example.invalid/{index + 1}.jpg", *px),
        )

    return BlockContext(
        entry_count=count,
        rows=tuple(f"r{index + 1}" for index in range(count)),
        frame_id="a4",
        box_h_px=900,
        entry_scope=scope,
    )


def _parts(ctx: BlockContext, primitive: StylePrimitive, box: BoardBox) -> list[Part]:
    parts, _height, _plan = shelf_parts(
        STYLE, primitive, ctx, box, CUTS, 0, 0, [], rules=STYLE.board_row(primitive.preset)
    )
    return parts


def test_every_band_fills_the_measure_in_the_parts_that_print() -> None:
    """The exactness is the page's, not only the plan's: the drawn picture boxes add up."""
    box = BoardBox(w=646, h=900)
    primitive = _shelf("shelf")
    parts = _parts(_scene(7), primitive, box)
    pictures = [part for part in parts if part.type == "picture"]
    assert len(pictures) >= 3, "seven recipes fill a page"
    rules = STYLE.board_row("shelf")
    by_band: dict[int, list[Part]] = {}
    for part in pictures:
        by_band.setdefault(part.y_px, []).append(part)
    for band in by_band.values():
        band.sort(key=lambda one: one.x_px)
        widths = sum(part.w_px for part in band)
        frames = rules.border_px * 2 * len(band)
        gutters = rules.gutter_px * (len(band) - 1)
        assert widths + frames + gutters == box.w, (
            f"a band of {len(band)} prints {widths + frames + gutters} in a {box.w} measure"
        )
        assert len({part.height_px for part in band}) == 1, "one band, one height"


def test_a_board_of_one_and_a_board_of_seven_print_from_data_alone() -> None:
    """The count is the material's, the boxes are the negotiation's: no branch states a count."""
    box = BoardBox(w=646, h=900)
    primitive = _shelf("shelf")
    one = _parts(_scene(1), primitive, box)
    seven = _parts(_scene(7), primitive, box)
    assert [part.type for part in one].count("picture") == 1
    assert [part.type for part in seven].count("picture") >= 3
    assert one[0].w_px != seven[0].w_px, "a lone picture takes the measure; a shelf shares it"


def test_a_picture_is_never_upscaled_past_its_own_pixels() -> None:
    """A small file prints small, and the band around it still fills the measure.

    Two small pictures cannot fill a 646 px band at a readable height, so the page prints the ones
    whose pixels hold it: the board states the refusal instead of stretching a 300 px file.
    """
    box = BoardBox(w=646, h=900)
    parts = _parts(_scene(3, px=(280, 210)), _shelf("shelf"), box)
    pictures = [part for part in parts if part.type == "picture"]
    assert all(part.w_px <= 280 for part in pictures), "no picture prints wider than its file"


def test_the_preset_a_block_names_is_the_rhythm_the_page_obeys() -> None:
    """The parameter test: one word in the block, a different page, and no code between the two."""
    box = BoardBox(w=646, h=900)
    shelf = _parts(_scene(7), _shelf("shelf"), box)
    wall = _parts(_scene(7), _shelf("wall"), box)
    assert shelf != wall, "a second preset prints a second page"
    assert [part.height_px for part in wall if part.type == "picture"]
    # The rhythm itself is the row, so the difference is readable as data and not as pixels:
    # the wall asks every band for the same height and the shelf falls away from its lead.
    assert len(set(STYLE.board_row("wall").band_targets)) == 1
    assert len(set(STYLE.board_row("shelf").band_targets)) > 1


def test_a_preset_the_style_never_states_is_refused_when_the_style_loads() -> None:
    """A look that asks for a rhythm and silently prints another is the drift a row stops."""
    from app.curated.contracts.style import Style

    document = STYLE.model_dump(by_alias=True)
    ghost = document["blocks"]["procedure.board"]
    ghost["primitives"][0]["children"][0]["children"][0]["preset"] = "nothing_like_it"
    with pytest.raises(ValueError, match="board preset"):
        Style.model_validate(document)


def test_the_shelf_page_a_style_ships_names_its_own_board() -> None:
    """The composition the route draws is one board with one cell block, admitted by the loader."""
    block = STYLE.blocks["procedure.board"]
    board = block.primitives[0].children[0].children[0]
    assert board.type == "board"
    assert board.preset == "shelf"
    assert len(board.children) == 1, "a board places one cell block, once per item"
    assert STYLE.board_row(board.preset).band_targets == STYLE.board.band_targets
    assert STYLE.board_row("wall").band_targets != STYLE.board.band_targets, (
        "a second preset is a second rhythm, stated as data"
    )


def test_the_shipped_composition_draws_a_shelf_into_a_page_box() -> None:
    """The tree the style ships, rendered by the renderer that prints it, prints a shelf."""
    from app.curated.flow.measure.block_layout import render_primitives

    block = STYLE.blocks["procedure.board"]
    board = block.primitives[0].children[0].children[0]
    result = render_primitives(
        STYLE, [board], _scene(6), 646, CUTS, box=(0, 0, 646, 900), findings=[]
    )
    pictures = [part for part in result.parts if part.type == "picture"]
    assert len(pictures) >= 3, "the shipped composition prints a shelf, not one plate"
    assert all(part.w_px <= 646 for part in pictures)
    assert all(part.x_px + part.w_px <= 646 for part in pictures), "nothing past the measure"


def test_a_reader_s_room_is_what_prints_the_shelf() -> None:
    """The setting is the reader's, the mechanics are the engine's: no room, no section.

    The Practical desk opens by default (DK0557), so a paper prints a board whenever a procedure
    arrives. Nothing else changes: the same route, the same row, the same
    packer.
    """
    from app.curated.editor.desks import open_desks

    assert "practical" in {row.id for row in open_desks(STYLE)}  # open by default (DK0557)
    opened = {row.id for row in open_desks(STYLE, {"practical": "usual"})}
    assert "practical" in opened


def test_the_route_fires_on_a_procedure_from_data_alone() -> None:
    """One row routes a method to the board: the engine holds no list of shapes that board."""
    from app.curated.editor.route import select_routes
    from app.curated.facts import StoredVersion, build_facts

    def recipe(number: int) -> ItemFacts:
        return build_facts(
            StoredVersion(
                item_id=f"r{number}",
                version_id=f"r{number}@1",
                source_id="src-kitchen",
                plugin_id="web_recipe",
                type="article",
                title=f"A method, {number}",
                url=f"https://example.invalid/{number}",
                outlet="A Kitchen",
                payload={
                    "title": f"A method, {number}",
                    "summary": "One sentence.",
                    "shape": "procedure",
                    "steps": ["one", "two"],
                },
            )
        )

    items = [recipe(one) for one in range(3)]
    decisions = select_routes(
        items, (), style=STYLE, desk_ids={row.id for row in STYLE.desks}, desks={"practical"}
    )
    chosen = [one for one in decisions if one.route.route_id == "procedure.board"]
    assert chosen, "a method-shaped item is a board's material"
    assert chosen[0].rung == 1, "three methods take the middle rung, and the rung is data"


def test_the_adapter_that_states_a_procedure_is_the_one_the_route_waits_for() -> None:
    """A method reaches the board through the facts it states, not through its source's name.

    The adapter is still registered under `web_recipe`; ADR-0134 §1.7 renames it `web_page`, and
    until it does, that id is what a source declares. The route above asks for the *shape*, so the
    rename moves one adapter and no route.
    """
    from app.curated.facts.adapters import ADAPTERS

    assert "web_recipe" in ADAPTERS
    assert "web_page" not in ADAPTERS, (
        "the rename has not landed: a `web_page` source states no procedure today"
    )


def test_a_look_chooses_the_shelf_and_a_block_still_answers_for_its_own_page() -> None:
    """The reader's theme reaches the board through the Look, and specificity still holds.

    A Look is the reader's choice of paper, so a Look that names a preset prints its boards by that
    row. A block that names one is answering for its own page and wins — the same cascade a desk
    claim and a reader's stated room already use.
    """
    grid = next(one for one in STYLE.looks if one.look_id == "grid")
    assert grid.board_preset == "wall"
    assert STYLE.board_row(None, look=grid.board_preset).band_targets == (
        STYLE.board_row("wall").band_targets
    )
    assert STYLE.board_row("shelf", look=grid.board_preset).band_targets == (
        STYLE.board_row("shelf").band_targets
    ), "the block answers for its own page"
    quiet = next(one for one in STYLE.looks if one.look_id == "quiet")
    assert STYLE.board_row(None, look=quiet.board_preset) is STYLE.board, "no Look, the house row"


def test_a_look_that_names_a_ghost_shelf_is_refused_when_the_style_loads() -> None:
    """A theme asking for a rhythm the paper does not print is a theme that lies to its reader."""
    from app.curated.contracts.style import Style

    document = STYLE.model_dump(by_alias=True)
    look = next(one for one in document["looks"] if one["look_id"] == "grid")
    look["board_preset"] = "nothing_like_it"
    with pytest.raises(ValueError, match="board preset"):
        Style.model_validate(document)


def test_a_method_shaped_day_prints_a_shelf_on_the_composed_page() -> None:
    """The route must draw the real page, not merely select the board in the editor."""
    from app.curated.contracts.body_cut import HOUSE_RULE
    from app.curated.contracts.editorial import Preset
    from app.curated.editor.edition_plan import make_plan
    from app.curated.facts import StoredVersion, build_facts
    from app.services.curated_compose import compose_plans
    from tests.curated_editor_fixtures import edition, with_a_stated_break
    from tests.curated_editor_fixtures import facts as fixture_facts

    methods = [
        build_facts(
            StoredVersion(
                item_id=f"m{number}",
                version_id=f"m{number}@1",
                source_id=f"src-kitchen-{number}",
                plugin_id="web_recipe",
                type="article",
                title=f"A method {number}",
                url=f"https://example.invalid/{number}",
                outlet="A Kitchen",
                payload={
                    "title": f"A method {number}",
                    "summary": f"A distinctive method for ingredient {number}.",
                    "shape": "procedure",
                    "steps": ["one", "two"],
                    "image": {
                        "url": f"https://example.invalid/{number}.jpg",
                        "width": 1200,
                        "height": 900,
                    },
                },
            )
        )
        for number in range(5)
    ]
    full = with_a_stated_break(fixture_facts("full", words=600))
    methods[0] = methods[0].model_copy(
        update={"body": full.body, "text_extent": "full", "length": full.length}
    )
    cut = edition(
        *methods,
        source_desks={f"src-kitchen-{number}": "practical" for number in range(5)},
        preset=Preset(time="long", lean="read", articles="auto", medium="screen"),
        desk_rooms={"practical": "more"},
    )
    plan = make_plan(cut, cut_rule=HOUSE_RULE, style=STYLE)
    assert any(route.route_id == "procedure.board" for route in plan.art.routes), "the route fires"
    facts = {one.item_id: one for one in methods}
    from app.curated.flow.composition import composed_shape

    name, proof = composed_shape(plan, facts, STYLE, "a4")
    assert name == "procedure.board"
    assert sum(part.type == "picture" for part in proof.primitives) >= 2
    plans = compose_plans(style=STYLE, editorial=plan, facts=facts, frames=("a4",))
    desk_pages = [page for page in plans.page_plans["a4"].pages if page.desk == "practical"]
    assert desk_pages, "the desk prints a page"
    pictures_all = [
        prim for page in desk_pages for prim in page.primitives if prim.type == "picture"
    ]
    assert all(prim.item_id is not None for prim in pictures_all)
    picture_ids = [prim.item_id for prim in pictures_all if prim.item_id is not None]
    assert sorted(picture_ids) == [f"m{number}" for number in range(5)], (
        "continuation must print each owned item exactly once"
    )
    for page in desk_pages:
        pictured = {prim.item_id for prim in page.primitives if prim.type == "picture"}
        assert pictured == set(page.feats + page.rids), "page references must follow the items"
    contents = next(page for page in plans.page_plans["a4"].pages if page.role == "contents")
    for page in desk_pages:
        for item_id in page.feats + page.rids:
            assert contents.refs[item_id] == page.n, "the contents must point to the board page"
    page = desk_pages[0]
    heights = {prim.h_px for prim in page.primitives if prim.type == "picture"}
    assert len(heights) > 1, "the composed page must print the shelf's different band heights"
    for page in desk_pages:
        for picture in (part for part in page.primitives if part.type == "picture"):
            assert picture.item_id is not None
            number = picture.item_id[1:]
            assert picture.src == f"https://example.invalid/{number}.jpg"
            texts = [
                part
                for part in page.primitives
                if part.type == "text" and part.item_id == picture.item_id
            ]
            title = next(
                (
                    part
                    for part in texts
                    if f"A method {number}" in " ".join(line.text for line in part.lines)
                ),
                None,
            )
            assert title is not None, f"picture {number} must keep its own title"
            assert title.x_px == picture.x_px and title.y_px >= picture.y_px + picture.h_px
            assert any(
                "distinctive method" in " ".join(line.text for line in part.lines) for part in texts
            )

    # A board cannot print an unsized, absent image. It must keep the complete original desk,
    # not replace it with the subset it managed to pack.
    from unittest.mock import patch

    missing = dict(facts)
    missing["m4"] = missing["m4"].model_copy(update={"picture": None})
    fallback = compose_plans(style=STYLE, editorial=plan, facts=missing, frames=("a4",))
    with patch(
        "app.curated.flow.book.render_item_compositions",
        side_effect=lambda body, *_args, **_kwargs: (list(body), []),
    ):
        original = compose_plans(style=STYLE, editorial=plan, facts=missing, frames=("a4",))
    assert fallback.page_plans["a4"].pages == original.page_plans["a4"].pages
