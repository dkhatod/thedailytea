"""The contrast rules: every word reads, and every Look has two grounds (ADR-0088 §6c).

`text_contrast` reads what the plan states — the page's ground, the primitive's tone and its
size — and never re-derives a colour. `look_contrast` reads the Looks themselves, so a Look
whose sheet cannot hold its accent is refused before a page is composed. `stock_not_paper`
refuses a Look whose cover and inner page are the same ground (§6d).

What makes the rule worth having is the day the palette was written: Paper's light gold is
1.69:1 on the cream sheet, Daylight's accent 3.61:1, Quiet's 4.07:1. Each of those is a test
below, with a plan or a Look that must fail beside one that must pass.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.common import contrast_ratio
from app.curated.contracts.page_plan import Primitive
from app.curated.critic import contrast
from tests.test_curated_critic_fixture import (
    LEFT,
    STYLE,
    TOP,
    page,
    palette_of,
    picture,
    rule,
    text,
    world_of,
)

#: The Paper Look's resolved colours: a dark cover, the cream inner sheet.
DARK = "#31423a"
GOLD = "#e0b26a"
DEEP_GOLD = "#876223"
CREAM = "#f2eee4"
INK = "#1b221f"

PAPER_PALETTE = palette_of(
    stock=DARK,
    accent=GOLD,
    accent_paper=DEEP_GOLD,
    paper=CREAM,
    ink=INK,
    chalk="#efe9db",
    soft="#60635e",
    muted_stock="#a9b0a5",
)

#: Today's Daylight accent: the wrong gold, before the owner's text-safe one lands.
DAYLIGHT_GOLD = "#9c7538"


def test_text_contrast_passes_a_page_of_readable_ink() -> None:
    """The ordinary page: the paper's ink on the cream sheet, 13.99:1."""
    world = world_of([page(1, [text(LEFT, TOP)])], palette=PAPER_PALETTE)
    assert contrast.text_contrast(world.context) == []


def test_text_contrast_reports_the_light_gold_on_the_cream_sheet() -> None:
    """Paper's light gold is 1.69:1 on cream: the defect the owner's split fixes (§6c)."""
    label = text(LEFT, TOP, role="label", tone="accent")
    unsplit = PAPER_PALETTE.model_copy(update={"accent_paper": None})
    world = world_of([page(1, [label])], palette=unsplit)
    rows = contrast.text_contrast(world.context)

    assert [row.code for row in rows] == ["text_contrast.below_floor"]
    assert rows[0].page == 1
    assert rows[0].params == {
        "ratio": pytest.approx(1.69, abs=0.01),
        "floor": 4.5,
        "fg": GOLD,
        "bg": CREAM,
        "size_px": 15,
        "role": "label",
    }


def test_text_contrast_reads_the_sheet_accent_on_the_sheet() -> None:
    """The plan states both accents; the rule measures the one a reader sees (§6c)."""
    label = text(LEFT, TOP, role="label", tone="accent")
    world = world_of([page(1, [label])], palette=PAPER_PALETTE)
    assert contrast.text_contrast(world.context) == []


def test_text_contrast_measures_a_stocked_page_against_the_stock() -> None:
    """The light gold on the cover's dark stock is 5.45:1, so the cover is not refused."""
    label = text(LEFT, TOP, role="label", tone="accent")
    ink = text(LEFT, TOP + 40, tone="ink")
    world = world_of([page(1, [label, ink], stock=True)], palette=PAPER_PALETTE)
    assert contrast.text_contrast(world.context) == [], "chalk and the stock gold both read"


