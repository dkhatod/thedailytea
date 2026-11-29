"""The critic's one-cut rule: the frame prints the editor's body, honestly.

A v4 plan has no `Feature.cut` and no `PagePlan.printed_bodies`, so this rule is silent
there and history still loads. On a v5 plan the same record the page printed is the
oracle: a body cannot end off-break, disagree with its editor, claim a minute it did
not print, or shrink into a teaser (ADR-0088 amendment 13 §7).
"""

from __future__ import annotations

from app.curated.contracts.minutes import floor_quarter

from .base import Context, RuleRow, _row


def cut(ctx: Context) -> list[RuleRow]:
    """Findings about edited bodies in this frame; none for a historical plan."""
    rows: list[RuleRow] = []
    if not any(feature.cut is not None for feature in ctx.editorial.features):
        return rows
    bodies = getattr(ctx.plan, "printed_bodies", {})
    style = getattr(ctx, "style", None)
    for feature in ctx.editorial.features:
        if feature.cut is None or feature.cut.kind != "at_break":
            continue
        record = bodies.get(feature.item_id)
        printed_here = any(
            primitive.item_id == feature.item_id
            and (primitive.group_id or "").startswith("body:")
            for page in ctx.plan.pages
            for primitive in page.primitives
        )
        if record is None:
            if printed_here:
                rows.append(_row("cut.no_record", item=feature.item_id))
            continue
        if record.break_at is None:
            rows.append(_row("cut.at_non_break", item=feature.item_id))
        if record.end_block != feature.cut.end_block and record.reason.code != (
            "layout.cut.shortened"
        ):
            rows.append(
                _row(
                    "cut.two_authors",
                    item=feature.item_id,
                    editor_end=feature.cut.end_block,
                    frame_end=record.end_block,
                )
            )
        rule = getattr(style, "body_cut", None)
        leader = feature.item_id == getattr(ctx.editorial, "lead", None)
        floor = getattr(
            rule,
            "lead_min_printed_minutes" if leader else "min_printed_minutes",
            2 if leader else 4,
        )
        wpm = getattr(style, "words_per_minute", 238)
        # The label states minutes, not words: an A4 line break can hyphenate one
        # source word into two atoms while the printed quarter stays the same.
        if record.printed_minutes != floor_quarter(record.body_words / wpm):
            rows.append(_row("cut.label_mismatch", item=feature.item_id))
        if record.body_words < floor * wpm:
            rows.append(
                _row("cut.teaser", item=feature.item_id, words=record.body_words)
            )
    return rows
