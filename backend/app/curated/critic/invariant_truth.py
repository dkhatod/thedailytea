"""Gallery, contents, colophon, furniture and order truth invariants (inspect-only)."""

from __future__ import annotations

import re
import urllib.parse
from collections import defaultdict

from app.curated.contracts.minutes import BACK_MATTER_SECTIONS
from app.curated.contracts.page_geometry import FOLIO_ROLE
from app.curated.contracts.page_plan import Primitive

from .invariant_model import (
    InvariantFinding,
    _finding,
    _map_rows,
    _minutes,
    _text_of,
)
from .reading import printed
from .rules.rule_finding import Context


def _gallery(ctx: Context, findings: list[InvariantFinding]) -> None:
    frame_id = ctx.plan.frame_id
    for page in ctx.plan.pages:
        row = ctx.style.desk_row(page.desk or "")
        spec = row.wall if row is not None else None
        if spec is None:
            continue
        groups: dict[str, list[Primitive]] = defaultdict(list)
        for primitive in page.primitives:
            group = primitive.group_id or ""
            if group.startswith(("wall:", "wall.strip:")):
                groups[group].append(primitive)
        for group, parts in sorted(groups.items()):
            pictures = [one for one in parts if one.type == "picture"]
            if not pictures:
                continue
            strip = group.startswith("wall.strip:")
            if strip:
                floor = int(spec.strip_px)
                for picture in pictures:
                    if picture.h_px < floor:
                        findings.append(
                            _finding(
                                "gallery.cell_floor",
                                page.n,
                                frame_id,
                                value=picture.h_px,
                                threshold=floor,
                                check="cell_floor",
                                part="strip",
                                w=picture.w_px,
                                h=picture.h_px,
                            )
                        )
            else:
                floor = int(spec.floor_px.get(frame_id, min(spec.floor_px.values(), default=120)))
                for picture in pictures:
                    if picture.w_px < floor or picture.h_px < floor:
                        findings.append(
                            _finding(
                                "gallery.cell_floor",
                                page.n,
                                frame_id,
                                value=min(picture.w_px, picture.h_px),
                                threshold=floor,
                                check="cell_floor",
                                part="wall",
                                w=picture.w_px,
                                h=picture.h_px,
                            )
                        )
            labels = [
                one
                for one in parts
                if one.type == "text"
                and one.role in ("label", "title", "heading")
                and _text_of(one).strip()
            ]
            if not labels:
                findings.append(
                    _finding(
                        "gallery.cell_floor",
                        page.n,
                        frame_id,
                        value=0,
                        threshold=1,
                        check="label_missing",
                        part="strip" if strip else "wall",
                    )
                )
                continue
            if not any(one.role in ("title", "heading") for one in labels):
                findings.append(
                    _finding(
                        "gallery.cell_floor",
                        page.n,
                        frame_id,
                        value=0,
                        threshold=1,
                        check="title_missing",
                        part="strip" if strip else "wall",
                    )
                )
            prefix = spec.channel_word.partition("{")[0]
            if prefix and not any(_text_of(one).strip().startswith(prefix) for one in labels):
                findings.append(
                    _finding(
                        "gallery.cell_floor",
                        page.n,
                        frame_id,
                        value=0,
                        threshold=1,
                        check="kicker_missing",
                        part="strip" if strip else "wall",
                        prefix=prefix.strip(),
                    )
                )
            for label in labels:
                line_px = float(label.line_px or label.size_px or 0)
                expect = max(
                    float(label.size_px or 0),
                    round(line_px * len(label.lines)) if line_px else 0,
                )
                if expect and label.h_px + 0.5 < expect:
                    findings.append(
                        _finding(
                            "gallery.cell_floor",
                            page.n,
                            frame_id,
                            value=label.h_px,
                            threshold=round(expect, 2),
                            check="label_clipped",
                            part="strip" if strip else "wall",
                            role=label.role,
                        )
                    )


