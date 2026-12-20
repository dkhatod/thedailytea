"""The contrast rules: every word a page prints reads, and every Look has two grounds.

ADR-0088 §6c and §6d (owner decisions, 22 November 2026). Three rules live here, each a
function from the critic's `Context` to the findings it earns:

- `text_contrast` judges every text primitive on the page it sits on: the plan's ground (the
  stock of a stocked page, else the paper), the palette slot its tone names, and its size.
  WCAG 1.4.3 asks 4.5:1 of text and 3:1 at 24 px and over.
- `look_contrast` judges the Looks before a page exists: the accent on the Look's stock and
  `Look.accent_paper` on the Look's own sheet (`Look.paper`, else the style's paper). It is
  the rule that would have caught Paper at 1.69:1, Daylight at 3.61:1 and Quiet at 4.07:1
  on the day the palette was written.
- `stock_not_paper` refuses a Look whose cover and inner page print one ground (§6d).

Nothing here re-derives a colour the plan can state: the tone is `flow/block_parts.py`'s, the
palette is the style's. This is also why the reader's muted ink had to become a slot: while
`Page.svelte` derives it, a rule here reads `ink` and passes 13.99:1 on a 4.34:1 mute.
"""

from __future__ import annotations

from app.curated.contracts.art import ArtRules
from app.curated.contracts.common import Reason, contrast_ratio, luminance
from app.curated.contracts.page_plan import Palette
from app.curated.contracts.style import Look, Style

from .rules.rule_finding import Context, RuleRow

#: WCAG 1.4.3: the floor for text, and the floor a display size may take instead. A style
#: states the paper's own numbers (`contracts/art.py`); these are the law's defaults, kept for
#: the Looks, which are judged before a frame exists and so before a style row is read twice.
TEXT_FLOOR = 4.5
DISPLAY_FLOOR = 3.0

#: The size at which WCAG counts a face as display type.
DISPLAY_PX = 24

#: The primitive types that print a word a reader reads. A rule, a mark and a picture are
#: geometry: WCAG asks 3:1 only of a mark the content needs (1.4.11).
TEXT_TYPES = ("text", "rows")


def _finding(code: str, page: int | None = None, **params: object) -> RuleRow:
    """One finding, with the reason the contract wants (`kind` = a recorded limit)."""
    return RuleRow(Reason(kind="limit", code=code, params=params), page)  # type: ignore[arg-type]


def _text_colour(palette: Palette, tone: str, background: str, *, stocked: bool) -> str | None:
    """The colour a tone draws on this ground, or `None` for a slot the palette lacks.

    A tone is a role, not one hex: the page states both the ink that reads on its stock
    (`chalk`) and the accent that reads on its sheet (`accent_paper`), and the reader picks
    by the ground (`Page.svelte`'s `textColourOn` and `accentOn`). The rule picks the same
    way so it measures the colour a reader sees; it derives no colour of its own.
    """
    dark = luminance(background) < 0.5
    if tone in ("ink", "chalk"):
        return palette.chalk if dark else palette.ink
    if tone == "accent":
        if not dark and palette.accent_paper is not None:
            return palette.accent_paper
        return palette.accent
    if tone == "soft" and stocked and palette.muted_stock is not None:
        return palette.muted_stock
    return getattr(palette, tone, None)


def _floor(size_px: float, art: ArtRules) -> float:
    """The floor this size must clear: 3:1 at display size, 4.5:1 below it.

    The numbers are the style's (`styles/magazine/art.json`): a paper that sets its own floors
    for its own presses changes a row, and both this rule and the art judge follow it.
    """
    return art.display_floor if size_px >= art.display_px else art.text_floor


def _look_paper(look: Look, style: Style) -> str:
    """The inner sheet a Look prints on: its own `paper`, else the style's token."""
    return look.paper or style.tokens.colours.get("paper", "#ffffff")


def text_contrast(ctx: Context) -> list[RuleRow]:
    """Every text primitive under its floor on the ground it prints on.

    The palette is the *page's*: a department prints its own Look and a page that took its
    article's accent prints that ink, so the edition's slots would measure a colour the reader
    never draws. G39's quiet ink was passed this way: a page's own 62 % mute at 4.34:1 was
    measured against the edition's 68 % mute at 5.26:1 (found 2 December).
    """
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        palette = page.palette or ctx.plan.palette
        background = palette.stock if page.stock else palette.paper
        for primitive in page.primitives:
            if primitive.type not in TEXT_TYPES:
                continue
            colour = _text_colour(palette, primitive.tone or "ink", background, stocked=page.stock)
            if colour is None:
                continue
            size = primitive.size_px or 0
            floor = _floor(size, ctx.art)
            ratio = contrast_ratio(colour, background)
            if ratio < floor:
                rows.append(
                    _finding(
                        "text_contrast.below_floor",
                        page.n,
                        ratio=round(ratio, 2),
                        floor=floor,
                        fg=colour,
                        bg=background,
                        size_px=size,
                        role=primitive.role,
                    )
                )
    return rows


def look_contrast(ctx: Context) -> list[RuleRow]:
    """Every Look whose stock or sheet cannot hold its accent at the text floor."""
    rows: list[RuleRow] = []
    for look in ctx.style.looks:
        sheet = look.accent_paper or look.accent
        paper = _look_paper(look, ctx.style)
        surfaces = (("stock", look.accent, look.stock), ("paper", sheet, paper))
        for surface, accent, ground in surfaces:
            ratio = contrast_ratio(accent, ground)
            if ratio < TEXT_FLOOR:
                rows.append(
                    _finding(
                        "look_contrast.look_unreadable",
                        None,
                        look_id=look.look_id,
                        surface=surface,
                        fg=accent,
                        bg=ground,
                        ratio=round(ratio, 2),
                        floor=TEXT_FLOOR,
                    )
                )
    return rows


def stock_not_paper(ctx: Context) -> list[RuleRow]:
    """Every Look whose two grounds are one: a cover and an inner page must differ (§6d)."""
    rows: list[RuleRow] = []
    for look in ctx.style.looks:
        paper = _look_paper(look, ctx.style)
        if look.stock.lower() == paper.lower():
            rows.append(
                _finding(
                    "stock_not_paper.stock_equals_paper",
                    None,
                    look_id=look.look_id,
                    stock=look.stock,
                    paper=paper,
                )
            )
    return rows
