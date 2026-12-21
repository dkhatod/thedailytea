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

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .folios import clear_folios_under_plates, refolio
from .plan_assemble import palette_for_look
from .style_findings import with_style_findings


def pages_that_print(pages: Sequence[Page]) -> tuple[list[Page], list[Reason]]:
    """The pages that print something, and the reason each page that prints nothing was dropped.

    A page carries the primitives it prints. A page with none existed to honour a desk's
    `page_cap` before anyone knew what would fill it (`flow/desk_forms.py::_budgeted` inserts a
    blank page per paid page), so it is not material: it is a reservation. The layout changes,
    never the material by force (ADR-0121), which here means the book has no such page and the
    desk states the budget it did not spend.

    Furniture is not treated differently: the cover, the contents and the colophon are dropped by
    the same rule when they hold nothing, and kept when they hold what they were made of.
    """
    kept: list[Page] = []
    dropped: list[Reason] = []
    for page in pages:
        if page.primitives:
            kept.append(page)
            continue
        dropped.append(
            Reason(
                kind="layout",
                code="page.dropped_empty",
                params={"page": page.n, "desk": page.desk, "role": page.role},
            )
        )
    return kept, dropped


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
        if (
            look is None
            or _states_paper(page)
            or (record.rows_stock is False and not _is_form_page(page))
        ):
            # The desk's ledger after its page form prints in daylight (`rows_stock`).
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


def _states_paper(page: Page) -> bool:
    """Whether the page's own reasons state the paper's ink (a ledger sheet): it keeps it."""
    return any(one.params.get("ink") == "paper" for one in page.reasons)


def _is_form_page(page: Page) -> bool:
    """Whether a desk's page form drew this page (its groups are `<desk>:<form>:...`)."""
    from .desk_forms import PROCEDURES

    return any(
        len(parts := str(one.group_id or "").split(":")) >= 3 and parts[1] in PROCEDURES
        for one in page.primitives
    )


def _drawn_desk(page: Page) -> str:
    """The desk a page's own primitives name, when the section link is empty.

    A page procedure stamps the desk it drew for on its groups (`feature:<desk>`,
    `wall:<desk>`), so a page the pour could not link to a section still states whose it is.
    """
    for one in page.primitives:
        parts = str(one.group_id or "").split(":")
        # `part_adapter.items_of` prefixes every part with its desk: `<desk>:feature:<item>`.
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
    printing, dropped = pages_that_print(paper.pages)
    if dropped:
        paper = paper.model_copy(
            update={"pages": printing, "findings": [*paper.findings, *dropped]}
        )
    grounded_pages = grounded(style, plan, paper.pages)
    folios = refolio(
        paper.model_copy(update={"pages": grounded_pages}),
        plan=plan,
        style=style,
        frame=frame,
        cuts=cuts,
        strict=strict,
    )
    return with_style_findings(clear_folios_under_plates(folios, frame), style, strict=strict)
