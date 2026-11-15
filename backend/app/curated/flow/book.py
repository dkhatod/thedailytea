"""The book: an editorial plan composed into one page plan, cover to end panel.

`flow.js`'s `layout()` is the reference here: it puts the cover and the contents in front with
the page numbers they print, pours every section, and closes the edition with the end panel on
whatever room the last page leaves (§7.6). The scale search of §7.5 step 3 is not ported yet:
`scale_step` is 0 and the edition is composed once.

The furniture — the cover, the contents and the end panel — is `furniture/`'s; this module
decides only where each one stands and what page it names.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.common import FitCode
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut, load_cut

from .errors import FlowError
from .furniture import contents_page, cover_page, end_panel
from .plan import Edition, page_plan
from .pour import pour
from .sections import build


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

    Every section the style's rules produce, poured page by page (`pour.py`), with the cover
    and the contents in front of it and the end panel closing it. `scale_step` is 0 until the
    edition-wide search is ported, and `badness` is left to the critic.
    """
    frame = next((f for f in style.frames if f.frame_id == frame_id), None)
    if frame is None:
        raise FlowError(f"the style has no frame `{frame_id}`")
    tables = dict(cuts) if cuts is not None else cuts_for(style)
    offset = 1 + (1 if len(plan.features) > style.pages.contents.min_features else 0)
    built = build(
        style,
        plan,
        facts,
        tables,
        frame_width=frame.content_px,
        column_width=frame.columns_px[0],
    )
    poured = pour(
        built,
        style=style,
        frame=frame,
        cuts=tables,
        edition=_edition(plan, style),
        offset=offset,
        reserve_px=_least_room(style) + style.tokens.spacing_px[2],
    )
    body = list(poured.pages)
    pages = _page_of(body)
    front = [cover_page(style, plan, facts, tables, frame, n=1, refs=pages)]
    if offset == 2:
        front.append(
            contents_page(
                style,
                plan,
                facts,
                tables,
                frame,
                n=2,
                refs=pages,
                rundown_page=pages.get(RUNDOWN, 0),
            )
        )
    body = _close(style, plan, facts, tables, frame, body)
    edition = _edition(plan, style)
    return page_plan(style, frame, [*front, *body], edition)


#: The key the page map gives the rundown, which the contents names but no item owns.
RUNDOWN = "_rundown"

#: The section a page of the rundown reports, which is how the contents finds it.
RUNDOWN_SECTION = "rundown"


def _edition(plan: EditorialPlan, style: Style) -> Edition:
    """What the plan needs to name itself: the edition, its section and its item."""
    return Edition(edition_id=plan.edition_id, section="lead", item_id=plan.lead)


def _page_of(body: Sequence[Page]) -> dict[str, int]:
    """The page each item first prints on, which is the number the cover and contents print."""
    pages: dict[str, int] = {}
    for page in body:
        for item_id in (*page.feats, *page.rids):
            pages.setdefault(item_id, page.n)
        if page.section == RUNDOWN_SECTION:
            pages.setdefault(RUNDOWN, page.n)
    return pages


def _close(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    body: list[Page],
) -> list[Page]:
    """The end panel: on the room the last page leaves, or on a stock page of its own (§7.6).

    The pour kept the band's room back on the pages it filled, so a page can only fall short
    of the panel when the last section ends in it. When even the band does not fit there, the
    panel takes the back cover, as `flow.js` does.
    """
    if not body:
        return body
    last = body[-1]
    space = style.tokens.spacing_px[2]
    room = max(bottom(frame) - _deepest(last) - space, 0)
    panel = end_panel(style, plan, facts, cuts, frame, room_px=room)
    if room >= _least_room(style):
        # The panel is written from the frame's top edge, so move it to where it stands.
        top = _deepest(last) + space - _top(frame)
        body[-1] = last.model_copy(
            update={
                "primitives": [*last.primitives, *_shift(panel.primitives, top)],
                "slack_px": 0,
                "fit": [
                    *last.fit,
                    FitCode(
                        step=5,
                        code="fit.end_panel_closes_the_page",
                        params={"room_px": room, "form": panel.form},
                    ),
                ],
            }
        )
        return body
    n = last.n + 1
    return [
        *body,
        Page(
            n=n,
            role="body",
            section="end",
            stock=True,
            air=True,
            slack_px=0,
            fit=[
                FitCode(
                    step=5,
                    code="fit.end_panel_takes_its_own_page",
                    params={"room_px": room, "form": panel.form},
                )
            ],
            primitives=list(panel.primitives),
        ),
    ]


def _least_room(style: Style) -> int:
    """The least room the end panel needs: the band's own minimum, or none at all (§7.6)."""
    return style.pages.end.min_band_px or 0


def _shift(primitives: Sequence[Primitive], dy: int) -> list[Primitive]:
    """The same primitives, moved down the page."""
    return [primitive.model_copy(update={"y_px": primitive.y_px + dy}) for primitive in primitives]


def _deepest(page: Page) -> int:
    return max((primitive.y_px + primitive.h_px for primitive in page.primitives), default=0)


def _top(frame: Frame) -> int:
    return frame.margin_top_px


def bottom(frame: Frame) -> int:
    """The foot of the flow, where a page's content may end."""
    return frame.height_px - frame.margin_bottom_px
