"""The cover's still claim, the plan's own edition name, and the colophon's assembly.

Split out of `book.py` (which sat at its recorded budget) so the page-furniture helpers
the book composes around its body each own a small module; `book.py` imports all three
names back, so callers inside it and in tests keep reaching them there.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan, PrimitiveRef
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .colophon_facts import accents_of, desk_pages_of, inks_of, pictures_printed
from .column_items import src_key
from .furniture.colophon import colophon_pages
from .furniture.covers import covers_for, floor_family, lead_family
from .furniture.head import _furnished
from .furniture.more_close import point_cue
from .more_entries import ledger_with, printed_ids
from .plan_assemble import Edition
from .route_pages import closing_pages as route_closing_pages


def _cover_claim(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    layout_name: str | None = None,
) -> set[str]:
    """The still the cover will print, reserved before the body is built.

    A cover that prints no picture (a "type only" layout, a lead with no file, a missing file)
    claims nothing. Otherwise it claims the lead's still, which is what `cover_page` draws: the
    body is built against this set, so the one file appears once and it appears on page one.
    """
    from .furniture.cover_cast import cast as cover_cast

    lead = cover_cast(style, plan, facts).lead
    if lead is None:
        return set()
    choices = covers_for(plan, facts, lead_family(style), style)
    layout = (
        next((one.layout for one in choices if one.layout.name == layout_name), choices[0].layout)
        if choices
        else floor_family(style)
    )
    item = facts.get(lead)
    picture = item.picture if item is not None else None
    if not layout.picture or picture is None:
        return set()
    if of(picture).affordance.refusal == "missing_file" or not (picture.url or "").strip():
        return set()
    return {src_key(picture.url)}


def _edition(plan: EditorialPlan, style: Style) -> Edition:
    """What the plan needs to name itself: the edition, its section and its item.

    A rundown edition names no lead (§8.0), so it names its first row instead: the plan's
    `Edition` carries one item id, and every page's block group reads it.
    """
    if plan.lead is not None:
        return Edition(edition_id=plan.edition_id, section="lead", item_id=plan.lead)
    rows = [item_id for group in plan.rundown for item_id in group.item_ids]
    return Edition(edition_id=plan.edition_id, section="rundown", item_id=rows[0] if rows else "")


def _with_colophon(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    composed: PagePlan,
) -> PagePlan:
    """Append the colophon once, after the arrangement search has chosen its paper.

    A candidate is judged on its body; the last page adds no arrangement choice and no
    cost. Composing it once, on the winner, is what keeps the search's memory bounded.
    """
    if any(page.section == "colophon" for page in composed.pages):
        return composed
    last = composed.pages[-1].n
    closing = route_closing_pages(plan.art.route, facts, style, frame, first=last + 1)
    first_colophon = last + 1 + len(closing)
    pages = point_cue([*composed.pages, *closing], first_colophon, cuts)
    # Every page's accent and its ink, in page order: `colophon_facts` owns both lists, so the strip
    # and the colour band cannot disagree (D132, D138).
    accents = accents_of(composed.pages)
    inks = inks_of(
        composed.pages,
        house_ink=str(composed.palette.accent) if composed.palette is not None else "",
        labels=style.labels,
    )
    plan_with_ledger = (
        plan.model_copy(update={"ledger": composed.ledger}) if composed.ledger is not None else plan
    )
    colophon, figures = colophon_pages(
        style,
        plan_with_ledger,
        facts,
        frame,
        cuts,
        findings=composed.findings,
        accents=accents,
        inks=inks,
        desk_pages=desk_pages_of(composed.pages, plan),
        pictures=pictures_printed(composed.pages),
        ink=str(composed.palette.ink) if composed.palette is not None else "",
        paper_ink=str(composed.palette.paper) if composed.palette is not None else "",
        printed=printed_ids(*composed.pages),
        source_printed=printed_ids(*[page for page in composed.pages if page.role != "cover"]),
        more_page=last,
        first=first_colophon,
    )
    colophon = [_furnished(style, plan, facts, cuts, frame, page) for page in colophon]
    pages = [*pages, *colophon]
    order = [
        *composed.reading_order,
        *(
            PrimitiveRef(page_n=page.n, index=index)
            for page in [*closing, *colophon]
            for index in range(len(page.primitives))
        ),
    ]
    # Every count the last page prints reads the edition's ledger, never its own words (ADR-0088
    # amendment 10 §1); the page's figures join it here, additively. An edition that keeps no ledger
    # keeps none: a ledger holding only the colophon's counts would tell the critic that every other
    # figure on the paper is unauthorised.
    ledger = composed.ledger
    if ledger is not None and ledger.numbers:
        ledger = ledger_with(ledger, list(figures))
    return composed.model_copy(update={"pages": pages, "reading_order": order, "ledger": ledger})
