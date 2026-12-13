"""The numeral's fill: measured contrast, the show's own colour, and its stated edge.

Split from the release-page port tests so each file stays inside its size budget. The
real consumer is the plan the reader draws: these falsifiers work through the composer's
own effect step, so a rule that only looks right in the model fails here.
"""

from __future__ import annotations

from pathlib import Path

from app.curated.contracts.block_language import Primitive as StylePrimitive
from app.curated.contracts.facts import Entry, Picture
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.page_plan import Primitive as PlanPrimitive
from app.curated.styles import load_style
from tests.curated_form_fixtures import DIRECTION

STYLE = load_style()


def _contrast_picture(
    url: str, colour: str, lightness: float, *, accent: str | None = None
) -> Picture:
    from app.curated.contracts.picture_facts import (
        PaletteCluster,
        PictureCapacity,
        PicturePalette,
        facts_for,
    )

    palette = PicturePalette(
        night=colour,
        accent=accent or colour,
        ink=colour,
        chroma=0.1,
        clusters=(PaletteCluster(hex=colour, share=1.0, L=lightness, C=0.0, H=0.0),),
    )
    return Picture(
        kind="key art",
        url=url,
        facts=facts_for(
            url=url,
            capacity=PictureCapacity(px_w=460, px_h=652),
            palette=palette,
            measured=True,
        ),
    )


def _numeral_layer() -> StylePrimitive:
    return StylePrimitive.model_validate(
        {
            "type": "layer",
            "style": "numeral.cut",
            "source": "entry.banner",
            "effects": ["numeral.clip"],
            "children": [{"type": "text", "text": "{entry.episode}"}],
        }
    )


def _compile_numeral(
    cover: Picture | None,
    banner: Picture | None,
    *,
    direction: dict[str, object] | None = None,
) -> PlanPrimitive:
    """The numeral's plan primitive for one show's art, through the real effect step."""
    from app.curated.flow.composition_effects import compile_effects
    from app.curated.flow.form_primitives import _text

    entry = Entry(
        entry_id="anilist:195604:8",
        series="Black Clover Season 2",
        series_id="anilist:195604",
        episode=8,
        picture=cover,
        banner=banner,
    )
    part = _text("numeral", "08", x=0, y=0, w=100, h=100, size=48, cut="fraunces-600-opsz96")
    return compile_effects(
        _numeral_layer(),
        part,
        style=STYLE,
        direction=FormDirection.model_validate(direction or DIRECTION),
        frame=STYLE.frames[0],
        entry=entry,
        # The plane the fill is measured against is the desk's Look, read from its row
        # (L2.9 deleted the `style.look("watch")` literal this fixture used to rely on).
        desk_id="watching",
    )


def test_the_numeral_takes_the_same_shows_art_with_more_contrast() -> None:
    """Fill stays inside one franchise; its cover or banner wins by measured contrast.

    A dark cover must not win over that same show's bright banner, and vice versa.
    """
    dark = _contrast_picture("https://example.test/dark-cover.jpg", "#262626", 0.15)
    bright = _contrast_picture("https://example.test/bright-banner.jpg", "#f2eee4", 0.92)
    chosen = _compile_numeral(dark, bright)
    assert chosen.src == bright.url
    assert chosen.form is not None and chosen.form.fill_src == "entry.banner"

    chosen = _compile_numeral(bright, dark)
    assert chosen.src == bright.url
    assert chosen.form is not None and chosen.form.fill_src == "entry.picture"


def test_a_dark_fill_is_refused_and_the_numeral_prints_in_its_fallback_ink() -> None:
    """RULING-LAND item 4: the `0` vanished, so a fill under the floor is no fill.

    The composer measures the show's own art against the page's plane, at the form's
    contrast floor. Under the floor the glyphs take the stated fallback ink and its
    stated edge (the stroke is data, never a reader constant), and the page states
    `numeral.contrast_low` with the measured ratio so the decision explains itself.
    """
    direction = {
        **DIRECTION,
        "fill": {**DIRECTION["fill"], "fallback": {"tone": "ink", "edge_px": 0.8}},
    }
    dark_cover = _contrast_picture("https://example.test/dark-cover.jpg", "#262626", 0.15)
    dark_banner = _contrast_picture("https://example.test/dark-banner.jpg", "#1d1d1d", 0.1)
    cut = _compile_numeral(dark_cover, dark_banner, direction=direction)
    # The numeral keeps the art it is cut from (the page's own check reads it); the
    # fill itself is refused, which is what `fill_src` states.
    assert cut.src == dark_cover.url
    assert cut.form is not None and cut.form.fill_src is None
    assert cut.tone == "ink"
    assert cut.form.fill_fallback is not None
    assert cut.form.fill_fallback.edge_px == 0.8
    assert cut.form.fill_reason is not None
    assert cut.form.fill_reason.code == "numeral.contrast_low"
    assert set(cut.form.fill_reason.params) == {"ratio", "floor", "item", "ink", "ink_source"}
    assert cut.form.fill_reason.params["floor"] == 4.5
    measured = cut.form.fill_reason.params["ratio"]
    assert isinstance(measured, (int, float)) and measured < 4.5


