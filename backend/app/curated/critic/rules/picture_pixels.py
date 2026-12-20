"""The pixel guard: a plan may not claim more detail than its picture's pixels hold.

The rule reads the plan and the style only. Each picture carries the scale fact flow
measured; this rule recomputes it from the drawn box and names the limit the style gives
that role. A device's DPR asks for more proxy bytes (ADR-0090), not a larger CSS box, so
it is stated as a note and never charged.
"""

from __future__ import annotations

from app.curated.contracts.picture_scale import allowed_limit, scale_of

from .rule_finding import Context, RuleRow, _row

#: The CSS box is the basis; retina only changes the bytes the proxy serves.
DEVICE_NOTE = "The reader asks for 2x bytes (ADR-0090); the CSS box is the basis."

#: Two rounded scale numbers agree inside this much.
FACT_TOLERANCE = 0.002


def scale(ctx: Context) -> list[RuleRow]:
    """Refuse a detail upscale, or a ground upscale with no named treatment."""
    rows: list[RuleRow] = []
    ground = ctx.style.picture_tolerances.get("ground")
    for page in ctx.plan.pages:
        for primitive in page.primitives:
            if primitive.type != "picture" or not primitive.src:
                continue
            fact = primitive.picture_scale
            if fact is None or fact.native_px is None or fact.factor is None:
                # An unstated size cannot be judged; it is not counted as a pass either.
                continue
            measured = round(
                scale_of((primitive.w_px, primitive.h_px), fact.native_px, fact.fit), 4
            )
            limit = allowed_limit(fact, ctx.style.picture_tolerances)
            forged = abs(measured - fact.factor) > FACT_TOLERANCE
            if not forged and measured <= limit + FACT_TOLERANCE:
                continue
            untreated = (
                fact.role == "ground"
                and ground is not None
                and fact.treatment not in ground.treatments
            )
            code = "fit.picture_ground_untreated" if untreated else "fit.picture_upscale"
            rows.append(
                _row(
                    code,
                    page.n,
                    role=fact.role,
                    factor=measured,
                    limit=limit,
                    basis=fact.basis,
                    fit=fact.fit,
                    native_px=f"{fact.native_px[0]}x{fact.native_px[1]}",
                    drawn_px=f"{primitive.w_px}x{primitive.h_px}",
                    treatment=fact.treatment,
                    device_note=DEVICE_NOTE,
                )
            )
    return rows


def binding(ctx: Context) -> list[RuleRow]:
    """Refuse a desk picture that prints without its own headline in the same group.

    A suite's old plate printed three pictures with `[n]` credit lines under them, so a
    reader could not tell which story a still belonged to. The critic reads the plan the
    reader gets: the title must be on the same page and in the same item group. Other
    pictures (a cover's art, a body image under its own prose) are not desk cells.
    """
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        titles = {
            primitive.group_id
            for primitive in page.primitives
            if primitive.type == "text" and primitive.role == "title" and primitive.group_id
        }
        for primitive in page.primitives:
            group = primitive.group_id or ""
            if (
                primitive.type != "picture"
                or not primitive.item_id
                or not group.startswith("rundown:desk:")
                or group in titles
            ):
                continue
            rows.append(
                _row(
                    "picture_binding.unbound",
                    page.n,
                    item=primitive.item_id,
                    group=group,
                )
            )
    return rows


__all__ = ["binding", "scale"]
