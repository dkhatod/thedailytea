"""Quiet cut-paper sheet procedure for schema16 procedural sections.

One sheet page per frame, fit-or-refuse. Every designer value comes from the style's
closed presentation rows and pack tokens; every primitive is one the reader already draws.
No section id, kind or subject word branches here: the installed quiet packs share
the same procedures and differ by data alone.
"""

from __future__ import annotations

import math
from datetime import datetime
from zoneinfo import ZoneInfo

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.minutes import clock_text
from app.curated.contracts.ordered_rows import OrderedRow
from app.curated.contracts.page_draw import Filter
from app.curated.contracts.page_plan import (
    FrameBox,
    Page,
    PagePlan,
    Primitive,
    PrimitiveRef,
    Provenance,
)
from app.curated.contracts.presentation import unsupported_presentation_features
from app.curated.contracts.procedural_section import (
    SectionContract,
    SectionEvent,
    SectionInput,
    reason,
)
from app.curated.contracts.style import Frame, Style

from .cut_tables import cuts_for
from .section_palette import PaletteResult
from .section_result import SectionResult
from .section_text import measure_text, word
from .sheet_marks import (
    SheetBuilderBase,
    _parse_instant,
    _Refuse,
    _transform,
)


class _SheetBuilder(SheetBuilderBase):
    def _rows(self) -> list[OrderedRow]:
        facts = self.offer.facts
        if facts.rows:
            return list(facts.rows)
        if not facts.events:
            return []
        if not facts.zone:
            raise _Refuse(
                [reason("facts_missing", "source", source=self.offer.id, field="facts.zone")]
            )
        zone = ZoneInfo(facts.zone)
        venue_order: dict[str, int] = {}
        first_date: set[str] = set()
        parsed: list[tuple[datetime, int, int, SectionEvent, int | None]] = []
        for index, event in enumerate(facts.events):
            start = _parse_instant(event.at)
            if start is None:
                raise _Refuse(
                    [
                        reason(
                            "event_invalid",
                            "source",
                            source=self.offer.id,
                            event=event.id or "unidentified",
                            need="id, label, aware at",
                        )
                    ]
                )
            local = start.astimezone(zone)
            first_date.add(local.date().isoformat())
            if event.venue and event.venue not in venue_order:
                venue_order[event.venue] = len(venue_order)
            duration: int | None = None
            if event.end:
                end = _parse_instant(event.end)
                if end is None or end <= start:
                    raise _Refuse(
                        [
                            reason(
                                "event_invalid",
                                "source",
                                source=self.offer.id,
                                event=event.id,
                                need="aware end after at",
                            )
                        ]
                    )
                duration = int((end - start).total_seconds())
            parsed.append((local, venue_order.get(event.venue, 999), index, event, duration))
        parsed.sort(key=lambda one: (one[0], one[1], one[2], one[3].id))
        multi_day = len(first_date) > 1
        rows: list[OrderedRow] = []
        for local, _venue_rank, _index, event, duration in parsed:
            if event.end and duration is None:
                raise _Refuse(
                    [
                        reason(
                            "event_invalid",
                            "source",
                            source=self.offer.id,
                            event=event.id,
                            need="aware end after at",
                        )
                    ]
                )
            clock = local.strftime("%Y-%m-%d %H:%M") if multi_day else local.strftime("%H:%M")
            if event.venue:
                title = f"{clock} · {event.venue} — {event.label}"
            else:
                self.reasons.append(
                    reason(
                        "event.venue_unstated",
                        "layout",
                        source=self.offer.id,
                        event=event.id,
                    )
                )
                title = f"{clock} — {event.label}"
            if event.credits:
                title += " — " + ", ".join(event.credits)
            if not event.end:
                marker = word(self.style, "section.event.end_unstated")
                if not marker:
                    raise _Refuse(
                        [reason("word_missing", "layout", key="section.event.end_unstated")]
                    )
                title += f" — {marker}"
                self.reasons.append(
                    reason(
                        "event.end_unstated",
                        "layout",
                        source=self.offer.id,
                        event=event.id,
                    )
                )
            rows.append(OrderedRow(title=title, duration_s=duration))
        return rows

    def rows(self) -> list[OrderedRow]:
        recipe = self.presentation.recipes.rows[self.selected.rows]
        surface = self.presentation.recipes.surface[self.selected.surface]
        box = self._slot("rows")
        rows = self._rows()
        rows_label = word(self.style, "section.rows")
        if not rows_label:
            self.reasons.append(reason("word_missing", "layout", key="section.rows"))
        ink = self.palette.palette.ink
        slip_x = max(0, box.x_px - 10)
        slip_y = max(0, box.y_px - 6)
        slip_w = min(self.frame.width_px - slip_x, box.w_px + 20)
        slip_h = min(self.frame.height_px - slip_y, box.h_px + 12)
        self._rect_shape(
            "rows",
            slip_x + 7,
            slip_y + 9,
            slip_w,
            slip_h,
            group="rows:slip:shadow",
            tone="ink",
            z=self._z("rows") - 3,
            opacity=surface.slip_shadow_opacity,
            blend="multiply",
            transform=_transform(slip_x + 7, slip_y + 9, slip_w, slip_h, surface.slip_rotation_deg),
        )
        self._rect_shape(
            "rows",
            slip_x,
            slip_y,
            slip_w,
            slip_h,
            group="rows:slip",
            tone=surface.slip_tone,
            z=self._z("rows") - 2,
            opacity=surface.slip_opacity,
            filter_=Filter(
                kind="noise",
                ink_hex=ink,
                pitch_px=float(surface.fiber_pitch_px),
                alpha=float(surface.fiber_alpha),
            ),
            transform=_transform(slip_x, slip_y, slip_w, slip_h, surface.slip_rotation_deg),
        )
        cursor = box.y_px
        if rows_label:
            _prim, hbox = self._text(
                self.roles.stats,
                rows_label,
                x=box.x_px,
                y=cursor,
                width=box.w_px,
                slot="rows",
                group="rows:header",
                tone="accent",
            )
            cursor = hbox[1] + hbox[3] + recipe.header_gap_px
        columns = min(recipe.columns, max(1, len(rows))) if rows else 1
        col_gap = recipe.column_gap_px
        col_w = (box.w_px - col_gap * (columns - 1)) // columns
        num_w = recipe.num_width_px if self.frame.frame_id == "a4" else recipe.phone_num_width_px
        per_col = math.ceil(len(rows) / columns) if rows else 0
        deepest = cursor
        for col_index in range(columns):
            chunk = rows[col_index * per_col : (col_index + 1) * per_col]
            if not chunk:
                continue
            col_x = box.x_px + col_index * (col_w + col_gap)
            col_y = cursor
            for offset, row in enumerate(chunk):
                number = col_index * per_col + offset + 1
                _nprim, nbox = self._text(
                    self.roles.row_num,
                    f"{number:02d}",
                    x=col_x,
                    y=col_y,
                    width=num_w,
                    slot="rows",
                    group=f"rows:num:{number}",
                    tone="accent",
                )
                tail = clock_text(row.duration_s) if row.duration_s is not None else None
                tail_w = 0
                if tail:
                    measured_tail = measure_text(
                        self.style,
                        self.frame,
                        self.roles.row_duration,
                        tail,
                        10_000,
                        self.cuts,
                    )
                    if measured_tail is not None:
                        tail_w = max((line.width_px for line in measured_tail[0]), default=0)
                title_w = max(1, col_w - num_w)
                _tprim, tbox = self._text(
                    self.roles.row_title,
                    row.title,
                    x=col_x + num_w,
                    y=col_y,
                    width=title_w,
                    slot="rows",
                    group=f"rows:title:{number}",
                    tail=tail,
                    tail_w=tail_w,
                )
                row_h = max(nbox[3], tbox[3])
                col_y += row_h + recipe.row_gap_px
            deepest = max(deepest, col_y - recipe.row_gap_px if chunk else col_y)
        self._fit("rows", deepest - box.y_px, box.h_px, cause="rows_overflow")
        self.reasons.append(
            reason(
                "rows_columns",
                "layout",
                recipe=self.selected.rows,
                rows=len(rows),
                columns=columns,
            )
        )
        if rows and all(row.duration_s is not None for row in rows):
            total = sum(int(row.duration_s or 0) for row in rows)
            noun = rows_label or "ROWS"
            stats_text = f"{len(rows)} {noun} · {clock_text(total)}"
            sbox = self._slot("stats")
            _sprim, sb = self._text(
                self.roles.stats,
                stats_text,
                x=sbox.x_px,
                y=sbox.y_px,
                width=sbox.w_px,
                slot="stats",
                group="stats",
            )
            self._fit("stats", sb[3], sbox.h_px)
            self.reasons.append(
                reason(
                    "stats_derived",
                    "layout",
                    count=len(rows),
                    total_s=total,
                    recipe=self.selected.rows,
                )
            )
        else:
            missing = sum(1 for row in rows if row.duration_s is None)
            self.reasons.append(
                reason(
                    "stats_absent",
                    "layout",
                    cause="unstated_duration",
                    rows_without_duration=missing,
                )
            )
        return rows

    def furniture(self) -> None:
        recipe = self.presentation.recipes.furniture[self.selected.furniture]
        surface = self.presentation.recipes.surface[self.selected.surface]
        ink = self.palette.palette.ink
        masthead_word = word(self.style, "section.masthead")
        if masthead_word:
            box = self._slot("masthead")
            _prim, mbox = self._text(
                self.roles.masthead,
                masthead_word,
                x=box.x_px,
                y=box.y_px,
                width=box.w_px,
                slot="masthead",
                group="masthead",
            )
            self._fit("masthead", mbox[3], box.h_px)
            rule_y = min(box.y_px + box.h_px, self.frame.height_px - 1)
            self._add(
                Primitive(
                    type="rule",
                    role="rule",
                    tone="ink",
                    x_px=box.x_px,
                    y_px=rule_y + mbox[3],
                    w_px=box.w_px,
                    h_px=recipe.rule_px,
                    item_id=self.offer.id,
                    group_id="sheet:masthead:rule",
                    z=self._z("masthead"),
                )
            )
        else:
            self.reasons.append(reason("word_missing", "layout", key="section.masthead"))
        credits = [
            part
            for part in (
                *(self.offer.facts.credits or ()),
                self.offer.facts.credit,
            )
            if part
        ]
        credit_text = self.style.labels.get("section.credit_sep", " · ").join(
            dict.fromkeys(credits)
        )
        col_box = self._slot("colophon")
        cols = recipe.colophon_columns
        pieces = [
            word(self.style, "section.colophon.sheet", sheet=self.selected.sheet),
            word(
                self.style,
                "section.colophon.palette",
                source=self.palette.source or "house",
                digest=(self.palette.digest or "none")[:12],
                adjustments=self.palette.adjustments,
                fallback=self.palette.fallback_cause or "none",
            ),
            word(self.style, "section.colophon.credits", credits=credit_text or "none"),
        ]
        if cols == 1:
            pieces = [" · ".join(piece for piece in pieces if piece)]
        slab_x = max(0, col_box.x_px - 10)
        slab_y = max(0, col_box.y_px - 6)
        slab_w = min(self.frame.width_px - slab_x, col_box.w_px + 20)
        slab_h = min(self.frame.height_px - slab_y, col_box.h_px + 12)
        self._rect_shape(
            "colophon",
            slab_x + 6,
            slab_y + 8,
            slab_w,
            slab_h,
            group="colophon:shadow",
            tone="ink",
            z=self._z("colophon") - 3,
            opacity=surface.slip_shadow_opacity,
            blend="multiply",
            transform=_transform(slab_x + 6, slab_y + 8, slab_w, slab_h, surface.slip_rotation_deg),
        )
        self._rect_shape(
            "colophon",
            slab_x,
            slab_y,
            slab_w,
            slab_h,
            group="colophon:slip",
            tone=surface.slip_tone,
            z=self._z("colophon") - 2,
            opacity=recipe.slip_opacity,
            filter_=Filter(
                kind="noise",
                ink_hex=ink,
                pitch_px=float(surface.grain_pitch_px),
                alpha=float(surface.grain_alpha),
            ),
            transform=_transform(slab_x, slab_y, slab_w, slab_h, surface.slip_rotation_deg),
        )
        col_w = col_box.w_px // max(1, cols)
        deepest = 0
        for index, piece in enumerate(pieces):
            if not piece:
                continue
            _prim, pbox = self._text(
                self.roles.colophon,
                piece,
                x=col_box.x_px + index * col_w,
                y=col_box.y_px,
                width=col_w - 6,
                slot="colophon",
                group=f"colophon:{index}",
                tone="soft",
            )
            deepest = max(deepest, pbox[3])
        self._fit("colophon", deepest, col_box.h_px)
        folio_box = self._slot("folio")
        folio_left = word(self.style, "section.folio_left")
        folio_right = word(self.style, "section.folio_right")
        if folio_left:
            _prim, fbox = self._text(
                self.roles.folio,
                folio_left,
                x=folio_box.x_px,
                y=folio_box.y_px,
                width=folio_box.w_px // 2,
                slot="folio",
                group="folio:left",
                tone="soft",
            )
            self._fit("folio", fbox[3], folio_box.h_px)
        if folio_right:
            _prim, fbox = self._text(
                self.roles.folio,
                folio_right,
                x=folio_box.x_px + folio_box.w_px // 2,
                y=folio_box.y_px,
                width=folio_box.w_px - folio_box.w_px // 2,
                slot="folio",
                group="folio:right",
                tone="soft",
                align="right",
            )
            self._fit("folio", fbox[3], folio_box.h_px)
        self.reasons.append(
            reason(
                "furniture_treatment",
                "layout",
                recipe=self.selected.furniture,
                columns=cols,
            )
        )
        self.reasons.append(reason("shelf_absent", "layout"))