def test_a_refused_fill_prints_the_shows_own_colour_that_clears_the_plane() -> None:
    """The fallback is the show's own identity, not a cream slab (RULING-CHECKPOINT).

    r7's rule is that the numeral is cut from the show's art. When the art cannot fill
    it, the row states an ink order ("accent", "paper") in style data, and the first
    colour of the show's own measured palette that clears the plane's floor is printed.
    Cream is the last resort, not the default.
    """
    dark = _contrast_picture("https://example.test/dark.jpg", "#262626", 0.15, accent="#778cc6")
    cut = _compile_numeral(dark, None)
    assert cut.form is not None and cut.form.fill_src is None  # type: ignore[union-attr]
    assert cut.form.fill_ink == "#778cc6"  # type: ignore[union-attr]
    reason = cut.form.fill_reason  # type: ignore[union-attr]
    assert reason is not None and reason.code == "numeral.contrast_low"
    assert reason.params["ink"] == "#778cc6"
    assert reason.params["ink_source"] == "picture.accent"


def test_a_refused_fill_prints_the_shows_measured_accent_when_it_clears_three() -> None:
    """RULING A1: a numeral is display type, so its own colour prints as measured at 3:1.

    Black Clover's fire accent is 4.21:1 on the watch plane. The show's true colour beats
    a corrected one, so the numeral prints it as measured — lifted only under the floor.
    """
    from app.curated.contracts.common import contrast_ratio

    dark = _contrast_picture("https://example.test/fire.jpg", "#262626", 0.15, accent="#cb6427")
    cut = _compile_numeral(dark, None)
    assert cut.form is not None and cut.form.fill_src is None  # type: ignore[union-attr]
    assert cut.form.fill_ink == "#cb6427"  # type: ignore[union-attr]
    assert contrast_ratio("#cb6427", "#1b211c") >= 3.0
    reason = cut.form.fill_reason  # type: ignore[union-attr]
    assert reason is not None and reason.params["ink_source"] == "picture.accent"


def test_a_refused_fill_lifts_the_accent_only_under_the_display_floor() -> None:
    """Under 3:1 the same hue is lifted only as far as the floor needs (chord_for)."""
    from app.curated.contracts.common import contrast_ratio

    dark = _contrast_picture("https://example.test/dim.jpg", "#262626", 0.15, accent="#3a3030")
    cut = _compile_numeral(dark, None)
    assert cut.form is not None and cut.form.fill_src is None  # type: ignore[union-attr]
    ink = cut.form.fill_ink  # type: ignore[union-attr]
    assert ink is not None and ink != "#3a3030"
    assert contrast_ratio(ink, "#1b211c") >= 3.0
    reason = cut.form.fill_reason  # type: ignore[union-attr]
    assert reason is not None and reason.params["ink_source"] == "picture.light"


def test_the_fallback_ink_falls_back_to_paper_when_no_show_colour_clears_it() -> None:
    """The last resort is stated, and reachable: paper is tried, never assumed.

    On a plane where neither the accent nor its lifted form can clear the floor, the
    page's own paper is the answer the row names last.
    """
    from app.curated.contracts.common import contrast_ratio
    from app.curated.contracts.page_plan import Palette
    from app.curated.flow.composition_effects import _fallback_ink

    pale_show = _contrast_picture("https://example.test/x.jpg", "#eeeeee", 0.9, accent="#eeeeee")
    page = Palette(
        stock="#ffffff",
        accent="#000000",
        accent_paper="#000000",
        paper="#111111",
        ink="#111111",
        chalk="#111111",
        soft="#111111",
    )
    ink, source = _fallback_ink(
        [(0.5, pale_show, "entry.picture")],
        ink_order=("accent", "light", "paper"),
        page=page,
        plane="#ffffff",
        floor=4.5,
    )
    assert source == "paper" and ink == "#111111"
    assert contrast_ratio("#111111", "#ffffff") >= 4.5


def test_the_fallback_ink_order_is_style_data() -> None:
    """The order is a row a designer reads, never a constant in the composer."""
    token = STYLE.tokens.form.root["fill.display"]
    assert token.fallback is not None
    assert token.fallback.ink == ("accent", "light", "paper")
    assert token.fallback.display_floor == 3.0


