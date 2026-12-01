"""The sitting buys what the paper prints, not the source's full length."""

from __future__ import annotations

from app.curated.contracts.body_cut import BodyCut
from app.curated.contracts.common import Reason
from app.curated.editor.modes import read_cost


def test_read_cost_uses_the_chosen_cut_when_one_is_supplied() -> None:
    cut = BodyCut(
        kind="full",
        blocks=(),
        body_words=238,
        total_words=4888,
        reason=Reason(kind="editor", code="cut.at_break", params={}),
    )

    class Item:
        length = type("Length", (), {"value": 21, "unit": "read"})()

    item = Item()
    assert read_cost(item, "full", cut=cut, words_per_minute=238) == 1  # type: ignore[arg-type]
    assert read_cost(item, "full", words_per_minute=238) == 21  # type: ignore[arg-type]


def test_a_desk_s_minutes_are_the_words_its_stories_print() -> None:
    """Q1: one fact printed once — the desk's total, from the stories' own reading words."""
    from app.curated.contracts.page_plan import Page
    from app.curated.flow.desk_more_count import _shown_minutes

    def text(item: str, group: str, words: int, role: str = "body") -> dict:
        return {
            "type": "text",
            "x_px": 0,
            "y_px": 0,
            "w_px": 100,
            "h_px": 20,
            "role": role,
            "cut": "newsreader-400-opsz16",
            "size_px": 18,
            "line_px": 27,
            "item_id": item,
            "group_id": group,
            "lines": [{"text": " ".join(["word"] * words), "width_px": 80}],
        }

    page = Page.model_validate(
        {
            "n": 3,
            "role": "body",
            "section": "lead",
            "slack_px": 0,
            "primitives": [
                text("main", "body:1", 476),
                text("brief", "preview:news", 240),
                text("brief", "desk:news", 3, role="label"),
            ],
        }
    )
    # 476 + 240 words at 238 a minute = 3.0; the desk's own line is furniture, not minutes.
    assert _shown_minutes([page], ("main", "brief"), 238) == 3.0
