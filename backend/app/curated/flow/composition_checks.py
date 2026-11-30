"""Accessibility and furniture checks on a composed page."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.common import Reason, contrast_ratio
from app.curated.contracts.facts import Entry
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_route import RouteSelection
from app.curated.contracts.page_plan import PagePlan, Primitive
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style

from .composition_facts import credit_words, floor_of, token_for
from .form_primitives import _lines, _text


def with_furniture(
    primitives: list[Primitive],
    style: Style,
    route: RouteSelection,
    frame: Frame,
    number: int,
    total: int,
    entries: Sequence[Entry],
    floors: Mapping[str, int],
) -> list[Primitive]:
    """Every sheet states its sources and its folio, measured from the frame."""
    narrow = frame.width_px < 500
    token = token_for(style, route)
    credit_size = floors["credit_size"]
    words = credit_words(route, entries, style)
    lines = _lines(
        words,
        frame.width_px - floor_of(floors, "page_measure_pad_px", narrow, 48),
        credit_size,
        token.cuts["text"],
        limit=2 if narrow else 1,
    )
    credit = _text(
        "credit",
        words,
        x=floor_of(floors, "page_side_px", narrow, 24),
        y=(
            frame.height_px
            - frame.folio_bottom_px
            - floors["credit_foot_gap_px"]
            - credit_size * len(lines)
        ),
        w=frame.width_px - floor_of(floors, "page_measure_pad_px", narrow, 48),
        h=credit_size * len(lines) + 2,
        size=credit_size,
        cut=token.cuts["text"],
        lines=lines,
    )
    label = style.labels.get(route.folio_label or "", "")
    folio_words = (
        label.format(n=number, total=total)
        if label
        else f"The Daily Tea                    Watching · Anime · {number} / {total}"
    )
    folio = _text(
        "folio",
        folio_words,
        x=floor_of(floors, "page_side_px", narrow, 24),
        y=frame.height_px - frame.folio_bottom_px - floors["folio_foot_px"],
        w=frame.width_px - floor_of(floors, "page_measure_pad_px", narrow, 48),
        h=12,
        size=floors["folio_size"],
        cut=token.cuts["text"],
        caps=True,
        tracking=floors["folio_tracking_px"],
    )
    return [*primitives, credit, folio]


def check_accessible_layer(
    primitives: Sequence[Primitive],
    style: Style,
    direction: FormDirection,
    plan: PagePlan,
    findings: list[Reason],
    entries: Sequence[Entry],
) -> set[int]:
    """Refuse text on art without a quiet region or scrim, or WCAG AA contrast.

    The refused indices are the words flow will not place; a structured reason
    states the limit instead of printing unreadable type over a picture.
    """
    grounds = [one for one in primitives if one.role == "ground"]
    if not grounds:
        return set()
    night = next(
        (one.form.night for one in grounds if one.form is not None and one.form.night), None
    )
    if night is None:
        return set()
    scrim = any(one.form is not None and one.form.scrim_px > 0 for one in grounds)
    # A flat colour field states its own whole area: every pixel is the same ground.
    flat = any(one.type == "rule" and one.role == "ground" for one in grounds)
    quiet = any(
        (picture := entry.banner or entry.picture) is not None
        and of(picture).capacity.quiet_region is not None
        for entry in entries
    )
    floor = direction.palette.contrast_floor
    refused: set[int] = set()
    for index, one in enumerate(primitives):
        if one.type != "text" or one.role in ("credit", "folio", "numeral"):
            continue
        if one.y_px + one.h_px <= min(g.y_px for g in grounds):
            continue
        foreground = {
            "ink": plan.palette.ink,
            "paper": plan.palette.paper,
            "chalk": plan.palette.chalk,
            "accent": plan.palette.accent,
        }.get(one.tone, plan.palette.ink)
        ratio = round(contrast_ratio(foreground, night), 2)
        if not scrim and not quiet and not flat:
            refused.add(index)
            findings.append(
                Reason(
                    kind="art",
                    code="art.form_palette",
                    params={"why": "text_on_art_no_quiet_region"},
                )
            )
        elif not scrim and ratio < floor:
            refused.add(index)
            findings.append(
                Reason(
                    kind="art",
                    code="art.form_palette",
                    params={"why": "text_on_art_unreadable", "ratio": ratio, "floor": floor},
                )
            )
    return refused
