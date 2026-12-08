"""An item board replaces only its own material on pages shared with another desk."""

from app.curated.contracts.page_plan import Page, Primitive
from app.curated.flow.composition_items import _without_items


def test_a_shared_page_keeps_another_desks_material() -> None:
    def ink(item: str, desk: str) -> Primitive:
        return Primitive(
            type="rule",
            role="rule",
            x_px=0,
            y_px=0,
            w_px=10,
            h_px=1,
            item_id=item,
            group_id=f"rundown:desk:{desk}:{item}",
        )

    shared = Page(
        n=3,
        role="body",
        slack_px=0,
        rids=["recipe", "story"],
        primitives=[ink("recipe", "practical"), ink("story", "news")],
    )
    other = shared.model_copy(update={"n": 4, "desk": "news"})
    cleaned = _without_items([shared, other], "practical", {"recipe"})
    assert cleaned[0].rids == ["story"]
    assert [part.item_id for part in cleaned[0].primitives] == ["story"]
    assert cleaned[1] == other, "a different desk's own page is untouched"
