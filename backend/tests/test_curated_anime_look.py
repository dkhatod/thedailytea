"""R3 Anime-look falsifiers: art ground, one franchise, and a monumental cut numeral.

The rows are the real 28 Nov 2026 AniList pair `195516` / `218532`; the PARENT edge
is the one the recorded AniList payload states. Red at `5c081db5`: no banner ground,
no canonical franchise grouping, and a thumbnail-sized numeral.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, cast

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.facts import Entry, EntryRelation
from app.curated.editor.dedup import catalog_key
from app.curated.editor.plan import make_plan
from app.curated.facts.franchise import canonical_id
from app.curated.flow.form_method import house_night
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, facts, legacy_picture

PARENT = 195516
CHILD = 218532
FRANCHISE = f"anilist:{PARENT}"
TITLE = "The Apothecary Diaries Season 3"


def _entries() -> tuple[Entry, ...]:
    def row(media: int, episode: int, series: str, relations: tuple[EntryRelation, ...]) -> Entry:
        hues = {
            PARENT: "#e4a128",
            CHILD: "#e4c9ae",
            179876: "#286ba1",
            206949: "#f15dbb",
            213457: "#93281a",
        }
        return Entry(
            entry_id=f"anilist:{media}:{episode:02d}",
            series=series,
            series_id=f"anilist:{media}",
            episode=episode,
            of=None,
            airs_at=datetime(2026, 11, 1, 9, 0, tzinfo=UTC) + timedelta(days=episode),
            picture=legacy_picture(
                url=f"asset://anilist/{media}-cover.jpg",
                credit="AniList",
                px_w=460,
                px_h=652,
                focus_x=0.38,
                focus_y=0.28,
            ),
            banner=legacy_picture(
                url=f"asset://anilist/{media}-banner.jpg",
                credit="AniList",
                px_w=1900,
                px_h=400,
            ),
            colour=hues[media],
            relations=relations,
        )

    return (
        row(PARENT, 9, TITLE, (EntryRelation(relation_type="SIDE_STORY", media_id=CHILD),)),
        row(
            CHILD,
            8,
            "Maomao no Hitorigoto 3rd Season",
            (EntryRelation(relation_type="PARENT", media_id=PARENT),),
        ),
        row(179876, 7, "Nia Liston: The Merciless Maiden", ()),
        row(206949, 8, "Fool Night", ()),
        row(213457, 12, "DARK MACHINE THE ANIMATION", ()),
    )


def _compose() -> Any:
    # B1a's desk split: `episode` claims the Anime room, `video` claims YouTube. The adapter
    # makes an AniList airing row an `episode` item (facts/adapters/anilist.py:111), so the
    # fixture states the series and the episode the real pair carries.
    item = facts(
        "i1",
        kind="episode",
        title=TITLE,
        minutes=10,
        picture=False,
        series=TITLE,
        series_id=f"anilist:{PARENT}",
        episode=9,
    )
    item = item.model_copy(
        update={
            "shape": "programme",
            "entries": _entries(),
            "lead_colour": "#e4a128",
        }
    )
    plan = make_plan(
        edition(item, source_desks={"src1": "watching"}),
        cut_rule=HOUSE_RULE,
        style=load_style(),
    )
    return compose_plans(
        style=load_style(), editorial=plan, facts={"i1": item}, frames=("a4", "phone")
    )


def _primitives(plans: Any, frame: str, *, first_page: bool = False) -> list[Any]:
    """The frame's primitives, or only the sheet the form drew.

    A desk's composition draws its own pages and the paper keeps its cover (G17), so the
    first page a reader meets is no longer the drawn sheet: the sheet is the first page a
    form mark stands on.
    """
    pages = plans.page_plans[frame].pages
    if first_page:
        pages = [
            next(
                page
                for page in pages
                if any((one.group_id or "").startswith("franchise:") for one in page.primitives)
            )
        ]
    return [primitive for page in pages for primitive in page.primitives]


def test_the_parent_relation_names_one_franchise_in_facts() -> None:
    """Identity comes from the stated PARENT edge, never from either title string."""
    child = _entries()[1]
    assert canonical_id(child.series_id, child.relations) == FRANCHISE
    parent = _entries()[0]
    assert canonical_id(parent.series_id, parent.relations) == FRANCHISE
    assert catalog_key(cast(Any, child)) == (FRANCHISE, 8, None)


def test_the_banner_builds_the_lead_and_every_follower_row() -> None:
    """One dark ground: the sky leads, each banner below is its own row's ground."""
    style = load_style()
    for frame in style.frames:
        primitives = _primitives(_compose(), frame.frame_id, first_page=True)
        ground = [p for p in primitives if p.type == "picture" and p.role == "ground"]
        assert ground, f"{frame.frame_id}: no banner ground picture"
        banner = ground[0]
        assert banner.src.endswith("195516-banner.jpg")
        assert banner.y_px == 0
        assert banner.w_px == frame.width_px
        assert banner.picture_scale is not None
        assert banner.picture_scale.native_px == (1900, 400)
        assert banner.picture_scale.role == "ground"
        assert banner.picture_scale.treatment == "scrim"
        assert banner.picture_scale.fit == "cover"
        rows = [
            p
            for p in primitives
            if p.type == "picture" and p.role == "ground" and p.slot == "follower"
        ]
        assert len(rows) == (1 if frame.frame_id == "phone" else 2), (
            f"{frame.frame_id}: follower rows do not carry their banners"
        )
        assert all(p.y_px > 0 and p.w_px == frame.width_px for p in rows)


