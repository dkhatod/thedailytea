"""Geometry for one routed form: dispatch the parts the editor named.

The frame, the rung's floors and the selected form token own every number;
`Primitive.type` stays closed. Franchise identity comes from the editor's bands.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.facts import Entry
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_route import RouteSelection
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.contracts.style import Frame, Style

from .form_anime import _follower, _lead, _wall
from .form_method import arrange
from .form_primitives import _credit, _floors, _groups, _lines, _text

#: Room the folio needs below the lowest band, in pixels.
FOLIO_ROOM_PX = 26

def _folio_words(route: RouteSelection, style: Style, number: int, total: int) -> str:
    label = style.labels.get(route.folio_label or "", "")
    if label:
        return label.format(n=number, total=total)
    return f"The Daily Tea                    Watching · Anime · {number} / {total}"


def _credit_words(route: RouteSelection, entries: Sequence[Entry], style: Style) -> str:
    label = style.labels.get(route.credit_label or "", "")
    if label:
        studios = ", ".join(dict.fromkeys(e.studio for e in entries if e.studio))
        return label.format(studios=studios)
    return _credit(entries)


def render_pages(
    plan: PagePlan,
    frame: Frame,
    route: RouteSelection,
    direction: FormDirection,
    entries: Sequence[Entry],
    style: Style,
) -> list[Page]:
    """Lay out one routed department: one sky lead, then quiet franchise bands."""
    groups = _groups(route, entries)
    floors = _floors(direction, route)
    choice = arrange(groups, frame, floors)
    narrow = frame.width_px < 500
    room = frame.height_px - frame.folio_bottom_px - FOLIO_ROOM_PX
    wanted = floors.get("phone_banner", 730) if narrow else floors.get("banner", 650)
    if len(groups) == 1:
        lead_h = room
    elif narrow:
        lead_h = room - int(floors.get("follower_phone", 180))
    else:
        lead_h = min(int(room * 0.62), wanted)
    # r7's lead page carries one sky, two full-width bands and a wall of covers;
    # the phone carries one band and a two-up wall. A crowded day takes more
    # wall sheets, never thirteen squeezed thumbnails (method §6, north star §0).
    on_lead, rest = groups[: choice.lead_bands], groups[choice.lead_bands :]
    wall_size = choice.wall_size
    sheets: list[list[Primitive]] = []
    if on_lead:
        follower_room = max(0, room - lead_h)
        count = max(1, len(on_lead) - 1)
        follower_h = follower_room // count if follower_room else 0
        first: list[Primitive] = []
        key, rows = on_lead[0]
        first.extend(
            _lead(frame, direction, style, route, rows, key, lead_h, len(groups))
        )
        for index, (franchise, band_rows) in enumerate(on_lead[1:]):
            first.extend(
                _follower(
                    frame,
                    direction,
                    style,
                    route,
                    band_rows,
                    franchise,
                    y=lead_h + index * follower_h,
                    height=follower_h,
                    right=(index % 2 == 1 and not narrow),
                )
            )
        if rest:
            first.append(
                _text(
                    "label",
                    "Also aired",
                    x=16 if narrow else 36,
                    y=frame.height_px - frame.folio_bottom_px - 62,
                    w=frame.width_px - 32 if narrow else 300,
                    h=12,
                    size=9,
                    cut="newsreader-400-opsz16",
                    caps=True,
                    tracking=1.5,
                    tone="accent",
                )
            )
        sheets.append(first)
    for start in range(0, len(rest), wall_size):
        sheets.append(_wall(frame, rest[start : start + wall_size], style=style, route=route))
    template = plan.pages[0]
    total = max(1, len(sheets))
    pages: list[Page] = []
    for number, primitives in enumerate(sheets or [[]], start=1):
        credit_size = 8
        credit_words = _credit_words(route, entries, style)
        credit_lines = _lines(
            credit_words,
            frame.width_px - 32 if narrow else frame.width_px - 48,
            credit_size,
            "newsreader-400-opsz16",
            limit=2 if narrow else 1,
        )
        primitives.append(
            _text(
                "credit",
                credit_words,
                x=16 if narrow else 24,
                y=frame.height_px - frame.folio_bottom_px - 30 - credit_size * len(credit_lines),
                w=frame.width_px - 32 if narrow else frame.width_px - 48,
                h=credit_size * len(credit_lines) + 2,
                size=credit_size,
                cut="newsreader-400-opsz16",
                lines=credit_lines,
            )
        )
        primitives.append(
            _text(
                "folio",
                _folio_words(route, style, number, total),
                x=16 if narrow else 24,
                y=frame.height_px - frame.folio_bottom_px - 12,
                w=frame.width_px - 32 if narrow else frame.width_px - 48,
                h=12,
                size=9,
                cut="newsreader-400-opsz16",
                caps=True,
                tracking=1,
            )
        )
        pages.append(
            Page(
                n=number,
                role="body",
                section=template.section,
                slack_px=template.slack_px,
                stock=True,
                primitives=primitives,
                air=number == 1,
                finding=choice.reason if number == 1 else template.finding,
            )
        )
    return pages