def _validate_boxes(builder: _SheetBuilder) -> None:
    width, height = builder.frame.width_px, builder.frame.height_px
    text_boxes: list[tuple[int, int, int, int]] = []
    for primitive in builder.primitives:
        x, y, w, h = primitive.x_px, primitive.y_px, primitive.w_px, primitive.h_px
        if x < 0 or y < 0 or x + w > width or y + h > height:
            raise _Refuse(
                [
                    reason(
                        "sheet_fit",
                        "layout",
                        cause="page_overflow",
                        slot="page",
                        needed_px=int(max(x + w - width, y + h - height)),
                        room_px=0,
                    )
                ]
            )
        if primitive.type == "text":
            text_boxes.append((x, y, w, h))
    for index, (ax, ay, aw, ah) in enumerate(text_boxes):
        for bx, by, bw, bh in text_boxes[index + 1 :]:
            ix = max(0, min(ax + aw, bx + bw) - max(ax, bx))
            iy = max(0, min(ay + ah, by + bh) - max(ay, by))
            if ix > 2 and iy > 2:
                raise _Refuse(
                    [
                        reason(
                            "sheet_fit",
                            "layout",
                            cause="overlap",
                            slot="text",
                            needed_px=int(iy),
                            room_px=2,
                        )
                    ]
                )


