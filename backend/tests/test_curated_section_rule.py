"""A section that opens on a page spent to its foot prints no rule over it (GAP-75).

The rule between two sections on one page (`flow/write.rule_primitive`) is drawn at the line the
first section ended on. A page whose stream ends within a pixel of the content foot has no line left
to give: the rule's own pixel fell past the foot, so the reader saw a hairline standing alone at the
paper's edge — the live 16 November phone. The pour now asks whether the line is inside the foot
before drawing it, and the page's own section still moves on.

This is the one case no end-to-end fixture reaches: a page has to end *within one pixel* of its
foot, which a composed day will not do on demand. `_PourSection._begin` is the seam, and the two
cases below are one data change apart — the page's own `y` — so a rule that appears or vanishes
names the parameter rather than a mock.
"""

from __future__ import annotations

from app.curated.flow.pour.pour_section import _PourSection
from app.curated.flow.pour.pour_state import _PageState
from app.curated.flow.section_types import Section
from app.curated.styles import load_style

STYLE = load_style()
FRAME = STYLE.frames[0]
TOP = FRAME.margin_top_px
BOTTOM = FRAME.height_px - FRAME.margin_bottom_px


def _opening_on(y_px: int) -> _PourSection:
    """A pour holding one page whose stream has reached `y_px`, about to open a bare section."""
    pour = _PourSection()
    pour.style = STYLE
    pour.frame = FRAME
    pour.top = TOP
    pour.bottom = BOTTOM
    pour.page = _PageState(n=1, y=y_px)
    pour.pages = [pour.page]
    pour.offset = 0
    pour.run = None
    return pour


def _section() -> Section:
    """A section with no head and no items: nothing but the rule under test can reach the page."""
    return Section(name="the next one", section_id="s-next", items=())


def test_a_page_spent_to_its_foot_opens_no_rule_over_the_next_section() -> None:
    """A full page gives the rule no room, so it draws nothing and the section moves on."""
    pour = _opening_on(BOTTOM)
    pour._begin(_section())
    assert pour.page.primitives == [], (
        f"the page is spent to its foot at {BOTTOM} px and this was drawn on it anyway"
    )


def test_a_page_with_a_line_of_room_states_the_rule_between_sections() -> None:
    """Two pixels short of the foot is room: the rule prints there, and nowhere else."""
    pour = _opening_on(BOTTOM - 2)
    pour._begin(_section())
    rules = [one for one in pour.page.primitives if one.type == "rule"]
    assert len(rules) == 1, "a page with room states the rules between its sections"
    assert rules[0].y_px == BOTTOM - 2, "the rule sits on the line the first section ended"
    assert rules[0].y_px + rules[0].h_px <= BOTTOM, "and its own pixel stays inside the foot"