def test_one_franchise_prints_one_band_with_the_parents_title() -> None:
    """The two language titles of one PARENT group share one block and one mark."""
    for frame in ("a4", "phone"):
        primitives = _primitives(_compose(), frame)
        titles = [p for p in primitives if p.role == "title" and p.slot == "lead"]
        lead = " ".join(line.text for p in titles for line in p.lines)
        assert "Apothecary" in lead and "Diaries" in lead
        marks = [p.franchise_id for p in primitives if p.franchise_id == FRANCHISE]
        assert len(marks) == 1, f"{frame}: parent title printed {len(marks)} times"


def test_the_display_numeral_cuts_the_art_and_stays_inside_the_frame() -> None:
    """The numeral names the same show's art, and a fill needs a measured contrast.

    This rig's art carries no measured palette, so no fill may claim it: the numeral
    keeps its show's picture as its art, states why the fill is refused, and stays
    inside the frame. A measured bright picture keeps its fill (release-page port).
    """
    style = load_style()
    for frame in style.frames:
        primitives = _primitives(_compose(), frame.frame_id, first_page=True)
        numerals = [p for p in primitives if p.role == "numeral"]
        assert len(numerals) == 1, f"{frame.frame_id}: follower numerals compete with the lead"
        lead = numerals[0]
        assert lead.slot == "lead"
        assert lead.src in {"asset://anilist/195516-cover.jpg", "asset://anilist/195516-banner.jpg"}
        assert lead.form is not None and lead.form.fill_reason is not None
        assert lead.form.fill_reason.code == "numeral.contrast_low"
        assert lead.form.fill_src is None
        assert lead.form.cross and lead.form.monumental
        assert lead.form.fill_fallback is not None and lead.form.fill_fallback.edge_px > 0
        assert lead.x_px >= 0 and lead.x_px + lead.w_px <= frame.width_px
        assert lead.h_px > 120, f"{frame.frame_id}: lead numeral only {lead.h_px}px tall"
        assert max(n.y_px + n.h_px for n in numerals) <= frame.height_px


def test_the_phone_title_does_not_wrap_one_word_per_line() -> None:
    """Below the cover, the full measure holds the lead title in one readable line."""
    primitives = _primitives(_compose(), "phone")
    titles = [p for p in primitives if p.role == "title" and p.slot == "lead"]
    lines = [line.text for p in titles for line in p.lines]
    assert len(lines) >= 1
    assert min(len(line.split()) for line in lines) >= 2, lines
    assert sum(len(line) for line in lines) / len(lines) >= 12, lines


def test_the_masthead_and_type_ladder_match_r7() -> None:
    """The movement's head states the section; the lead title uses r7's two cuts.

    The paper's NAME is not in this head. The owner ruled on 2026-11-30 23:37 that the
    **masthead is the cover's alone** (`engine-foundations-plan.md:693`), and
    `docs/art-direction.md:112` states the rule for the page: "Each movement opens on a
    page that states it: the section flag on the first page, a thin running head after
    (§13, masthead on the cover only)". This test pinned r7's name-over-the-figure, which
    that ruling superseded; it asserts the law instead, and
    `test_the_masthead_prints_on_the_cover_only` holds the rest of it.
    """
    style = load_style()
    a4 = _primitives(_compose(), "a4", first_page=True)
    mastheads = [p for p in a4 if p.role == "masthead"]
    assert len(mastheads) == 1, "a movement's first page states its section once"
    flag = mastheads[0]
    # The section flag, set in the style's own flag row and standing in the page's head,
    # left of the measure: the movement's opening statement, not the paper's nameplate.
    row = style.types["marquee.flag"]
    assert flag.cut == row.cut, "the section flag is not set in the style's flag row"
    assert flag.size_px == row.size_px
    frame_a4 = next(one for one in style.frames if one.frame_id == "a4")
    assert flag.x_px < frame_a4.margin_left_px, "the flag stands in the head, not the measure"
    assert flag.y_px < frame_a4.margin_top_px
    assert "The Daily Tea" not in " ".join(line.text for line in flag.lines), (
        "the paper's name is in a body page's head: art-direction §112, masthead on the cover only"
    )
    titles = [p for p in a4 if p.role == "title" and p.slot == "lead"]
    assert titles, "the lead prints no title"
    assert 36 <= titles[0].size_px <= 42, "a long title steps down, never clips"
    # The ladder never grows down the page: each later lead title is the same size or smaller.
    assert all(one.size_px <= titles[0].size_px for one in titles[1:])

    phone = _primitives(_compose(), "phone", first_page=True)
    phone_titles = [p for p in phone if p.role == "title" and p.slot == "lead"]
    assert phone_titles and all(p.x_px == 16 for p in phone_titles)
    # The marquee's hero is one wide sky with no cover plate: its title stands at the art's
    # foot (the align_anchor the layer reads), so it never rides the head at the top.
    assert phone_titles[0].y_px >= 200, "the phone title sits at the hero's foot"