def compose_sheet_section(
    style: Style,
    contract: SectionContract,
    input_: SectionInput,
    resolution,
    palette_result: PaletteResult,
    frame: Frame,
    *,
    page_id: str | None = None,
    edition_id: str | None = None,
) -> SectionResult:
    """Compose the quiet cut-paper sheet for one frame or refuse with structured reasons."""
    selected = contract.presentation
    if selected is None:
        return SectionResult(
            frame_id=frame.frame_id,
            form=None,
            plan=None,
            reasons=(reason("presentation_recipe_unsupported", "layout", feature="selection"),),
            refused=True,
        )
    features = unsupported_presentation_features(style.presentation, selected)
    if features:
        reasons = tuple(
            reason(
                "presentation_recipe_unsupported",
                "layout",
                family=family,
                feature=feature,
            )
            for family, feature in features
        )
        return SectionResult(
            frame_id=frame.frame_id, form=None, plan=None, reasons=reasons, refused=True
        )
    presentation = style.presentation
    sheet = presentation.sheets[selected.sheet]
    preset = sheet.frames.get(frame.frame_id)
    if preset is None:
        return SectionResult(
            frame_id=frame.frame_id,
            form=None,
            plan=None,
            reasons=(
                reason("sheet.frame_missing", "layout", sheet=selected.sheet, frame=frame.frame_id),
            ),
            refused=True,
        )
    ordered = [
        offer for offer in resolution.ordered if resolution.forms.get(offer.id) == "ordered_rows"
    ]
    if len(ordered) != 1:
        return SectionResult(
            frame_id=frame.frame_id,
            form=None,
            plan=None,
            reasons=(
                reason(
                    "presentation_recipe_unsupported",
                    "layout",
                    family="sheet",
                    feature="one_ordered_source",
                ),
            ),
            refused=True,
        )
    offer = ordered[0]
    reasons = [
        *resolution.reasons,
        *palette_result.reasons,
        reason(
            "sheet_chosen",
            "layout",
            sheet=selected.sheet,
            frame=frame.frame_id,
        ),
    ]
    builder = _SheetBuilder(
        style=style,
        frame=frame,
        contract=contract,
        input_=input_,
        offer=offer,
        selected=selected,
        presentation=presentation,
        sheet=sheet,
        preset=preset,
        palette=palette_result,
        cuts=cuts_for(style),
        reasons=reasons,
        primitives=[],
        z_order=sheet.z_order
        or (
            "surface",
            "plate",
            "palette",
            "rows",
            "stats",
            "colophon",
            "folio",
            "masthead",
            "title",
            "meta",
            "deck",
        ),
    )
    try:
        builder.surface()
        builder.plate()
        builder.title_meta_deck()
        builder.rows()
        builder.palette_rail()
        builder.furniture()
        _validate_boxes(builder)
    except _Refuse as refused:
        return SectionResult(
            frame_id=frame.frame_id,
            form="plate_hero",
            plan=None,
            reasons=(*builder.reasons, *refused.reasons),
            refused=True,
        )
    deepest = max((p.y_px + p.h_px for p in builder.primitives), default=frame.margin_top_px)
    bottom = frame.height_px - frame.margin_bottom_px
    slack = max(0, bottom - deepest)
    page = Page(
        n=1,
        role="body",
        section=input_.id,
        desk=page_id or style.name,
        palette=palette_result.palette,
        slack_px=slack,
        primitives=builder.primitives,
        reasons=builder.reasons,
    )
    plan = PagePlan(
        schema_version=SCHEMA_VERSION,
        edition_id=edition_id or page_id or style.name,
        frame_id=frame.frame_id,
        frame_box=FrameBox(width_px=frame.width_px, height_px=frame.height_px),
        style_id=style.name,
        provenance=Provenance(
            engine="curated",
            engine_version="1",
            style_name=style.name,
            style_version=style.version,
            contract_versions={
                "facts": SCHEMA_VERSION,
                "editorial": SCHEMA_VERSION,
                "style": SCHEMA_VERSION,
                "page_plan": SCHEMA_VERSION,
            },
        ),
        palette=palette_result.palette,
        pages=[page],
        reading_order=[
            PrimitiveRef(page_n=1, index=index) for index in range(len(builder.primitives))
        ],
        findings=[],
    )
    return SectionResult(
        frame_id=frame.frame_id,
        form="plate_hero",
        plan=plan,
        reasons=tuple(builder.reasons),
        refused=False,
        runs={
            "resolution": resolution,
            "palette": palette_result,
            "blocks": [],
            "sheet": selected.sheet,
        },
    )


__all__ = ["compose_sheet_section"]
