"""More's rows as the band's real offer source, and the strip that keeps once truth."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from types import SimpleNamespace
from typing import Any

from app.curated.contracts.page_plan import Page, Primitive, TextLine
from app.curated.typeset import break_lines

from .printed import PrintedIds

MORE = "more"


def _family(group_id: str | None) -> str:
    return (group_id or "").split(":", 1)[0]


def _is_more_row(primitive: Any) -> bool:
    return _family(getattr(primitive, "group_id", None)) == MORE


def more_rows(pages: Sequence[Any]) -> list[tuple[str, str]]:
    """The desk id and item id of every More row, in the page's own row order."""
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for page in pages:
        if getattr(page, "section", "") != MORE:
            continue
        for primitive in getattr(page, "primitives", ()):
            if not _is_more_row(primitive):
                continue
            item_id = getattr(primitive, "item_id", None)
            if not item_id or item_id in seen:
                continue
            parts = (getattr(primitive, "group_id", "") or "").split(":")
            desk = parts[2] if len(parts) >= 3 and parts[1] in ("desk", "number") else ""
            seen.add(item_id)
            out.append((desk, item_id))
    return out


def unprinted_pool(plan: Any) -> list[str]:
    """Every item More could list, in reading order: the plan's pool then its remainders."""
    from .more_entries import _pool

    return list(dict.fromkeys([*_pool(plan), *(item_id for _, item_id in plan_more_rows(plan))]))


def plan_more_rows(plan: Any) -> list[tuple[str, str]]:
    """The plan's own remainders routed to More: rundown_more, then desk left counts."""
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for entry in plan.rundown_more:
        desk = entry.desk_id or ""
        for item_id in entry.item_ids:
            if item_id not in seen:
                seen.add(item_id)
                out.append((desk, item_id))
    for key in sorted(plan.ledger.numbers):
        number = plan.ledger.numbers[key]
        if not (key.startswith("desk.") and number.destination == "More" and number.item_ids):
            continue
        desk = key.split(".", 2)[1]
        for item_id in number.item_ids:
            if item_id not in seen:
                seen.add(item_id)
                out.append((desk, item_id))
    return out


def more_offers(
    plan: Any,
    pages: Sequence[Any],
    blocked: frozenset[str] | set[str],
    facts: Any,
    owner: str,
    offers: set[str] | None,
    avoid: frozenset[str] | set[str],
    limit: int,
    taken: set[str],
) -> list[str]:
    """More rows and plan remainders the hole's own desk may offer to its band."""
    allowed: set[str] | None = None
    if offers is not None:
        allowed = set()
        if owner.startswith("desk:"):
            allowed.add(owner.split(":", 1)[1])
        else:
            allowed.update(desk.desk_id for desk in plan.desks if owner in desk.item_ids)
            routed = plan.desk_reasons.get(owner)
            if routed is not None:
                desk_id = routed.params.get("desk")
                if isinstance(desk_id, str) and desk_id:
                    allowed.add(desk_id)
    out: list[str] = []
    for desk_id, item_id in [*more_rows(pages), *plan_more_rows(plan)]:
        if len(out) >= limit:
            break
        if (
            item_id in taken
            or item_id in blocked
            or item_id in avoid
            or item_id not in facts
            or (allowed is not None and desk_id not in allowed)
        ):
            continue
        taken.add(item_id)
        out.append(item_id)
    return out


def printed_elsewhere(pages: Sequence[Any]) -> frozenset[str]:
    """Every printed id except a More row: those rows become the band's offers."""
    views = [
        SimpleNamespace(
            feats=getattr(page, "feats", ()),
            rids=() if getattr(page, "section", "") == MORE else getattr(page, "rids", ()),
            primitives=[
                primitive
                for primitive in getattr(page, "primitives", ())
                if not _is_more_row(primitive)
            ],
        )
        for page in pages
    ]
    return PrintedIds.of_pages(views).ids


def _retext(part: Primitive, text: str, cuts: Mapping[str, Any]) -> Primitive:
    cut = cuts.get(part.cut or "")
    if cut is None or not part.size_px or not part.w_px:
        return part.model_copy(update={"lines": [TextLine(text=text, width_px=part.w_px)]})
    lines = break_lines(text, cut, part.size_px, part.w_px, tracking_px=part.tracking_px or 0.0)
    return part.model_copy(
        update={
            "lines": [TextLine(text=one.text, width_px=math.ceil(one.width_px)) for one in lines],
            "height_px": len(lines) * (part.line_px or 0),
        }
    )


def _text(part: Primitive) -> str:
    return "".join(line.text for line in part.lines)


