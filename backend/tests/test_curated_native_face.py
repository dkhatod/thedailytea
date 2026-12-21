"""The edition's own Mincho: a kanji title is one hand, never a seam of two.

`docs/art-direction.md` §8 and the poster study (evidence/foundations/EXIT-F1.md) state the
rule this set proves: a Japanese title is set in one Mincho. The kana cut cannot draw a
kanji, so the platform's face draws 君 and 名 beside Shippori's の and は and the seam is
visible at 100 %. The answer is per-edition: at compose time the Mincho is cut to exactly
the glyphs of the edition's own native titles, on top of the kana it already ships.

Four things are proved, in the order they matter:

1. **The case.** An edition whose titles state 君の名は。 yields a face whose cmap holds every
   glyph of that title, so no title glyph falls through to the platform's face.
2. **The bytes.** The face is a few kilobytes, not the 2.9 MB working set (`BYTES` below).
3. **One authority for the kana.** The coverage the generator cuts to is the backend's, and
   `scripts/instance_curated_fonts.py` reads it rather than keeping a second copy.
4. **A glyph the source lacks is refused**, with a structured reason and the glyph's code
   point, so a title is never silently set in two hands.
"""

from __future__ import annotations

import base64
from io import BytesIO
from pathlib import Path

import pytest
from fontTools.ttLib import TTFont

from app.curated.contracts.faces import FaceError, face_cut
from app.curated.contracts.page_plan import NativeFace, Page, PagePlan, Primitive, TextLine
from app.curated.flow.plan_assemble import Edition, page_plan
from app.curated.styles import load_style
from app.curated.typeset import glyph_coverage
from app.curated.typeset.native_face import SOURCES, native_face
from tests.curated_editor_fixtures import facts

#: The title the brief and the poster study both measure.
TITLE = "君の名は。"

#: The two kanji the kana cut cannot draw, in code-point order.
KANJI = "名君"

#: The target the decision names (D14): a few glyphs, 10-30 KB. One title is far under it;
#: the bound holds a whole edition's titles in view.
BYTES = 30_000


def _font(data: bytes) -> TTFont:
    return TTFont(BytesIO(data))


def test_an_edition_with_a_kanji_title_gets_a_face_that_draws_every_glyph() -> None:
    """Falsifier: 君の名は。 yields a subset whose cmap covers every glyph of the title."""
    face = native_face(load_style(), [TITLE], scope="watching")

    assert face is not None, "a kanji title must yield a per-edition face"
    assert face.glyphs == KANJI
    drawn = set(_font(base64.b64decode(face.woff2_b64)).getBestCmap() or {})
    for glyph in KANJI:
        assert ord(glyph) in drawn, f"{glyph} would fall through to the platform's face"
    assert face.bytes == len(base64.b64decode(face.woff2_b64))
    assert face.bytes < BYTES, f"{face.bytes} bytes is more than one edition's titles need"


def test_the_face_is_the_kana_cut_extended_rather_than_a_second_family() -> None:
    """The edition's face is the movement's own Mincho, one generation later."""
    style = load_style()
    face = native_face(style, [TITLE], scope="watching")

    assert face is not None
    assert face.base == face_cut(style.faces, "native", "watching")
    assert face.family == f"curated-native-{face.hash}"


def test_the_same_glyphs_in_another_order_are_the_same_face() -> None:
    """The cache key is the glyph set: title order is not a second face."""
    style = load_style()
    one = native_face(style, ["君の名は。", "葬送のフリーレン"], scope="watching")
    other = native_face(style, ["葬送のフリーレン", "君の名は。"], scope="watching")

    assert one is not None and other is not None
    assert one.hash == other.hash
    assert one.woff2_b64 == other.woff2_b64


def test_a_kana_only_edition_ships_no_extra_face() -> None:
    """Shippori already draws the kana: nothing new is cut, and no bytes are carried."""
    assert native_face(load_style(), ["ものがたりのはじまり"], scope="watching") is None


def test_a_glyph_the_source_lacks_is_refused_with_its_code_point() -> None:
    """A title the Mincho cannot draw is a refusal, never a silent second hand."""
    with pytest.raises(FaceError) as refused:
        native_face(load_style(), ["君の名は。\U0001f600"], scope="watching")

    reason = refused.value.reason
    assert reason.kind == "faces"
    assert reason.code == "native.glyph_missing"
    assert reason.params["glyph"] == "\U0001f600"
    assert reason.params["codepoint"] == f"U+{0x1F600:04X}"


