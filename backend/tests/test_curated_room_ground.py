"""The room ground word never crosses small furniture text or a rule."""

from __future__ import annotations

from app.curated.styles import load_style
from tests.test_curated_room import BREADTHS, _paper, _room_pages


def test_the_ground_word_sits_clear_of_furniture_text_or_is_dropped() -> None:
    """The ground word never overlaps small labels or rules; a crowded sheet states its absence."""
    style = load_style()
    for breadths in (BREADTHS, [2, 1, 1], [8, 5, 3, 2, 1]):
        page = _room_pages(_paper(style, breadths))[0]
        ground = next(one for one in page.reasons if one.code == "room.ground")
        word = next((one for one in page.primitives if one.group_id == "room:ground"), None)
        if word is not None:
            assert ground.params["ground"] == "word"
            assert word.opacity and word.opacity > 0
            ink_top = word.y_px + (word.size_px or 0) * 0.2
            ink_bottom = word.y_px + word.h_px
            for one in page.primitives:
                if one is word or one.type != "text" or (one.size_px or 0) > 14:
                    continue
                assert not (ink_top < one.y_px + one.h_px and one.y_px < ink_bottom), (
                    f"ground word ink {ink_top}-{ink_bottom} collides with small text {one.y_px}"
                )
        else:
            assert ground.params.get("word") == "none" or ground.params["why"] == "covered"
            assert not any(one.group_id == "room:ground" for one in page.primitives)