def _tally(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def restate_more(
    pages: Sequence[Page],
    old_rows: Sequence[tuple[str, str]],
    plan: Any,
    facts: Mapping[str, Any],
    style: Any,
    frame: Any,
    cuts: Mapping[str, Any],
) -> list[Page]:
    """Bring More's printed furniture, numbering, fit and air in line with the stripped rows."""
    rows = more_rows(pages)
    items = list(dict.fromkeys(item for _, item in rows))
    desks = {desk for desk, _ in rows}
    sources = {getattr(facts.get(item), "source_id", "") for item in items} - {""}
    old_desk: dict[str, int] = {}
    for desk, _ in old_rows:
        old_desk[desk] = old_desk.get(desk, 0) + 1
    new_desk: dict[str, int] = {}
    for desk, _ in rows:
        new_desk[desk] = new_desk.get(desk, 0) + 1
    remaining = {item for _, item in rows}
    words = style.labels.get("more.figure.words", "")
    figure = words
    if figure:
        for name, value in (
            ("items", len(items)),
            ("sources", len(sources)),
            ("desks", len(desks)),
        ):
            figure = figure.replace("{" + name + "}", _tally(value, name[:-1]))
        figure = " ".join(figure.split())
    desk_names = {
        desk.desk_id: getattr(desk, "name", desk.desk_id) for desk in getattr(plan, "desks", ())
    }
    old_at = 0
    out: list[Page] = []
    number = 0
    for page in pages:
        if getattr(page, "section", "") != MORE:
            out.append(page)
            continue
        primitives: list[Primitive] = []
        index = 0
        source = list(page.primitives)
        while index < len(source):
            part = source[index]
            group = part.group_id or ""
            text = _text(part)
            following = source[index + 1] if index + 1 < len(source) else None
            if group.startswith("more:number:") and part.item_id:
                number += 1
                primitives.append(_retext(part, f"{number:02d}", cuts))
                index += 1
                continue
            if group == "more:head" and role_is_figure(part, text):
                primitives.append(_retext(part, figure, cuts))
                index += 1
                continue
            if part.role == "body" and not group and not part.item_id and following is not None:
                nxt = _text(following)
                if nxt.isdigit() and following.role == "body" and not following.group_id:
                    if text in desk_names.values():
                        desk_id = next(one for one, name in desk_names.items() if name == text)
                        primitives.append(part)
                        primitives.append(_retext(following, str(new_desk.get(desk_id, 0)), cuts))
                        index += 2
                        continue
                    size = int(nxt)
                    chunk = old_rows[old_at : old_at + size]
                    old_at += size
                    kept = sum(1 for _, item in chunk if item in remaining)
                    if kept:
                        primitives.append(part)
                        primitives.append(_retext(following, str(kept), cuts))
                    index += 2
                    continue
            primitives.append(part)
            index += 1
        deepest = max(
            (one.y_px + one.h_px for one in primitives if one.role not in ("folio", "masthead")),
            default=frame.margin_top_px,
        )
        fit = [
            move.model_copy(update={"params": {**move.params, "rows": len(page.rids)}})
            if move.code == "fit.more_last_page"
            else move
            for move in page.fit
        ]
        out.append(
            page.model_copy(
                update={
                    "primitives": primitives,
                    "fit": fit,
                    "slack_px": max(frame.height_px - frame.margin_bottom_px - deepest, 0),
                }
            )
        )
    by_old: dict[int, set[int]] = {}
    for desk_id, old in old_desk.items():
        by_old.setdefault(old, set()).add(new_desk.get(desk_id, 0))
    counts = {old: next(iter(new)) for old, new in by_old.items() if len(new) == 1}
    restored: list[Page] = []
    for page in out:
        if getattr(page, "section", "") == MORE or not counts:
            restored.append(page)
            continue
        primitives = []
        changed = False
        for part in page.primitives:
            if part.type != "text" or not part.lines:
                primitives.append(part)
                continue
            text = _text(part)
            updated = re.sub(
                r"\b(\d+) in More",
                lambda match: f"{counts.get(int(match.group(1)), int(match.group(1)))} in More",
                text,
            )
            updated = re.sub(
                r"\+(\d+) more in More",
                lambda match: (
                    f"+{counts.get(int(match.group(1)), int(match.group(1)))} more in More"
                ),
                updated,
            )
            updated = re.sub(
                r"· 0 in More",
                "",
                updated,
            )
            if updated != text:
                changed = True
                part = _retext(part, updated, cuts)
            primitives.append(part)
        restored.append(page.model_copy(update={"primitives": primitives}) if changed else page)
    return restored


def role_is_figure(part: Primitive, text: str) -> bool:
    return part.role == "body" and " item" in text and " from " in text and " desk" in text


def strip_more_rows(pages: Sequence[Any], item_ids: set[str] | frozenset[str]) -> list[Any]:
    """Remove the More rows a band took, from primitives, rids and refs."""
    drop = set(item_ids)
    if not drop:
        return list(pages)
    out: list[Any] = []
    for page in pages:
        if getattr(page, "section", "") != MORE:
            out.append(page)
            continue
        primitives = [
            primitive
            for primitive in page.primitives
            if not (getattr(primitive, "item_id", None) in drop and _is_more_row(primitive))
        ]
        rids = [one for one in page.rids if one not in drop]
        refs = {key: value for key, value in page.refs.items() if key not in drop}
        if len(primitives) == len(page.primitives) and rids == page.rids and refs == page.refs:
            out.append(page)
        else:
            out.append(
                page.model_copy(update={"primitives": primitives, "rids": rids, "refs": refs})
            )
    return out
