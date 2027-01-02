"""The wall's measured fit: portrait frames in a readable band, captions fitted by row."""

from __future__ import annotations

from typing import Any

from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.contracts.wall_spec import WallSpec
from app.curated.flow.contact_sheet import _sheet
from app.curated.flow.stills import Still, envelope_aspect, still_of
from app.curated.flow.wall import _strip, channel_numbers, wall
from app.curated.styles import load_style
from tests.curated_picture_fixtures import stated_picture
from tests.wall_fixtures import FORM_DESK, MOODBOARD_DESK, videos, walled_style

PORTRAIT = stated_picture(
    url="https://i.ytimg.com/vi/short/maxresdefault.jpg",
    kind="video still",
    capacity=PictureCapacity(px_w=1280, px_h=720, frame=(0.342, 0.0, 0.658, 1.0)),
)
MEASURED: dict[str, Any] = {
    "caption_fit_share": 1.0,
    "caption_px_by_frame": {"a4": 64, "phone": 64},
    "portrait_floor_px": {"a4": 65, "phone": 36},
    "label_gap_px": 4,
    "strip_label_lines": 1,
    "strip_label_tracking_px": -0.4,
    "strip_fit_title": True,
    "strip_short_word": "CH {number:02d}",
}


def _measured(desk: dict[str, Any]) -> dict[str, Any]:
    return {**desk, "wall": {**desk["wall"], **MEASURED}}


def test_measured_fields_default_off_and_do_not_move_the_covers_row() -> None:
    plain = WallSpec(weight="facts.length")
    assert plain.caption_px == 52
    assert plain.caption_px_by_frame == {}
    assert plain.portrait_floor_px == {}
    assert plain.strip_label_tracking_px == 0.0
    assert plain.strip_fit_title is False
    assert plain.strip_short_word is None
    style = load_style()
    covers = [
        composition.wall
        for row in style.desks
        for composition in (row.compositions or ())
        if composition.name == "page.covers" and composition.wall is not None
    ]
    assert covers, "page.covers states its own wall row"
    assert all(spec.caption_px == 36 for spec in covers)
    assert all(
        spec.caption_px_by_frame == {}
        and spec.portrait_floor_px == {}
        and spec.strip_fit_title is False
        for spec in covers
    )
    youtube = style.desk_row("youtube")
    assert youtube is not None and youtube.wall is not None
    assert youtube.wall.portrait_floor_px == {"a4": 65, "phone": 36}


def test_a_pillarboxed_still_offers_its_content_frame_to_the_board() -> None:
    from app.curated.contracts.blocks import Picture
    from tests.curated_editor_fixtures import facts

    item = facts("pillar", kind="video", title="A portrait short", minutes=1, source="src1")
    picture = Picture(
        url="https://i.ytimg.com/vi/short/maxresdefault.jpg",
        kind="video still",
        facts=PORTRAIT.facts,
    )
    still = still_of(item.model_copy(update={"picture": picture}))
    assert still is not None
    assert still.content_px is not None and still.content_px[1] == 720
    assert envelope_aspect(still) < 0.7, envelope_aspect(still)
    legacy = Still(
        url="https://example.com/still.jpg",
        native_px=(1280, 720),
        sharpness=None,
        focus=None,
        lettering=True,
        trusted=True,
    )
    assert envelope_aspect(legacy) == 1280 / 720


def test_portrait_floor_in_the_sheet_refuses_a_sliver_row() -> None:
    aspects = [1.778, 0.561, 1.778, 0.561]
    order = list(range(len(aspects)))
    frames, _used, _count = _sheet(
        order,
        aspects,
        [720.0] * 4,
        (0, 0, 346, 695),
        hold=2,
        least_px=120,
        caption_px=52,
        row_floor_share=0.62,
        portrait_floor_px=200,
        caption_for=lambda _index, _width: 64,
    )
    assert all(one is None for one in frames), "a 200px portrait floor laid a 83px portrait frame"


def test_measured_wall_bands_portraits_with_one_line_labels_and_no_cut_titles() -> None:
    for desk, kind, count in ((FORM_DESK, "video", 11), (MOODBOARD_DESK, "article", 11)):
        style = walled_style(_measured(desk))
        row = style.desk_row(desk["id"])
        assert row is not None and row.wall is not None
        spec = row.wall
        frame = next(one for one in style.frames if one.frame_id == "phone")
        tape = videos(count, desk_claim=kind)
        tape = [
            one.model_copy(update={"picture": PORTRAIT})
            if index in (count - 3, count - 2, count - 1)
            else one
            for index, one in enumerate(tape)
        ]
        facts = {one.item_id: one for one in tape}
        drawn = wall(
            style,
            facts,
            [one.item_id for one in tape],
            box=(22, 60, 346, 724),
            spec=spec,
            frame=frame,
        )
        assert not [reason for reason in drawn.reasons if reason.code == "wall.overflow"]
        pictures = [one for one in drawn.primitives if one.type == "picture"]
        assert len(pictures) == count
        band = [one for one in pictures if str(one.group_id or "").startswith("wall.strip:")]
        assert len(band) == 3
        assert all(one.w_px >= spec.portrait_floor_px["phone"] for one in band)
        assert all(abs(one.w_px / one.h_px - 0.561) < 0.05 for one in band)
        titles = [one for one in drawn.primitives if one.type == "text" and one.role == "title"]
        for one in titles:
            assert one.item_id is not None
            full = facts[one.item_id].title or ""
            assert " ".join(line.text for line in one.lines) == full, (one.lines, full)
        labels = [
            one
            for one in drawn.primitives
            if one.type == "text"
            and one.role == "label"
            and any(line.text.strip() for line in one.lines)
        ]
        assert labels and all(len(one.lines) == 1 for one in labels)


def test_a_real_style_strip_keeps_its_floor_and_full_titles() -> None:
    from app.curated.flow.screen_furniture import size_of

    style = load_style()
    row = style.desk_row("youtube")
    assert row is not None and row.wall is not None
    spec = row.wall
    foot_px = size_of(style, spec.meta_type, fallback="row-meta") or 9
    tape = videos(3)
    tape = [
        one.model_copy(update={"picture": PORTRAIT}) if index in (1, 2) else one
        for index, one in enumerate(tape)
    ]
    reasons: list[Any] = []
    primitives, shown, _ = _strip(
        style,
        tape,
        foot_px=foot_px,
        channels=channel_numbers(tape),
        box=(22, 701, 346, 140),
        top=701,
        height_px=140,
        spec=spec,
        reason=reasons,
        portrait_floor_px=36,
    )
    assert shown == 3
    titles = [one for one in primitives if one.type == "text" and one.role == "title"]
    assert len(titles) == 3
    assert all(not " ".join(line.text for line in one.lines).endswith("…") for one in titles)
    labels = [
        one
        for one in primitives
        if one.type == "text"
        and one.role == "label"
        and "CH " in " ".join(line.text for line in one.lines)
    ]
    assert len(labels) == 3 and all(len(one.lines) == 1 for one in labels)
