"""Every wall screen names its clip at the readable title floor (blind issue-03)."""

from __future__ import annotations

from app.curated.flow.screen_furniture import cell_caption
from app.curated.flow.wall import wall
from tests.wall_fixtures import FORM_DESK, videos, walled_style


def test_every_wall_screen_prints_its_title_at_the_read_floor() -> None:
    """A screen keeps its title at the floor, dropping to title alone before channel-only."""
    style = walled_style(FORM_DESK)
    row = style.desk_row("clips")
    assert row is not None and row.wall is not None
    frame = next(one for one in style.frames if one.frame_id == "phone")
    tape = videos(11, minutes=[61, 45, 29, 28, 14, 12, 12, 2, 2, 1, 1])
    drawn = wall(
        style,
        {one.item_id: one for one in tape},
        [one.item_id for one in tape],
        box=(22, 94, 346, 650),
        spec=row.wall,
        frame=frame,
    )
    pictures = {
        one.item_id
        for one in drawn.primitives
        if one.type == "picture" and str(one.group_id or "").startswith("wall:")
    }
    titles = [
        one
        for one in drawn.primitives
        if one.type == "text"
        and one.role == "title"
        and str(one.group_id or "").startswith("wall:")
    ]
    floor = int(style.types["label"].size_px or 11)
    assert pictures, "the wall printed no screens"
    missing = pictures - {one.item_id for one in titles}
    assert not missing, f"{len(missing)} wall screens print no title"
    assert all(one.size_px is not None and one.size_px >= floor for one in titles)
    assert all(" ".join(line.text for line in one.lines).strip() for one in titles)


def test_a_wall_caption_never_strands_a_one_word_last_line() -> None:
    """Balanced caption wrapping keeps every tail with a word beside it (C1)."""
    style = walled_style(FORM_DESK)
    row = style.desk_row("clips")
    assert row is not None and row.wall is not None
    item = videos(1)[0].model_copy(
        update={"title": "Couple\u2019s DIY-Renovated 40sqm/431sqft Amsterdam Home"}
    )
    tails = []
    for width in range(120, 320, 8):
        for height in (100, 118, 130):
            _size, lines, _cut, mode = cell_caption(style, item, width, height, row.wall)
            if mode == "channel" and len(lines) > 1 and len(lines[-1].split()) == 1:
                tails.append((width, height, lines))
    assert not tails, tails
