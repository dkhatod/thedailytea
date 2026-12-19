"""A sparse wall starts at the content top instead of centering its head in air."""

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.edition_plan import make_plan
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition
from tests.wall_fixtures import FORM_DESK, videos, walled_style


@pytest.mark.parametrize("desk_id", ["clips", "screenroom"])
def test_sparse_wall_head_starts_at_content_top(desk_id: str) -> None:
    desk = {key: value for key, value in FORM_DESK.items() if key != "code"}
    desk.update(id=desk_id, section=desk_id)
    style = walled_style(desk)
    items = videos(2)
    editorial = make_plan(
        edition(*items, source_desks={"src1": desk_id}), cut_rule=HOUSE_RULE, style=style
    )
    paper = compose_plans(
        style=style, editorial=editorial, facts={item.item_id: item for item in items}
    ).lead_frame
    wall = next(
        page
        for page in paper.pages
        if any(str(item.group_id or "").startswith("wall:") for item in page.primitives)
    )
    head = next(item for item in wall.primitives if item.role == "label" and not item.group_id)
    frame = next(frame for frame in style.frames if frame.frame_id == "a4")
    assert head.y_px == frame.margin_top_px
