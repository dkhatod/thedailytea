"""The ground a page prints on: the desk's Look, resolved on the paper that really prints.

A page's palette is an **empty model** when nothing states one, and an empty model is truthy, so
`page.palette or look_palette` keeps the blank and no desk ever printed on its Look's ground (the
1 Dec YouTube pages: `stock` true, cream paper). This is the one place that resolves a page's
ground from its desk row — a desk that states a Look gets that Look's palette and its stock; a
desk that states none keeps the paper.

It runs LAST, after the recipes, the composition and the colophon have rebuilt their pages: a
ground resolved earlier is a ground a later pass can lose.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .folios import refolio
from .plan import palette_for_look
from .style_findings import with_style_findings


def grounded(style: Style, plan: EditorialPlan, pages: Sequence[Page]) -> list[Page]:
    """Every page takes the ground its desk states: the Look's palette and its stock.

    A page's palette is an **empty model** when nothing states one, and an empty model is
    truthy, so `page.palette or look_palette` kept the blank and no desk ever printed on its
    Look's ground (the 1 Dec YouTube pages: `stock` true, cream paper). This is the one place
    that resolves a page's ground from its desk row — a desk that states a Look gets that
    Look's palette and its stock; a desk that states none keeps the paper.
    """
    out: list[Page] = []
    for page in pages:
        desk = page.desk or _drawn_desk(page)
        record = style.desk_row(desk) if desk else None
        if record is None or record.look is None:
            out.append(page)
            continue
        look = style.look(record.look)
        if look is None:
            out.append(page)
            continue
        out.append(
            page.model_copy(
                update={
                    "palette": palette_for_look(style, look),
                    "stock": record.stock or lookup_stock(style, page),
                }
            )
        )
    return out


def _drawn_desk(page: Page) -> str:
    """The desk a page's own primitives name, when the section link is empty.

    A page procedure stamps the desk it drew for on its groups (`feature:<desk>`,
    `wall:<desk>`), so a page the pour could not link to a section still states whose it is.
    """
    for one in page.primitives:
        parts = str(one.group_id or "").split(":")
        # `page_parts.items_of` prefixes every part with its desk: `<desk>:feature:<item>`.
        if len(parts) >= 3 and parts[1] in ("feature", "wall", "tape"):
            return parts[0]
    return ""


def lookup_stock(style: Style, page: Page) -> bool:
    """Whether the page already stands on a stock ground (a cover, a staged desk page)."""
    return bool(page.stock)


def printed_paper(
    paper: PagePlan,
    *,
    style: Style,
    plan: EditorialPlan,
    frame: Frame,
    cuts: Mapping[str, Cut],
    strict: bool = True,
) -> PagePlan:
    """The paper that really prints: its ground, its folio numbers, and the style's own gate.

    One call, because all three are promises to the reader about the same sheet: a ground
    changes which ink reads on the folio beside it, and a style value the reader cannot draw is
    refused (or stated) before the paper leaves the composer.
    """
    grounded_pages = grounded(style, plan, paper.pages)
    folios = refolio(
        paper.model_copy(update={"pages": grounded_pages}),
        plan=plan,
        style=style,
        frame=frame,
        cuts=cuts,
        strict=strict,
    )
    return with_style_findings(folios, style, strict=strict)
