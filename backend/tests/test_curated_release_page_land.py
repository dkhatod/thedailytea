"""Land-ready falsifiers: no fallback minutes, no empty labels, strict style floors."""

from __future__ import annotations

from datetime import UTC, datetime

from app.curated.contracts.facts import Entry, Length
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.page_plan import Page
from app.curated.flow.composition_effects import compile_effects
from app.curated.flow.continuation import with_continuation
from app.curated.flow.form_primitives import _credit, _text
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts
from tests.curated_form_fixtures import DIRECTION

STYLE = load_style()


def test_a_counted_minute_never_prints_as_an_anime_runtime() -> None:
    from tests.test_curated_anime_look import _compose

    counted = facts(
        "card",
        kind="article",
        title="Overgeared",
        minutes=1,
        source="src1",
        creator="AniList",
        series="Overgeared",
        series_id="anilist:212888",
    )
    stated = facts(
        "vid", kind="video", title="NASA launch", minutes=29, source="src1", creator="NASA"
    ).model_copy(update={"length": Length(value=29, unit="watch", source="stated")})
    episode = facts(
        "ep",
        kind="episode",
        title="Fool Night Episode 7",
        series="Fool Night",
        series_id="anilist:213457",
        episode=7,
        published=datetime(2026, 11, 20, 14, tzinfo=UTC),
        source="src1",
    )
    items = [counted, stated, episode]
    editorial = edit(edition(*items, source_desks={"src1": "watching"}))
    base = _compose().page_plans["a4"]
    plan = base.model_copy(
        update={
            "pages": [
                Page(
                    n=1,
                    role="body",
                    section="watch_grid",
                    stock=False,
                    slack_px=0,
                    primitives=[],
                )
            ]
        }
    )
    frame = next(one for one in STYLE.frames if one.frame_id == "a4")
    drawn = with_continuation(plan, editorial, {item.item_id: item for item in items}, STYLE, frame)
    lines = [line.text for part in drawn.pages[0].primitives for line in part.lines or ()]
    assert "1 min" not in lines
    assert "29 min" in lines
    assert "Ep 07" in lines


def test_the_art_credit_credits_the_art_and_never_the_studio() -> None:
    """The studio prints once, under the show's own title (owner, 1 Dec: one name prints once).

    The page printed "OLM" three times (the title's credit, the STUDIO fact row, and this
    line, `review/progress-2026-12-01-eve/anime-now.png`); the credit under the pictures
    names the pictures, so the maker is not repeated here.
    """
    assert _credit(STYLE) == "Art: AniList covers and banners"
    assert "Studios" not in _credit(STYLE)


def test_the_diptych_prints_the_studio_in_one_place() -> None:
    """One name prints once: the studio stands under the show's title, nowhere else.

    The Anime page printed "OLM" three times — under the title, in the STUDIO fact row and
    in the art credit line (`review/progress-2026-12-01-eve/anime-now.png`). The billing
    strip now names what identifies the episode (its number and its source).
    """
    root = STYLE.blocks["watch.diptych"].primitives[0]
    texts: list[tuple[str, str]] = []

    def walk(node: object, region: str) -> None:
        if node.type == "text":
            texts.append((region, node.text or ""))
        for child in node.children:
            walk(child, region)

    for region in root.children:
        walk(region, region.id or "")
    # One line per show, each under its own title: the two-show row states one each.
    studio = {region for region, text in texts if "{entry.studio}" in text}
    assert studio == {"words"}, studio
    labels = [text.strip().lower() for _region, text in texts]
    assert "studio" not in labels, "a fact row still labels the studio"
    billing = {text for region, text in texts if region == "billing"}
    assert billing == {"Episode", "{entry.episode}", "Source", "AniList"}, billing


def test_a_bleeding_poster_layer_carries_the_reader_bleed_mark() -> None:
    from app.curated.contracts.block_language import Primitive as StylePrimitive

    primitive = StylePrimitive.model_validate(
        {
            "type": "layer",
            "style": "diptych.poster",
            "effects": ["bleed"],
            "bleed_to": ["top", "left"],
            "children": [{"type": "picture"}],
        }
    )
    part = _text("label", "x", x=0, y=0, w=10, h=10, size=8, cut="newsreader-400-opsz16")
    drawn = compile_effects(
        primitive,
        part,
        style=STYLE,
        direction=FormDirection.model_validate(DIRECTION),
        frame=STYLE.frames[0],
    )
    assert drawn.form is not None and drawn.form.bleed is True


def test_the_diptych_shape_names_type_cells_the_sheet_states() -> None:
    """L2.3: the diptych's geometry is the shape's rows, so its type cells are load-bearing.

    A page shape names `diptych.numeral` and its siblings; a role the sheet does not state
    is a style that cannot be drawn (`blocks._text` refuses it), so the two files must agree.
    """
    from app.curated.styles import style_document

    document = style_document()
    # `diptych.masthead` and `diptych.meta` were deleted with the shape's old masthead row:
    # the section's flag is `diptych.flag` and no block prints either (B1b-2 ruling 3).
    for role in ("diptych.numeral", "diptych.title", "diptych.flag", "diptych.spine"):
        assert role in document["types"], role


def test_a_plate_states_the_edges_it_hardens() -> None:
    """The fold seam (RULING-LAND item 5): a plate draws a hard edge only where it earns one.

    Two plates that meet at the fold each drew a one-pixel line, so the seam read as two
    greys over the plane. The row states its edges and the reader draws those; a row that
    states none keeps the drawing it had (every edge hard).
    """
    from app.curated.contracts.block_language import Primitive as StylePrimitive
    from app.curated.contracts.page_plan import Primitive as PlanPrimitive

    def drawn(**slots: object) -> PlanPrimitive:
        primitive = StylePrimitive.model_validate(
            {"type": "layer", "style": "diptych.poster", "children": [{"type": "picture"}], **slots}
        )
        part = PlanPrimitive(type="picture", x_px=0, y_px=0, w_px=397, h_px=562, role="picture")
        return compile_effects(
            primitive,
            part,
            style=STYLE,
            direction=FormDirection.model_validate(DIRECTION),
            frame=STYLE.frames[0],
        )

    assert drawn().edges == ("top", "left", "right", "bottom")
    left = drawn(edge=["top", "left", "bottom"])
    right = drawn(edge=["top", "right", "bottom"])
    assert left.edges == ("top", "left", "bottom")
    assert right.edges == ("top", "right", "bottom")
    assert "right" not in left.edges and "left" not in right.edges