def _contents(ctx: Context, findings: list[InvariantFinding]) -> None:
    from .rules import membership

    _map_rows(findings, "contents.truth", ctx.plan.frame_id, membership.refs(ctx), check="refs")
    contents_pages = [page for page in ctx.plan.pages if page.role == "contents"]
    if not contents_pages:
        return
    where = {item: one.page for item, one in printed(ctx.plan).items()}
    first_desk: dict[str, int] = {}
    for page in ctx.plan.pages:
        if page.role == "body" and page.desk and page.desk not in first_desk:
            first_desk[page.desk] = page.n
    more_prints = any(
        page.section in BACK_MATTER_SECTIONS
        and not _colophon_markers(page)
        and any(one.item_id or _text_of(one).strip() for one in page.primitives)
        for page in ctx.plan.pages
    )
    for page in contents_pages:
        for primitive in page.primitives:
            group = primitive.group_id or ""
            if group == "contents:list" and primitive.page_ref is not None and primitive.item_id:
                expected = where.get(primitive.item_id)
                if expected != primitive.page_ref:
                    findings.append(
                        _finding(
                            "contents.truth",
                            page.n,
                            ctx.plan.frame_id,
                            value=primitive.page_ref,
                            threshold=expected,
                            check="contents_ref",
                            item=primitive.item_id,
                        )
                    )
        for key, number in sorted(page.refs.items()):
            if key.startswith("_desk:"):
                desk_id = key.split(":", 1)[1]
                expected = first_desk.get(desk_id)
                if expected != number:
                    findings.append(
                        _finding(
                            "contents.truth",
                            page.n,
                            ctx.plan.frame_id,
                            value=number,
                            threshold=expected,
                            check="desk_ref",
                            desk=desk_id,
                        )
                    )
        texts = [(one, _text_of(one)) for one in page.primitives if _text_of(one).strip()]
        header = next(
            (_minutes(text) for _one, text in texts if "min to read" in text.lower()), None
        )
        weights = [
            _minutes(text)
            for one, text in texts
            if (one.group_id or "") in ("contents:weight", "contents:weights")
            and _minutes(text) is not None
        ]
        weights = [value for value in weights if value is not None]
        if header is not None and weights and abs(sum(weights) - header) > 0.004:
            findings.append(
                _finding(
                    "contents.truth",
                    page.n,
                    ctx.plan.frame_id,
                    value=round(sum(weights), 2),
                    threshold=round(header, 2),
                    check="weights_sum",
                    rows=len(weights),
                )
            )
        quiet = [text for one, text in texts if (one.group_id or "") == "contents:quiet"]
        if more_prints and any(re.search(r"\bmore\b", text, re.I) for text in quiet):
            findings.append(
                _finding(
                    "contents.truth",
                    page.n,
                    ctx.plan.frame_id,
                    value=1,
                    threshold=0,
                    check="quiet_more",
                )
            )
        refs = [
            one.page_ref
            for one in page.primitives
            if (one.group_id or "") == "contents:list" and one.page_ref
        ]
        if refs != sorted(refs):
            findings.append(
                _finding(
                    "contents.truth",
                    page.n,
                    ctx.plan.frame_id,
                    value=len(refs),
                    threshold=0,
                    check="contents_order",
                )
            )


def _colophon_markers(page: object) -> bool:
    return any(
        "pages in this frame" in _text_of(one) or (one.alt or "").startswith("Pages by desk")
        for one in getattr(page, "primitives", ())
    )