def test_text_contrast_allows_display_size_at_three_to_one() -> None:
    """WCAG 1.4.3: 24 px and over may sit at 3:1; a 23 px line may not."""
    accent = palette_of(
        stock=DARK, accent=DAYLIGHT_GOLD, paper=CREAM, ink=INK, chalk="#efe9db", soft="#5b6e57"
    )
    big = text(LEFT, TOP, role="label", tone="accent", size=24, h=48)
    assert contrast.text_contrast(world_of([page(1, [big])], palette=accent).context) == []

    small = text(LEFT, TOP, role="label", tone="accent", size=23, h=24)
    rows = contrast.text_contrast(world_of([page(1, [small])], palette=accent).context)
    assert [row.code for row in rows] == ["text_contrast.below_floor"]
    assert rows[0].params["floor"] == 4.5
    assert rows[0].params["ratio"] == pytest.approx(3.61, abs=0.01)


def test_text_contrast_reads_the_muted_slot_the_plan_states() -> None:
    """A muted part is measured in `soft`: the reader's 0.62 muted ink was 4.34:1."""
    old = palette_of(stock=DARK, accent=GOLD, paper=CREAM, ink=INK, chalk="#efe9db", soft="#6d706a")
    body = text(LEFT, TOP, tone="soft")
    rows = contrast.text_contrast(world_of([page(1, [body])], palette=old).context)
    assert [row.code for row in rows] == ["text_contrast.below_floor"]
    assert rows[0].params["fg"] == "#6d706a"

    fixed = palette_of(
        stock=DARK, accent=GOLD, paper=CREAM, ink=INK, chalk="#efe9db", soft="#60635e"
    )
    assert contrast.text_contrast(world_of([page(1, [body])], palette=fixed).context) == []


def test_text_contrast_measures_the_pages_own_quiet_ink_not_the_editions() -> None:
    """A page in a department's Look prints that Look's mute; the edition's would pass it.

    The law's number (art-direction §2, 4.5:1) is about the colour a reader sees. G39: a page
    whose own `soft` is the 62 % mix (4.34:1) was measured against the edition's 68 % mute
    (5.26:1) and passed, because this rule read the plan's palette (found 2 December).
    """
    body = text(LEFT, TOP, tone="soft")
    # The edition prints the readable mute; this page prints 62 % of its ink.
    world = world_of(
        [page(1, [body]).model_copy(update={"palette": palette_of(paper=CREAM, soft="#6d706a")})],
        palette=palette_of(paper=CREAM, ink=INK, soft="#60635e"),
    )
    rows = contrast.text_contrast(world.context)
    assert [row.code for row in rows] == ["text_contrast.below_floor"]
    assert rows[0].params["fg"] == "#6d706a"

    honest = world_of(
        [page(1, [body]).model_copy(update={"palette": palette_of(paper=CREAM, soft="#60635e")})],
        palette=palette_of(paper=CREAM, ink=INK, soft="#60635e"),
    )
    assert contrast.text_contrast(honest.context) == []


def test_text_contrast_reads_the_stock_mute_on_a_stocked_page() -> None:
    """A cover credit is muted from the stock's chalk, so the plan states `muted_stock`."""
    credit = text(LEFT, TOP, role="credit", tone="soft")
    world = world_of([page(1, [credit], stock=True)], palette=PAPER_PALETTE)
    assert contrast.text_contrast(world.context) == [], "the stated stock mute reads"

    stale = PAPER_PALETTE.model_copy(update={"muted_stock": "#60635e"})
    rows = contrast.text_contrast(world_of([page(1, [credit], stock=True)], palette=stale).context)
    assert [row.code for row in rows] == ["text_contrast.below_floor"]
    assert rows[0].params["fg"] == "#60635e"


def test_text_contrast_skips_rules_pictures_and_marks() -> None:
    """A hairline and a picture carry no word a reader must read (§6c)."""
    marks = Primitive(
        type="marks",
        x_px=LEFT,
        y_px=TOP + 80,
        w_px=60,
        h_px=12,
        role="marks",
        marks_filled=1,
        marks_of=3,
    )
    primitives = [rule(LEFT, TOP + 40), picture(LEFT, TOP + 60, 120, 80), marks]
    world = world_of([page(1, primitives)], palette=PAPER_PALETTE)
    assert contrast.text_contrast(world.context) == []


