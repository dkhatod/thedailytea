"""R3 Anime-look falsifiers: art ground, one franchise, and a monumental cut numeral.

The rows are the real 28 Nov 2026 AniList pair `195516` / `218532`; the PARENT edge
is the one the recorded AniList payload states. Red at `5c081db5`: no banner ground,
no canonical franchise grouping, and a thumbnail-sized numeral.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, cast

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.facts import Entry, EntryRelation, Picture
from app.curated.editor.dedup import catalog_key
from app.curated.editor.plan import make_plan
from app.curated.facts.franchise import canonical_id
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, facts

PARENT = 195516
CHILD = 218532
FRANCHISE = f"anilist:{PARENT}"
TITLE = "The Apothecary Diaries Season 3"


def _entries() -> tuple[Entry, ...]:
    def row(media: int, episode: int, series: str, relations: tuple[EntryRelation, ...]) -> Entry:
        return Entry(
            entry_id=f"anilist:{media}:{episode:02d}",
            series=series,
            series_id=f"anilist:{media}",
            episode=episode,
            of=None,
            airs_at=datetime(2026, 11, 1, 9, 0, tzinfo=UTC) + timedelta(days=episode),
            picture=Picture(
                url=f"asset://anilist/{media}-cover.jpg",
                credit="AniList",
                px_w=460,
                px_h=652,
                focus_x=0.38,
                focus_y=0.28,
            ),
            banner=Picture(
                url=f"asset://anilist/{media}-banner.jpg",
                credit="AniList",
                px_w=1900,
                px_h=400,
            ),
            colour="#e4a128",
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
    item = facts("i1", kind="video", title=TITLE, minutes=10, picture=False)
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


def _primitives(plans: Any, frame: str) -> list[Any]:
    return [
        primitive
        for page in plans.page_plans[frame].pages
        for primitive in page.primitives
    ]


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
        primitives = _primitives(_compose(), frame.frame_id)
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
        assert banner.picture_scale.fit == "width"
        rows = [
            p for p in primitives
            if p.type == "picture" and p.role == "ground" and p.slot == "follower"
        ]
        assert len(rows) == (1 if frame.frame_id == "phone" else 3), (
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
    """R7's cut numeral is monumental, not a thumbnail, on both devices."""
    style = load_style()
    for frame in style.frames:
        primitives = _primitives(_compose(), frame.frame_id)
        numerals = [p for p in primitives if p.role == "numeral"]
        assert len(numerals) == 1, f"{frame.frame_id}: follower numerals compete with the lead"
        lead = numerals[0]
        assert lead.slot == "lead"
        assert lead.src == "asset://anilist/195516-banner.jpg"
        assert lead.form is not None and lead.form.cross and lead.form.monumental
        assert lead.form.fill_treatment == "numeral_fill"
        assert lead.x_px >= 0 and lead.x_px + lead.w_px <= frame.width_px
        assert lead.h_px > 120, f"{frame.frame_id}: lead numeral only {lead.h_px}px tall"
        assert max(n.y_px + n.h_px for n in numerals) <= frame.height_px


def test_the_phone_title_does_not_wrap_one_word_per_line() -> None:
    """A full-width overlay keeps the lead title at r7's 12+ characters per line."""
    primitives = _primitives(_compose(), "phone")
    titles = [p for p in primitives if p.role == "title" and p.slot == "lead"]
    lines = [line.text for p in titles for line in p.lines]
    assert len(lines) >= 2
    assert min(len(line.split()) for line in lines) >= 2, lines
    assert sum(len(line) for line in lines) / len(lines) >= 12, lines


def test_the_masthead_and_type_ladder_match_r7() -> None:
    """The paper's name sits above the figure; the lead title uses r7's two cuts."""
    a4 = _primitives(_compose(), "a4")
    mastheads = [p for p in a4 if p.role == "masthead"]
    assert len(mastheads) == 1
    assert mastheads[0].x_px >= 480 and mastheads[0].size_px == 34
    assert mastheads[0].cut == "fraunces-600-opsz96"
    titles = [p for p in a4 if p.role == "title" and p.slot == "lead"]
    assert [p.size_px for p in titles[:2]] == [42, 38]

    phone = _primitives(_compose(), "phone")
    phone_titles = [p for p in phone if p.role == "title" and p.slot == "lead"]
    assert phone_titles and all(p.x_px >= 190 for p in phone_titles)
    assert phone_titles[0].y_px == 190