def test_a_bright_fill_keeps_the_art_and_states_its_edge() -> None:
    """The art numerals the owner keeps (r7) stay art: a legible fill keeps its art.

    The edge is drawn on the plan either way, so a numeral never depends on the
    reader's own bolded `1px` to stay legible.
    """
    bright = _contrast_picture("https://example.test/bright.jpg", "#f2eee4", 0.92)
    cut = _compile_numeral(bright, None)
    assert cut.src == bright.url
    assert cut.form is not None and cut.form.fill_src == "entry.picture"
    assert cut.form.fill_fallback is not None
    assert cut.form.fill_fallback.edge_px > 0
    assert cut.form.fill_reason is not None
    assert cut.form.fill_reason.code == "numeral.art_contrast"


def test_every_printed_numeral_and_masthead_shows_ink_on_a_stock_page() -> None:
    """The falsifier for the L2.3 regression: the page's name and its numerals show ink.

    On 2d7ba6f2 the diptych printed a numeral whose tone was `ink` on a dark stock page —
    an invisible numeral — while the plan bytes were otherwise identical, so only an ink
    rule catches it. This is the plan-level stand-in for the pixel sample: every numeral
    and masthead a composed diptych prints states non-empty words and a tone whose
    palette colour clears 3:1 against the page's stock.
    """
    from app.curated.contracts.common import contrast_ratio
    from app.curated.flow.plan import palette_for_look
    from tests.test_curated_anime_look import _compose

    look = STYLE.look("watch")
    assert look is not None
    page_palette = palette_for_look(STYLE, look)
    plans = _compose()
    for frame in ("a4", "phone"):
        # The desk's own sheet (found by its franchise band) is the page on the watch plane;
        # the paper's cover comes first and carries its own paper-tone furniture (G17).
        page = next(
            one
            for one in plans.page_plans[frame].pages
            if any((part.group_id or "").startswith("franchise:") for part in one.primitives)
        )
        marks = [one for one in page.primitives if one.role in ("numeral", "masthead")]
        assert marks, frame
        for one in marks:
            assert one.lines and any(line.text.strip() for line in one.lines), (
                f"{frame}: a {one.role} prints no words"
            )
            ink = page_palette.chalk if one.tone in ("chalk", "paper") else page_palette.ink
            assert contrast_ratio(ink, page_palette.stock) >= 3.0, (
                f"{frame}: the {one.role} prints {one.tone} — invisible ink on the stock"
            )


def test_the_diptych_shape_states_a_light_tone_on_its_numerals() -> None:
    """A numeral row states its ink in data; on 2d7ba6f2 it stated none.

    Without a tone the type role's default wins (`body` → `ink`), which on the watch
    page's dark stock is an invisible numeral — the bug the pixel sample found.
    """
    import json
    from pathlib import Path

    blocks = json.loads(
        (
            Path(__file__).resolve().parents[1] / "app/curated/styles/magazine/blocks.json"
        ).read_text()
    )
    shape = blocks["blocks"]["watch.diptych"]["primitives"][0]

    def walk(rows: list[dict]) -> list[dict]:
        out: list[dict] = []
        for row in rows:
            out.append(row)
            out.extend(walk(row.get("children", [])))
        return out

    numerals = [one for one in walk(shape["children"]) if one.get("style") == "diptych.numeral"]
    assert len(numerals) == 2, numerals
    for row in numerals:
        assert row.get("tone") in ("chalk", "paper"), row


def test_the_diptych_masthead_is_a_sibling_of_the_plate_row() -> None:
    """The overlay rule the regression broke: words stand beside the plates, never inside.

    A masthead nested in a plate's layer is drawn inside the picture's box by the reader
    (it vanished on phone); a sibling row after the plates draws it on the page itself.
    """
    import json

    blocks = json.loads(
        (
            Path(__file__).resolve().parents[1] / "app/curated/styles/magazine/blocks.json"
        ).read_text()
    )
    # The shape was redrawn since this pin was written (981fb02c): the plates now stand
    # in the `group` region's first row, each plate's layer holding its picture and its
    # native spine. The rule itself is unchanged and is what is pinned here: the flag
    # is a direct region beside the plates, never a word inside a plate's layer.
    shape = blocks["blocks"]["watch.diptych"]["primitives"][0]
    regions = {one.get("id"): one for one in shape["children"]}
    assert "head" in regions and "group" in regions, regions.keys()

    def walk(node: dict, inside_layer: bool = False):  # type: ignore[no-untyped-def]
        yield node
        if node.get("style") == "diptych.flag":
            assert not inside_layer, "the masthead stands inside a plate's layer"
        for child in node.get("children", []):
            yield from walk(child, inside_layer or node.get("type") == "layer")

    flags = [
        node
        for node in walk(regions["head"])
        if node.get("style") == "diptych.flag"
    ]
    assert len(flags) == 1, flags
    list(walk(regions["group"]))  # every plate layer: no flag inside, checked while walking