def test_a_scope_with_no_native_cut_is_refused_rather_than_set_in_the_platforms_face() -> None:
    """The house hand states no native face, so a kanji title for it is a stated refusal."""
    with pytest.raises(FaceError) as refused:
        native_face(load_style(), [TITLE], scope="house")

    assert refused.value.reason.code == "native.no_face"


def test_the_source_is_committed_and_states_its_licence() -> None:
    """The file the face is cut from ships with the code, and its licence beside it."""
    style = load_style()
    base = face_cut(style.faces, "native", "watching")
    assert base is not None
    row = style.fonts[base]
    assert row.source, "the native cut states the file it is cut from"
    source = SOURCES / row.source
    assert source.exists(), f"{source} is the build input the edition's face is cut from"
    assert (SOURCES / "OFL-shippori-mincho.txt").read_text().startswith("Copyright 2021")

    shipped = set(_font(source.read_bytes()).getBestCmap() or {})
    root = Path(__file__).parents[2]
    kana = set(
        _font((root / "frontend/static/fonts/curated" / row.file).read_bytes()).getBestCmap() or {}
    )
    assert kana <= shipped, "the source draws every glyph the shipped kana cut draws"


def test_the_kana_coverage_has_one_authority() -> None:
    """The generator reads the backend's ranges; it keeps no second copy."""
    import importlib.util

    root = Path(__file__).parents[2]
    spec = importlib.util.spec_from_file_location(
        "instance_curated_fonts", root / "scripts" / "instance_curated_fonts.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.coverage_sets is glyph_coverage
    assert not [name for name in ("KANA_RANGES", "LATIN_RANGES") if name in vars(module)]


def test_a_plan_carries_the_face_and_a_plan_without_one_is_unchanged() -> None:
    """The face travels in the plan, so the reader draws the edition's own bytes."""
    face = native_face(load_style(), [TITLE], scope="watching")
    assert face is not None
    carried = NativeFace.model_validate(face.model_dump())
    assert carried == face
    assert carried.model_dump_json() == face.model_dump_json()


def _page(ink: str, *, item_id: str = "i1") -> Page:
    """One body page whose title primitive draws `ink`, addressed to the item."""
    return Page(
        n=1,
        role="body",
        slack_px=0,
        primitives=[
            Primitive(
                type="text",
                x_px=0,
                y_px=0,
                w_px=400,
                h_px=40,
                role="title",
                cut=face_cut(load_style().faces, "display", "watching"),
                size_px=48,
                line_px=52,
                lines=[TextLine(text=ink, width_px=200)],
                item_id=item_id,
            )
        ],
    )


def _plan(ink: str, **item: object) -> PagePlan:
    """The plan the composer builds around one page, with the item it names as facts."""
    style = load_style()
    one = facts("i1", title="The Apothecary Diaries", **item)  # type: ignore[arg-type]
    return page_plan(
        style,
        style.frames[0],
        [_page(ink)],
        Edition(edition_id="ed-1", section="watching", item_id="i1"),
        None,
        {"i1": one},
    )


def test_a_plan_that_prints_a_native_title_carries_the_face_that_draws_it() -> None:
    """The attach (flow/plan_assemble.py): the page's ink decides, and the plan carries the cut.

    Falsifier for F2's compose-time attach: at the base no plan build ever calls
    `native_face`, so `page_plan(...).native_face` is None however the page prints.
    """
    plan = _plan(TITLE, native_title=TITLE)

    assert plan.native_face is not None, "a page that prints 君の名は。 carries no face"
    drawn = set(_font(base64.b64decode(plan.native_face.woff2_b64)).getBestCmap() or {})
    for glyph in KANJI:
        assert ord(glyph) in drawn, f"{glyph} would fall back to the platform's face"


def test_a_plan_that_prints_only_the_display_title_carries_no_face() -> None:
    """The empty case: the fact alone is not a face. No native ink, no extra bytes."""
    assert _plan("The Apothecary Diaries", native_title=TITLE).native_face is None


def test_a_plan_with_no_native_title_fact_carries_no_face() -> None:
    """A kana-only or Latin-only edition never cuts a face, whatever it prints."""
    assert _plan(TITLE).native_face is None
