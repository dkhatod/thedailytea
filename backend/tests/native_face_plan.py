from __future__ import annotations

from app.curated.contracts.faces import face_cut
from app.curated.contracts.page_plan import Page, PagePlan, Primitive, TextLine
from app.curated.flow.plan_assemble import Edition, page_plan
from app.curated.styles import load_style
from tests.curated_editor_fixtures import facts


def _page(ink: str, *, item_id: str = "i1") -> Page:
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


def plan(ink: str, **item: object) -> PagePlan:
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