def _colophon(ctx: Context, findings: list[InvariantFinding]) -> None:
    colophon = [
        page
        for page in ctx.plan.pages
        if page.section in BACK_MATTER_SECTIONS and _colophon_markers(page)
    ]
    if not colophon:
        return
    total = len(ctx.plan.pages)
    for page in colophon:
        for primitive in page.primitives:
            text = " ".join(_text_of(primitive).split())
            if "pages in this frame" in text:
                nums = [
                    int(_text_of(one).strip())
                    for one in page.primitives
                    if _text_of(one).strip().isdigit()
                    and abs(one.x_px - primitive.x_px) <= 2
                    and one.y_px < primitive.y_px
                ]
                if nums:
                    claim = max(nums)
                    if claim != total:
                        findings.append(
                            _finding(
                                "colophon.truth",
                                page.n,
                                ctx.plan.frame_id,
                                value=claim,
                                threshold=total,
                                check="page_count",
                            )
                        )
            if primitive.type == "picture" and (primitive.src or "").startswith(
                "data:image/svg+xml"
            ):
                decoded = urllib.parse.unquote((primitive.src or "").split(",", 1)[-1])
                if "Every page" in (primitive.alt or ""):
                    tiles = decoded.count("<rect") // 3
                    if tiles != total:
                        findings.append(
                            _finding(
                                "colophon.truth",
                                page.n,
                                ctx.plan.frame_id,
                                value=tiles,
                                threshold=total,
                                check="tiles",
                            )
                        )
            alt = primitive.alt or ""
            if alt.startswith("Pages by desk"):
                parts = [part.strip() for part in alt.split(":", 1)[1].split(",") if part.strip()]
                counts: list[int] = []
                for part in parts:
                    match = re.search(r"(\d+)$", part)
                    if match is not None:
                        counts.append(int(match.group(1)))
                if sum(counts) != total:
                    findings.append(
                        _finding(
                            "colophon.truth",
                            page.n,
                            ctx.plan.frame_id,
                            value=sum(counts),
                            threshold=total,
                            check="chart_sum",
                            bars=len(counts),
                        )
                    )


def _desk_name(ctx: Context, desk_id: str) -> str:
    for desk in ctx.editorial.desks:
        if desk.desk_id == desk_id:
            return desk.name
    row = ctx.style.desk_row(desk_id)
    return row.name if row is not None else ""


def _furniture(ctx: Context, findings: list[InvariantFinding]) -> None:
    for page in ctx.plan.pages:
        if page.role != "body" or not page.desk:
            continue
        expected = _desk_name(ctx, page.desk)
        if not expected:
            continue
        heads = [
            " ".join(_text_of(one).split())
            for one in page.primitives
            if (one.group_id or "") == "head:page" and one.role == "label"
        ]
        if heads and heads[0].upper() != expected.upper():
            findings.append(
                _finding(
                    "furniture.labels",
                    page.n,
                    ctx.plan.frame_id,
                    value=heads[0],
                    threshold=expected,
                    check="head_desk",
                )
            )
        folios = [
            " ".join(_text_of(one).split())
            for one in page.primitives
            if one.role == FOLIO_ROLE and _text_of(one).strip()
        ]
        if folios:
            last = folios[-1] if len(folios) > 1 else ""
            if last and last.upper() != expected.upper():
                findings.append(
                    _finding(
                        "furniture.labels",
                        page.n,
                        ctx.plan.frame_id,
                        value=last,
                        threshold=expected,
                        check="folio_desk",
                    )
                )
            joined = " ".join(folios)
            if not re.search(rf"(?<!\d){page.n}(?!\d)", joined):
                findings.append(
                    _finding(
                        "furniture.labels",
                        page.n,
                        ctx.plan.frame_id,
                        value=0,
                        threshold=page.n,
                        check="folio_number",
                    )
                )


def _order(ctx: Context, findings: list[InvariantFinding]) -> None:
    numbers = [page.n for page in ctx.plan.pages]
    if numbers != list(range(1, len(numbers) + 1)):
        findings.append(
            _finding(
                "edition.order",
                None,
                ctx.plan.frame_id,
                value=len(numbers),
                threshold=len(numbers),
                check="page_sequence",
                pages=numbers,
            )
        )
    body = [
        page
        for page in ctx.plan.pages
        if page.role == "body" and page.section not in BACK_MATTER_SECTIONS and page.desk
    ]
    compressed: list[str] = []
    for page in body:
        if not compressed or compressed[-1] != page.desk:
            compressed.append(page.desk)
    if len(compressed) != len(set(compressed)):
        findings.append(
            _finding(
                "edition.order",
                None,
                ctx.plan.frame_id,
                value=len(compressed) - len(set(compressed)),
                threshold=0,
                check="desk_blocks",
                blocks=len(compressed),
            )
        )
