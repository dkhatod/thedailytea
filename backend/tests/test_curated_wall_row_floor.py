"""The contact sheet's row floor is a WallSpec row, not a Python constant.

The sheet refuses to squeeze a row below `WallSpec.row_floor_share` of its wanted height and
sends its frames to the band at the foot instead. The default 0.62 preserves the page the old
constant printed; changing only the row moves two desks on both frames, and a share outside the
contract is refused when the style loads.
"""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.page_plan import Page
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.contracts.wall_spec import WallSpec
from app.curated.editor.edition_plan import make_plan
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition
from tests.curated_picture_fixtures import stated_picture
from tests.wall_fixtures import FORM_DESK, MOODBOARD_DESK, videos, walled_style

BIG_STILL = stated_picture(
    url="https://i.ytimg.com/vi/fixture/maxresdefault.jpg",
    kind="video still",
    capacity=PictureCapacity(px_w=1280, px_h=720),
)


def _tape(kind: str, count: int) -> list[Any]:
    items = (
        videos(count, minutes=[5] * count)
        if kind == "video"
        else videos(count, desk_claim="article", words=[200] * count)
    )
    return [one.model_copy(update={"picture": BIG_STILL}) for one in items]


def _wall_pages(desk: dict[str, Any], kind: str, count: int, frame: str) -> list[Page]:
    items = _tape(kind, count)
    style = walled_style(desk)
    plan = make_plan(
        edition(*items, source_desks={"src1": desk["id"]}),
        cut_rule=HOUSE_RULE,
        style=style,
    )
    composed = compose_plans(
        style=style,
        editorial=plan,
        facts={one.item_id: one for one in items},
        frames=(frame,),
    )
    return [
        page
        for page in composed.page_plans[frame].pages
        if any(str(one.group_id or "").startswith("wall") for one in page.primitives)
    ]


def _seats(pages: list[Page]) -> list[tuple[int, int]]:
    return [
        (
            sum(
                one.type == "picture" and str(one.group_id or "").startswith("wall:")
                for one in page.primitives
            ),
            sum(
                one.type == "picture" and str(one.group_id or "").startswith("wall.strip:")
                for one in page.primitives
            ),
        )
        for page in pages
    ]


def _with_share(desk: dict[str, Any], share: float) -> dict[str, Any]:
    return {**desk, "wall": {**desk["wall"], "row_floor_share": share}}


def test_row_floor_share_defaults_to_the_old_constant_and_removes_it_from_code() -> None:
    from app.curated.flow import contact_sheet

    assert WallSpec(weight="facts.length").row_floor_share == 0.62
    assert not hasattr(contact_sheet, "ROW_FLOOR_SHARE")
    row = load_style().desk_row("youtube")
    assert row is not None and row.wall is not None and row.wall.row_floor_share == 0.62


@pytest.mark.parametrize(
    "desk,kind,frame,count,default,changed",
    [
        (FORM_DESK, "video", "a4", 9, [(8, 0)], [(6, 2)]),
        (FORM_DESK, "video", "phone", 4, [(3, 0)], [(2, 1)]),
        (MOODBOARD_DESK, "article", "a4", 15, [(8, 0), (6, 1)], [(6, 2), (6, 1)]),
        (MOODBOARD_DESK, "article", "phone", 5, [(3, 0), (2, 0)], [(2, 1), (2, 0)]),
    ],
    ids=["clips-a4", "clips-phone", "moodboard-a4", "moodboard-phone"],
)
def test_changing_only_row_floor_share_moves_two_desks_on_both_frames(
    desk: dict[str, Any],
    kind: str,
    frame: str,
    count: int,
    default: list[tuple[int, int]],
    changed: list[tuple[int, int]],
) -> None:
    default_pages = _wall_pages(desk, kind, count, frame)
    changed_pages = _wall_pages(_with_share(desk, 0.85), kind, count, frame)
    assert _seats(default_pages) == default
    assert _seats(changed_pages) == changed
    assert sum(sum(pair) for pair in _seats(changed_pages)) == sum(sum(pair) for pair in default)


def test_a_row_floor_share_outside_the_share_is_refused_at_style_load() -> None:
    for share in (0.0, -0.2, 1.01):
        with pytest.raises(ValidationError) as error:
            walled_style(_with_share(FORM_DESK, share))
        assert "row_floor_share" in str(error.value)
    row = walled_style(_with_share(FORM_DESK, 1.0)).desk_row("clips")
    assert row is not None and row.wall is not None and row.wall.row_floor_share == 1.0


def test_both_board_passes_read_the_row_floor_share(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.curated.flow.wall as wall_module
    from app.curated.flow.wall import wall

    seen: list[float] = []
    original = wall_module._board

    def spy(*args: Any, **kwargs: Any) -> Any:
        seen.append(kwargs["row_floor_share"])
        return original(*args, **kwargs)

    monkeypatch.setattr(wall_module, "_board", spy)
    style = walled_style(FORM_DESK)
    row = style.desk_row("clips")
    assert row is not None and row.wall is not None
    spec = row.wall.model_copy(update={"row_floor_share": 0.77})
    frame = next(one for one in style.frames if one.frame_id == "phone")
    items = _tape("video", 4)
    wall(
        style,
        {one.item_id: one for one in items},
        [one.item_id for one in items],
        box=(22, 94, 346, 210),
        spec=spec,
        frame=frame,
    )
    assert len(seen) >= 2 and set(seen) == {0.77}


def test_a_band_that_cannot_print_says_so_and_is_never_a_sliver() -> None:
    from app.curated.flow.contact_sheet import _board

    frames, _used, band = _board(
        [1.778] * 12,
        [720.0] * 12,
        [float(12 - index) for index in range(12)],
        (0, 0, 320, 90),
        least_px=160,
        caption_px=52,
        size_floor=0.62,
        gap_px=3,
        band_floor_px=80,
        row_floor_share=0.62,
    )
    assert band < 80, f"the sheet printed a {band} px band in a 90 px box and called it a page"
    assert all(one is None for one in frames), "a row printed in a box that holds none"
