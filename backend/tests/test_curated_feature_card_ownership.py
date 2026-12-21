"""An article card and its body must cross a page ownership boundary together."""

from app.curated.flow.book import cuts_for
from app.curated.flow.columns import Item
from app.curated.flow.feature_sections import _card_of
from app.curated.flow.pour.pour_membership import own_end
from app.curated.flow.section_types import Built
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts
from tests.test_curated_pour import at, box, section


def test_another_articles_card_does_not_end_the_previous_articles_page() -> None:
    style = load_style()
    frame = next(frame for frame in style.frames if frame.frame_id == "a4")
    item = facts("next-story", title="The next story belongs with its own opening")
    state = Built(
        style=style,
        plan=edit(edition(item)),
        facts={item.item_id: item},
        cuts=cuts_for(style),
        frame_width=frame.content_px,
        column_width=frame.columns_px[0],
        gutter_px=frame.gutter_px,
        scale=0.0,
    )
    card = _card_of(state, item, "preview")
    assert card
    body = Item(kind="line", height_px=24, group_id="body:0", item_id=item.item_id)
    assert own_end([*card, body], 0, "previous-story") == 0
    next_card = Item(kind="box", height_px=60, group_id="card", item_id="third-story")
    assert own_end([*card, body, next_card], 0, "") == len(card) + 1


def test_pour_moves_next_card_and_body_off_previous_reading_page() -> None:
    previous = box(120, item_id="previous", group_id="body:0")
    card = box(80, item_id="next", group_id="card", keep_with=1)
    body = box(120, item_id="next", group_id="body:0")
    pages = at(section(previous, card, body)).pages
    locations = {
        item_id: {page.n for page in pages if any(p.item_id == item_id for p in page.primitives)}
        for item_id in ("previous", "next")
    }
    assert locations["previous"] and locations["next"]
    assert locations["previous"].isdisjoint(locations["next"])
    card_pages = {page.n for page in pages if any(p.group_id == "card" for p in page.primitives)}
    body_pages = {
        page.n
        for page in pages
        if any(p.item_id == "next" and p.group_id == "body:0" for p in page.primitives)
    }
    assert card_pages <= body_pages