def test_the_masthead_prints_on_the_cover_only() -> None:
    """The paper's nameplate is the cover's alone; a body page opens with its section flag.

    Owner ruling 2026-11-30 23:37 (`engine-foundations-plan.md:693`, "masthead cover only")
    and `docs/art-direction.md:112` (§13): the masthead prints on the cover; every movement
    opens on a page that states its section with the section flag, and a later page of the
    same movement carries a thin running head. The invariant is checked on the plans the
    composer returned, not on the composition's record, so a shape or a desk form that
    reprints the nameplate fails here.
    """
    style = load_style()
    nameplate = style.types["marquee.masthead"]
    flag = style.types["marquee.flag"]
    plans = _compose()
    named: list[int] = []
    moved: list[tuple[int, str]] = []
    for frame in ("a4", "phone"):
        for page in plans.page_plans[frame].pages:
            for primitive in page.primitives:
                if primitive.role != "masthead":
                    continue
                if page.role == "cover":
                    named.append(page.n)
                    continue
                if primitive.cut == nameplate.cut and primitive.size_px == nameplate.size_px:
                    moved.append((page.n, frame))
                    continue
                assert primitive.cut == flag.cut, (
                    f"{frame} p{page.n}: a body page's head is neither the section flag nor "
                    f"the running head (cut {primitive.cut!r})"
                )
    assert named, "the cover prints no nameplate: the masthead has nowhere lawful to stand"
    assert not moved, (
        f"the nameplate prints on a body page at {moved}: art-direction §112 says masthead "
        "on the cover only"
    )


def test_each_show_takes_its_own_measured_palette_into_the_marks() -> None:
    """The night behind a band comes from that show's art, not one house navy."""
    plans = _compose()
    for frame in ("a4", "phone"):
        primitives = _primitives(plans, frame, first_page=True)
        nights = {
            p.form.night for p in primitives if p.form is not None and p.form.night is not None
        }
        assert len(nights) >= 2, f"{frame}: every band shares one flat colour"
        ground = next(p for p in primitives if p.type == "picture" and p.role == "ground")
        assert ground.form is not None and ground.form.feather_px >= 40
        assert ground.form.scrim_px > 0


def test_palette_and_arrangement_are_rules_over_typed_facts() -> None:
    """A portrait-only lead and a wide banner choose different arrangements, with reasons."""
    from app.curated.contracts.common import contrast_ratio
    from app.curated.flow.form_method import arrange, chord_of, ground_of

    style = load_style()
    frame = next(f for f in style.frames if f.frame_id == "a4")
    direction = make_plan(
        edition(
            facts("i1", kind="video", title=TITLE, minutes=10, picture=False).model_copy(
                update={"shape": "programme", "entries": _entries()}
            ),
            source_desks={"src1": "watching"},
        ),
        cut_rule=HOUSE_RULE,
        style=style,
    ).art.forms[0]
    lead = _entries()[0]
    assert ground_of(lead).code == "art.sky.banner"
    portrait = lead.model_copy(update={"banner": None})
    assert ground_of(portrait).code == "art.sky.colour_field"
    assert lead.picture is not None
    wide_cover = lead.model_copy(
        update={
            "banner": None,
            "picture": lead.picture.model_copy(update={"px_w": 1600, "px_h": 500}),
        }
    )
    assert ground_of(wide_cover).code == "art.sky.cover"
    chord = chord_of(lead, direction, night=house_night(style))
    assert contrast_ratio(chord.night, chord.ink) >= direction.palette.contrast_floor
    assert contrast_ratio(chord.night, chord.accent) >= direction.palette.contrast_floor
    for count in (1, 5, 13):
        groups = [(f"g{i}", [lead]) for i in range(count)]
        choice = arrange(groups, frame, direction.plane.floor_px)
        assert choice.reason.kind == "art" and choice.reason.code == choice.code
        assert choice.reason.params["shows"] == count