def test_text_contrast_reads_a_primitive_that_states_no_tone_as_ink() -> None:
    """`flow/block_parts.py` writes every text tone; a plan that omits one still reads as ink."""
    bare = text(LEFT, TOP, tone="ink").model_copy(update={"tone": None})
    world = world_of([page(1, [bare])], palette=PAPER_PALETTE)
    assert contrast.text_contrast(world.context) == []


def test_every_look_has_two_grounds() -> None:
    """Daylight's sand stock is not its alabaster paper (§6d)."""
    world = world_of([page(1, [text(LEFT, TOP)])], palette=PAPER_PALETTE)
    assert contrast.stock_not_paper(world.context) == []


def test_stock_not_paper_refuses_a_look_whose_stock_is_its_paper() -> None:
    """The defect Daylight shipped with: the cover and the inner page are one ground."""
    paper = STYLE.tokens.colours["paper"]
    daylight = next(look for look in STYLE.looks if look.look_id == "daylight")
    same = daylight.model_copy(update={"stock": paper, "paper": paper})
    style = STYLE.model_copy(
        update={"looks": [same, *(one for one in STYLE.looks if one.look_id != "daylight")]}
    )
    world = world_of([page(1, [text(LEFT, TOP)])], palette=PAPER_PALETTE, style=style)

    rows = contrast.stock_not_paper(world.context)
    assert [row.code for row in rows] == ["stock_not_paper.stock_equals_paper"]
    assert rows[0].params == {"look_id": "daylight", "stock": paper, "paper": paper}


def test_look_contrast_reports_the_sheet_accent_the_style_cannot_read() -> None:
    """Paper's light gold on the cream sheet: the rule that would have caught the palette."""
    bare = STYLE.model_copy(
        update={"looks": [look.model_copy(update={"accent_paper": None}) for look in STYLE.looks]}
    )
    world = world_of([page(1, [text(LEFT, TOP)])], palette=PAPER_PALETTE, style=bare)
    rows = contrast.look_contrast(world.context)

    # Watch borrows its art chord's light gold and the showroom's room is lit by the same light
    # gold; on the cream sheet that hue cannot set a word, so both keep a deep `accent_paper`
    # (the ledger prints in it). The house Looks use deep gold.
    assert [(row.code, row.params["look_id"]) for row in rows] == [
        ("look_contrast.look_unreadable", "watch"),
        ("look_contrast.look_unreadable", "showroom"),
    ]
    watch = rows[0]
    assert watch.params["surface"] == "paper"
    assert watch.params["fg"] == "#c9b27a"
    assert watch.params["ratio"] < 4.5


def test_look_contrast_passes_the_styles_own_sheet_accents() -> None:
    """Every Look in the style states a sheet accent that reads on its sheet (§6c)."""
    world = world_of([page(1, [text(LEFT, TOP)])], palette=PAPER_PALETTE)
    assert contrast.look_contrast(world.context) == []


def test_look_contrast_measures_the_look_own_paper() -> None:
    """Daylight prints on its alabaster paper, not the House cream (§6d, two grounds)."""
    daylight = next(look for look in STYLE.looks if look.look_id == "daylight")
    assert daylight.paper is not None
    assert daylight.paper != STYLE.tokens.colours["paper"]
    assert contrast_ratio(daylight.accent_paper or daylight.accent, daylight.paper) >= 4.5


def test_a_style_with_no_looks_earns_nothing() -> None:
    """The additive field: a style that names no Look keeps the old colour option."""
    style = STYLE.model_copy(update={"looks": []})
    world = world_of([page(1, [text(LEFT, TOP)])], palette=PAPER_PALETTE, style=style)
    assert contrast.look_contrast(world.context) == []
    assert contrast.stock_not_paper(world.context) == []
