"""The book: an editorial plan composed into one page plan, cover to end panel.

`flow.js`'s `layout()` is the reference here: it tries five edition-wide scales, keeps the
cheapest, composes again so the record matches the pages, and puts the cover and the
contents in front with the page numbers they print.

Step 2 builds this in pieces. What runs today is the **stub pour**: the lead's section
through `lead.py`, with a cover and a contents page as placeholders and no end panel. It is
enough for the critic and the parity rig to run on a real page plan, and lane A replaces the
placeholders with `furniture.py` and `sections.py`.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.contracts.style import Style
from app.curated.typeset import Cut, load_cut

from .errors import FlowError
from .lead import compose_lead
from .plan import Edition, page_plan


def cuts_for(style: Style) -> dict[str, Cut]:
    """Every cut the style draws, loaded from its committed table (§2.6)."""
    return {font.metrics_id: load_cut(font.metrics_id) for font in style.fonts.values()}


def compose(
    *,
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut] | None = None,
    frame_id: str = "a4",
) -> PagePlan:
    """Compose an edition's page plan in `frame_id`'s frame.

    The stub pour: the lead's section, then the cover and the contents in front of it with
    the page numbers they print. `scale_step` is 0 because the edition-wide search is not
    ported yet, and `badness` is left to the critic.
    """
    frame = next((f for f in style.frames if f.frame_id == frame_id), None)
    if frame is None:
        raise FlowError(f"the style has no frame `{frame_id}`")
    tables = dict(cuts) if cuts is not None else cuts_for(style)
    lead = compose_lead(style=style, plan=plan, facts=facts, cuts=tables, frame_id=frame_id)
    offset = 1 + (1 if len(plan.features) > style.pages.contents.min_features else 0)
    body = [page.model_copy(update={"n": page.n + offset}) for page in lead.pages]
    front = (
        [_cover(plan, style, offset)]
        if offset == 1
        else [
            _cover(plan, style, offset),
            _contents(plan, style),
        ]
    )
    pages = [*front, *body]
    return page_plan(style, frame, pages, _edition(plan, style))


def _edition(plan: EditorialPlan, style: Style) -> Edition:
    """The lead's section names the plan, as it is the only section the stub composes."""
    return Edition(edition_id=plan.edition_id, section="lead", item_id=plan.lead)


def _cover(plan: EditorialPlan, style: Style, offset: int) -> Page:
    """The cover: a page that breathes, on the stock colour, naming the lead."""
    return Page(
        n=1,
        role="cover",
        section="cover",
        stock=True,
        air=True,
        slack_px=0,
        feats=[],
        refs={plan.lead: offset},
    )


def _contents(plan: EditorialPlan, style: Style) -> Page:
    """The contents: a page the reader may not scroll past, printed before the lead."""
    return Page(n=2, role="contents", section="contents", slack_px=0)
